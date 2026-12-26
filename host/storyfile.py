#!/usr/bin/env python3
"""Adventures written as data: one TOML file per adventure (host/adventures/).

    python3 host/storyfile.py check FILE...        validate, play the walkthrough, random games
    python3 host/storyfile.py preview FILE DIR     every scene as PNGs plus a contact sheet
    python3 host/storyfile.py play FILE            play it on the board (games/hostlink)

The format is described in docs/ADVENTURES.md. A loaded file behaves like
a game module for story.py (new_state, title, art, describe, actions, ...).
"""
import copy
import pathlib
import random
import re
import sys
import tomllib

import artkit
import story
from hostlink import wrap

UI_TEXT = {
    "fr": {"more": "Suite >", "menu": "Menu", "resume": "Continuer", "again": "Rejouer",
           "left": "Encore {n} à trouver.", "found_all": "Tu as tout trouvé !",
           # hero, dice and fights (see "Heroes, dice and fights" in docs/ADVENTURES.md)
           "hp": "PV", "lvl": "Niv", "win": "Réussi !", "lose": "Raté...", "vs": "contre",
           "ouch": "Aïe !",
           "attack": "Attaquer", "spell": "Lancer un sort", "talk": "Parler", "flee": "Fuir",
           "hit": "Touché !", "crit": "Coup parfait !", "miss": "Raté !",
           "spell_hit": "Ton sort fait mouche !", "spell_miss": "Ton sort fait pschitt.",
           "talk_miss": "{name} ne t'écoute pas.",
           "foe_hit": "{name} te touche : -{n} PV.", "foe_miss": "{name} te rate.",
           "foe_hp": "{name} : {n} PV.", "fled": "Tu files sans demander ton reste.",
           "ko": "Pouf ! Une petite sieste... et te revoilà en pleine forme.",
           "level": "Niveau {n} ! Tu gagnes en puissance.",
           "stats": {"force": "Force", "magie": "Magie", "ruse": "Ruse"}},
    "en": {"more": "More >", "menu": "Menu", "resume": "Continue", "again": "Play again",
           "left": "{n} more to find.", "found_all": "You found them all!",
           "hp": "HP", "lvl": "Lv", "win": "Success!", "lose": "Missed...", "vs": "vs",
           "ouch": "Ouch!",
           "attack": "Attack", "spell": "Cast a spell", "talk": "Talk", "flee": "Run away",
           "hit": "Hit!", "crit": "Perfect hit!", "miss": "Missed!",
           "spell_hit": "Your spell lands!", "spell_miss": "Your spell fizzles.",
           "talk_miss": "{name} won't listen.",
           "foe_hit": "{name} hits you: -{n} HP.", "foe_miss": "{name} misses you.",
           "foe_hp": "{name}: {n} HP.", "fled": "You run for it.",
           "ko": "Poof! A little nap... and you're back, good as new.",
           "level": "Level {n}! You feel stronger.",
           "stats": {"strength": "Strength", "magic": "Magic", "wits": "Wits"}},
}
COND_RE = re.compile(r"^(!?)(has:|visited:|count(?:>=|<=|=|<|>))?([\w-]+)$")
STAT_RE = re.compile(r"^(!?)(stat:[\w-]+|hp|level)(>=|<=|=|<|>)(\d+)$")
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, "=": lambda a, b: a == b,
       "<": lambda a, b: a < b, ">": lambda a, b: a > b}
EFFECT_VERBS = {"set", "clear", "give", "take", "go", "found", "hint", "end",
                "class", "fight", "heal", "hurt", "stat", "xp", "rest"}


class StoryError(Exception):
    pass


class Adventure:
    """A TOML adventure, with the interface story.py expects."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        with open(self.path, "rb") as f:
            self.d = tomllib.load(f)
        m = self.d.get("meta", {})
        self.meta = m
        self.name = self.path.stem
        self.lang = m.get("lang", "en")
        self.UI = UI_TEXT.get(self.lang, UI_TEXT["en"])
        self.START_TEXT = m.get("intro")
        self.rooms = self.d.get("rooms", {})
        self.items = self.d.get("items", {})
        self.hints = self.d.get("hints", [])
        self.pal = artkit.palette(m.get("palette"))
        self.sprites = self.d.get("sprites", {})
        self.icons = self.d.get("icons", {})
        self.counter_conf = m.get("counter")
        self.start = m.get("start") or next(iter(self.rooms))
        self.final_rooms = {k for k, r in self.rooms.items() if r.get("final")}
        # heroes, dice and fights: all optional
        self.hero = self.d.get("hero")
        self.classes = self.d.get("classes", {})
        self.monsters = self.d.get("monsters", {})
        self.rng = random.Random()
        self.dice = lambda who: self.rng.randint(1, 20)   # the walkthrough loads them

    # ---- conditions and effects
    def holds(self, s, cond):
        """Space-separated tests that must all hold; " | " separates alternatives."""
        return any(self._holds_all(s, alt) for alt in (cond or "").split("|"))

    def _holds_all(self, s, cond):
        for tok in cond.split():
            ms = STAT_RE.match(tok)
            if ms:
                neg, what, op, n = ms.groups()
                v = (s["hp"] if what == "hp" else s["level"] if what == "level"
                     else s["stats"].get(what[5:], 0))
                if OPS[op](v, int(n)) == bool(neg):
                    return False
                continue
            mt = COND_RE.match(tok)
            if not mt:
                raise StoryError(f"bad condition {tok!r}")
            neg, kind, arg = mt.groups()
            if kind == "has:":
                ok = arg in s["stash"]
            elif kind == "visited:":
                ok = arg in s["visited"]
            elif kind and kind.startswith("count"):
                op, n = kind[5:], int(arg)
                c = s["count"]
                ok = {">=": c >= n, "<=": c <= n, "=": c == n, "<": c < n, ">": c > n}[op]
            else:
                ok = bool(s["flags"].get(arg))
            if ok == bool(neg):
                return False
        return True

    def apply(self, s, effects):
        """Run effects; returns extra text (hints) to add to the message."""
        extra = []
        for eff in effects or []:
            verb, _, arg = eff.partition(" ")
            if verb == "set":
                s["flags"][arg] = True
            elif verb == "clear":
                s["flags"][arg] = False
            elif verb == "give":
                if arg not in s["stash"]:
                    s["stash"].append(arg)
            elif verb == "take":
                if arg in s["stash"]:
                    s["stash"].remove(arg)
            elif verb == "go":
                self.enter(s, arg)
            elif verb == "found":
                s["count"] += 1
                if self.counter_conf and self.meta.get("counter_messages", True):
                    left = self.counter_conf["total"] - s["count"]
                    c = self.counter_conf
                    extra.append(c.get("left", self.UI["left"]).format(n=left) if left > 0
                                 else c.get("done", self.UI["found_all"]))
            elif verb == "hint":
                extra.append(self.hint(s))
            elif verb == "end":
                self.enter(s, arg or next(iter(self.final_rooms)))
            elif verb == "class":
                c = self.classes[arg]
                s["flags"][arg] = True
                s["stats"] = dict(self.hero.get("stats", {}), **c.get("stats", {}))
                s["maxhp"] = s["hp"] = c.get("hp", self.hero.get("hp", 6))
                for it in c.get("stash", []):
                    if it not in s["stash"]:
                        s["stash"].append(it)
            elif verb == "fight":
                m = self.monsters[arg]
                s["fight"] = {"m": arg, "hp": m.get("hp", 3), "back": s["room"]}
                extra.append(m.get("text", ""))
            elif verb == "heal":
                s["hp"] = s["maxhp"] if arg in ("", "all") else min(s["maxhp"], s["hp"] + int(arg))
            elif verb == "hurt":
                s["hp"] -= int(arg or 1)
                if s["hp"] <= 0:
                    extra.append(self.knockout(s))
            elif verb == "stat":
                name, _, n = arg.partition(" ")
                s["stats"][name] = s["stats"].get(name, 0) + int(n or 1)
            elif verb == "xp":
                extra.append(self.gain_xp(s, int(arg or 1)))
            elif verb == "rest":
                s["hp"] = s["maxhp"]
                s["checkpoint"] = s["room"]
            else:
                raise StoryError(f"unknown effect {eff!r}")
        return extra

    # ---- hero, dice and fights
    def roll(self, s, stat, dc, who="hero", label=None):
        """d20 + stat against dc: a 20 always succeeds, a 1 always fails.
        Records the roll in s["rolls"] for the screen to animate."""
        die = self.dice(who)
        bonus = s["stats"].get(stat, 0) if stat else 0
        ok = die == 20 or (die != 1 and die + bonus >= dc)
        u = self.UI
        line = f"{die}+{bonus}={die + bonus}" if bonus else f"{die}"
        s.setdefault("rolls", []).append({
            "who": who, "die": die, "ok": ok,
            "label": label or u.get("stats", {}).get(stat, (stat or "").capitalize()),
            "line": f"{line} {u['vs']} {dc}",
            "verdict": (u["win"] if ok else u["lose"]) if who == "hero" else
                       (u["ouch"] if ok else u["lose"])})
        return ok, die

    def gain_xp(self, s, n):
        s["xp"] += n
        levels = (self.hero or {}).get("levels", [])
        if s["level"] - 1 < len(levels) and s["xp"] >= levels[s["level"] - 1]:
            s["level"] += 1
            s["maxhp"] += self.hero.get("level_hp", 2)
            s["hp"] = s["maxhp"]
            if s["stats"]:
                best = max(s["stats"], key=lambda k: s["stats"][k])
                s["stats"][best] += 1
            return self.hero.get("level", self.UI["level"]).format(n=s["level"])
        return ""

    def knockout(self, s):
        """No game over: back to the last rest (or the inn), healed."""
        s["fight"] = None
        s["hp"] = s["maxhp"]
        s["kos"] = s.get("kos", 0) + 1
        where = s.get("checkpoint") or self.hero.get("inn") or self.start
        self.enter(s, where)
        return self.hero.get("ko") or self.UI["ko"]

    def foe(self, s):
        return self.monsters[s["fight"]["m"]]

    def fight_actions(self, s):
        m, u = self.foe(s), self.UI
        acts = [(u["attack"], lambda s: self._round(s, "attack"))]
        if s["stats"].get(self.hero.get("magic", "magie"), 0) > 0:
            acts.append((u["spell"], lambda s: self._round(s, "spell")))
        if "talk" in m:
            acts.append((m.get("talk_label", u["talk"]), lambda s: self._round(s, "talk")))
        if m.get("flee", True):
            acts.append((u["flee"], self._flee))
        return acts

    def _flee(self, s):
        back = s["fight"]["back"]
        s["fight"] = None
        self.enter(s, back)
        return self.UI["fled"]

    def _round(self, s, how):
        m, u, f = self.foe(s), self.UI, s["fight"]
        h = self.hero
        armor = m.get("armor", 10)
        if how == "talk":
            ok, _ = self.roll(s, h.get("wits", "ruse"), m["talk"])
            if ok:
                return self._end_fight(s, m.get("friend") or m.get("win", {}))
            parts = [u["talk_miss"].format(name=m["name"])]
        else:
            stat = h.get("strength", "force") if how == "attack" else h.get("magic", "magie")
            ok, die = self.roll(s, stat, armor)
            if ok:
                dmg = (1 if how == "attack" else 2) + (1 if die == 20 else 0)
                f["hp"] -= dmg
                if f["hp"] <= 0:
                    return self._end_fight(s, m.get("win", {}), lead=u["crit" if die == 20 else
                                           "hit" if how == "attack" else "spell_hit"])
                parts = [u["crit"] if die == 20 else u["hit" if how == "attack" else "spell_hit"]]
            else:
                parts = [u["miss" if how == "attack" else "spell_miss"]]
        # the monster's turn
        hit, _ = self.roll(s, None, m.get("to_hit", 12), who="foe", label=m.get("title", m["name"]))
        if hit:
            dmg = m.get("damage", 1)
            s["hp"] -= dmg
            parts.append(u["foe_hit"].format(name=m["name"], n=dmg))
            if s["hp"] <= 0:
                return " ".join(parts + [self.knockout(s)])
        else:
            parts.append(u["foe_miss"].format(name=m["name"]))
        parts.append(u["foe_hp"].format(name=m["name"], n=f["hp"]))
        return " ".join(parts)

    def _end_fight(self, s, branch, lead=None):
        m = self.foe(s)
        s["fight"] = None
        parts = [lead] if lead else []
        if branch.get("say"):
            parts.append(branch["say"])
        parts += self.apply(s, branch.get("do"))
        if branch.get("go"):
            self.enter(s, branch["go"])
        parts.append(self.gain_xp(s, m.get("xp", 1)))
        return " ".join(p for p in parts if p)

    def enter(self, s, room):
        if room not in self.rooms:
            raise StoryError(f"no room {room!r}")
        s["room"] = room
        s["visited"].add(room)

    def hint(self, s):
        for h in self.hints:
            if self.holds(s, h.get("when")):
                return h["text"]
        return ""

    # ---- story.py interface
    def new_state(self):
        s = {"room": self.start, "stash": list(self.meta.get("stash", [])), "flags": {},
             "count": 0, "visited": {self.start}}
        if self.hero:
            hp = self.hero.get("hp", 6)
            s.update(hp=hp, maxhp=hp, stats=dict(self.hero.get("stats", {})), xp=0, level=1,
                     fight=None, checkpoint=None)
        else:
            s.update(hp=0, maxhp=0, stats={}, xp=0, level=1, fight=None, checkpoint=None)
        return s

    def title(self, s):
        if s.get("fight"):
            m = self.foe(s)
            return m.get("title", m["name"])
        return self.rooms[s["room"]]["title"]

    def art(self, s):
        if s.get("fight"):
            return artkit.render(self.foe(s).get("art", [["fill", "K"]]), self.pal, self.sprites,
                                 when=lambda c: self.holds(s, c), icons=self.icons)
        room = self.rooms[s["room"]]
        return artkit.render(room.get("art", [["fill", "K"]]), self.pal, self.sprites,
                             when=lambda c: self.holds(s, c), icons=self.icons)

    def describe(self, s):
        if s.get("fight"):
            m = self.foe(s)
            return m.get("text", "") + " " + self.UI["foe_hp"].format(name=m["name"],
                                                                     n=s["fight"]["hp"])
        room = self.rooms[s["room"]]
        text = room.get("text", "")
        for v in room.get("texts", []):
            if self.holds(s, v.get("when")):
                text = v["text"]
                break
        for e in room.get("extras", []):
            if self.holds(s, e.get("when")):
                text += e["text"]
        return text

    def actions(self, s):
        if s.get("fight"):
            return self.fight_actions(s)
        room = self.rooms[s["room"]]
        out = []
        for a in room.get("actions", []):
            if self.holds(s, a.get("when")):
                out.append((a["label"], self._act(a)))
        if room.get("final"):
            out.append((self.UI["again"], self._restart))
        return out

    def _act(self, a):
        def fn(s):
            extra = self.apply(s, a.get("do"))
            if a.get("go"):
                self.enter(s, a["go"])
            parts = [a["say"]] if a.get("say") else []
            parts += [e for e in extra if e]
            if a.get("roll"):               # "force 12": d20 + force against 12
                stat, dc = a["roll"].split()
                ok, _ = self.roll(s, stat, int(dc))
                branch = a.get("win" if ok else "fail", {})
                if branch.get("say"):
                    parts.append(branch["say"])
                parts += [e for e in self.apply(s, branch.get("do")) if e]
                if branch.get("go"):
                    self.enter(s, branch["go"])
            return " ".join(parts) or None
        return fn

    def _restart(self, s):
        s.clear()
        s.update(self.new_state())
        return self.START_TEXT

    def icon(self, name, s):
        return artkit.icon(self.items[name].get("icon", name), self.pal, self.icons)

    def use_item(self, s, name):
        item = self.items[name]
        for u in item.get("use", []):
            if self.holds(s, u.get("when")):
                extra = self.apply(s, u.get("do"))
                return " ".join([u.get("say", "")] + extra).strip() or item.get("text", "")
        return item.get("text", "")

    def counter(self, s):
        c = self.counter_conf
        if s["room"] in self.final_rooms and not s.get("fight"):
            return None
        parts = []
        if self.hero:
            parts.append(f"{self.UI['hp']} {s['hp']}/{s['maxhp']}")
            if self.hero.get("levels"):
                parts.append(f"{self.UI['lvl']} {s['level']}")
        if c:
            parts.append(f"{c['label']} {s['count']}/{c['total']}")
        return "  ".join(parts) or None

    def cover(self):
        s = self.new_state()
        s["room"] = self.meta.get("cover", self.start)
        return self.art(s)


# ---------------------------------------------------------------- checks
KEYS = {
    "meta": {"title", "lang", "audience", "start", "cover", "intro", "counter", "walkthrough",
             "palette", "counter_messages", "summary", "stash"},
    "room": {"title", "text", "art", "final", "texts", "extras", "actions"},
    "texts": {"when", "text"}, "extras": {"when", "text"},
    "actions": {"label", "when", "do", "say", "go", "roll", "win", "fail"},
    "item": {"icon", "text", "use"}, "use": {"when", "do", "say"}, "hints": {"when", "text"},
    "branch": {"say", "do", "go"},
    "hero": {"hp", "stats", "levels", "level_hp", "inn", "ko", "level",
             "strength", "magic", "wits"},
    "class": {"stats", "hp", "stash"},
    "monster": {"name", "title", "text", "art", "hp", "armor", "to_hit", "damage", "xp",
                "talk", "talk_label", "flee", "win", "friend"},
}
TOP_KEYS = {"meta", "rooms", "items", "hints", "sprites", "icons", "hero", "classes", "monsters"}
ORDER_HINT = ("in TOML a key written after a [[...]] block belongs to that block: put "
              "title, text, art and final right after [rooms.NAME], before any [[...]]")


def key_check(adv, errors):
    def unknown(table, kind, where):
        for k in set(table) - KEYS[kind]:
            extra = f" ({ORDER_HINT})" if k in KEYS["room"] | KEYS["item"] else ""
            errors.append(f"{where}: unexpected key {k!r}{extra}")
    unknown(adv.meta, "meta", "meta")
    for rid, r in adv.rooms.items():
        unknown(r, "room", f"rooms.{rid}")
        for kind in ("texts", "extras", "actions"):
            for i, e in enumerate(r.get(kind, [])):
                unknown(e, kind, f"rooms.{rid}.{kind}[{i}]")
    for iid, it in adv.items.items():
        unknown(it, "item", f"items.{iid}")
        for i, u in enumerate(it.get("use", [])):
            unknown(u, "use", f"items.{iid}.use[{i}]")
    for i, h in enumerate(adv.hints):
        unknown(h, "hints", f"hints[{i}]")
    for k in set(adv.d) - TOP_KEYS:
        errors.append(f"unexpected top-level table {k!r}")
    for rid, r in adv.rooms.items():
        for i, a in enumerate(r.get("actions", [])):
            for b in ("win", "fail"):
                if b in a:
                    unknown(a[b], "branch", f"rooms.{rid}.actions[{i}].{b}")
    if adv.hero is not None:
        unknown(adv.hero, "hero", "hero")
    for cid, c in adv.classes.items():
        unknown(c, "class", f"classes.{cid}")
    for mid, m in adv.monsters.items():
        unknown(m, "monster", f"monsters.{mid}")
        for b in ("win", "friend"):
            if b in m:
                unknown(m[b], "branch", f"monsters.{mid}.{b}")


def static_check(adv):
    """Problems a reader would hit: missing rooms/items, typos in flags,
    texts too long. Returns (errors, warnings)."""
    errors, warnings = [], []
    key_check(adv, errors)
    rooms, items = adv.rooms, adv.items
    flags_set, flags_used = set(), set()

    stat_names = set((adv.hero or {}).get("stats", {}))
    for c in adv.classes.values():
        stat_names |= set(c.get("stats", {}))

    def conds(c, where):
        for tok in (c or "").replace("|", " ").split():
            ms = STAT_RE.match(tok)
            if ms:
                if not adv.hero:
                    errors.append(f"{where}: {tok!r} needs a [hero] table")
                elif ms.group(2).startswith("stat:") and ms.group(2)[5:] not in stat_names:
                    errors.append(f"{where}: unknown stat in {tok!r}")
                continue
            mt = COND_RE.match(tok)
            if not mt:
                errors.append(f"{where}: bad condition {tok!r}")
                continue
            neg, kind, arg = mt.groups()
            if kind == "has:" and arg not in items:
                errors.append(f"{where}: condition on unknown item {arg!r}")
            elif kind == "visited:" and arg not in rooms:
                errors.append(f"{where}: condition on unknown room {arg!r}")
            elif not kind:
                flags_used.add(arg)

    def effects(effs, where):
        for eff in effs or []:
            verb, _, arg = eff.partition(" ")
            if verb not in EFFECT_VERBS:
                errors.append(f"{where}: unknown effect {eff!r}")
            elif verb in ("set", "clear"):
                flags_set.add(arg)
            elif verb in ("give", "take") and arg not in items:
                errors.append(f"{where}: effect on unknown item {arg!r}")
            elif verb == "go" and arg not in rooms:
                errors.append(f"{where}: go to unknown room {arg!r}")
            elif verb == "found" and not adv.counter_conf:
                errors.append(f"{where}: 'found' but meta.counter is not set")
            elif verb in ("class", "fight", "heal", "hurt", "stat", "xp", "rest") and not adv.hero:
                errors.append(f"{where}: {verb!r} needs a [hero] table")
            elif verb == "class":
                if arg not in adv.classes:
                    errors.append(f"{where}: unknown class {arg!r}")
                flags_set.add(arg)
            elif verb == "fight" and arg not in adv.monsters:
                errors.append(f"{where}: fight with unknown monster {arg!r}")
            elif verb == "stat" and arg.split()[0] not in stat_names:
                errors.append(f"{where}: unknown stat in {eff!r}")

    def branch(b, where):
        if b:
            effects(b.get("do"), where)
            if b.get("go") and b["go"] not in rooms:
                errors.append(f"{where}: go to unknown room {b['go']!r}")
            fits(b.get("say"), where)

    def fits(text, where, lines=story.DESC_LINES):
        n = len(wrap(text or "", story.TEXT_W))
        if n > lines:
            errors.append(f"{where}: text is {n} lines, the screen holds {lines}: {text[:50]!r}...")

    m = adv.meta
    for key in ("title", "lang", "audience", "start"):
        if key not in m:
            errors.append(f"meta: missing {key}")
    for it in m.get("stash", []):
        if it not in items:
            errors.append(f"meta.stash: unknown item {it!r}")
    if m.get("start") and m["start"] not in rooms:
        errors.append(f"meta.start: no room {m['start']!r}")
    if not adv.final_rooms:
        errors.append("no room has final = true (the ending)")
    if adv.START_TEXT:
        fits(adv.START_TEXT, "meta.intro")
    if len(m.get("title", "")) > 22:
        errors.append("meta.title: longer than 22 characters (menu tile)")
    for rid, r in rooms.items():
        w = f"rooms.{rid}"
        if "title" not in r:
            errors.append(f"{w}: no title")
        elif len(r["title"]) > story.TITLE_MAX:
            errors.append(f"{w}: title longer than {story.TITLE_MAX} characters: {r['title']!r}")
        texts = [r.get("text", "")] + [v["text"] for v in r.get("texts", [])]
        extra = "".join(e["text"] for e in r.get("extras", []))
        for i, t in enumerate(texts):
            fits(t + extra, f"{w} text #{i} with all extras")
        for v in r.get("texts", []) + r.get("extras", []):
            conds(v.get("when"), w)
        for layer in r.get("art", []):
            if layer and isinstance(layer[-1], dict):
                conds(layer[-1].get("when"), f"{w}.art")
        acts = r.get("actions", [])
        seen = set()
        for a in acts:
            key = (a.get("label"), a.get("when", ""))
            if key in seen:
                warnings.append(f"{w}: two actions {key[0]!r} with the same condition")
            seen.add(key)
        if not acts and not r.get("final"):
            errors.append(f"{w}: no actions (a dead end)")
        for a in acts:
            aw = f"{w} action {a.get('label')!r}"
            if "label" not in a:
                errors.append(f"{w}: action without a label")
                continue
            if len(a["label"]) > story.LABEL_MAX:
                errors.append(f"{aw}: label longer than {story.LABEL_MAX} characters")
            conds(a.get("when"), aw)
            effects(a.get("do"), aw)
            if a.get("go") and a["go"] not in rooms:
                errors.append(f"{aw}: go to unknown room {a['go']!r}")
            fits(a.get("say"), aw)
            if a.get("roll"):
                parts = a["roll"].split()
                if len(parts) != 2 or not parts[1].isdigit():
                    errors.append(f"{aw}: roll must be 'STAT DC', e.g. 'force 12'")
                elif not adv.hero:
                    errors.append(f"{aw}: roll needs a [hero] table")
                elif parts[0] not in stat_names:
                    errors.append(f"{aw}: roll on unknown stat {parts[0]!r}")
                elif int(parts[1]) > 18:
                    warnings.append(f"{aw}: DC {parts[1]} is very hard for a d20")
                for b in ("win", "fail"):
                    branch(a.get(b), f"{aw}.{b}")
                if "win" not in a:
                    errors.append(f"{aw}: roll without a win branch")
            elif "win" in a or "fail" in a:
                errors.append(f"{aw}: win/fail without a roll")
        try:
            adv.art({"room": rid, "stash": [], "flags": {}, "count": 0, "visited": set()})
            img = artkit.render(r.get("art", []), adv.pal, adv.sprites, when=lambda c: True,
                                icons=adv.icons)
            if len(set(img.getdata())) > 16:
                errors.append(f"{w}: art uses more than 16 colours")
        except Exception as e:
            errors.append(f"{w}: art: {e}")
    for iid, it in items.items():
        try:
            artkit.icon(it.get("icon", iid), adv.pal, adv.icons)
        except Exception as e:
            errors.append(f"items.{iid}: icon: {e}")
        fits(it.get("text"), f"items.{iid}")
        for u in it.get("use", []):
            conds(u.get("when"), f"items.{iid}.use")
            effects(u.get("do"), f"items.{iid}.use")
            fits(u.get("say"), f"items.{iid}.use")
    for i, h in enumerate(adv.hints):
        conds(h.get("when"), f"hints[{i}]")
        fits(h.get("text"), f"hints[{i}]")
    for name, rows in list(adv.sprites.items()) + list(adv.icons.items()):
        if len({len(r) for r in rows}) != 1:
            errors.append(f"sprite/icon {name}: rows have different lengths")
    for name, rows in adv.icons.items():
        if (len(rows[0]), len(rows)) != (artkit.ICON_W, artkit.ICON_H):
            errors.append(f"icon {name}: must be 12 wide and 10 tall")
    if adv.hero:
        inn = adv.hero.get("inn")
        if inn and inn not in rooms:
            errors.append(f"hero.inn: no room {inn!r}")
        lv = adv.hero.get("levels", [])
        if lv != sorted(lv):
            errors.append("hero.levels must go up (xp needed for level 2, 3, ...)")
    for mid, m in adv.monsters.items():
        w = f"monsters.{mid}"
        if "name" not in m:
            errors.append(f"{w}: no name (used in sentences: 'Le gobelin')")
            continue
        if len(m.get("title", m["name"])) > story.TITLE_MAX:
            errors.append(f"{w}: title longer than {story.TITLE_MAX} characters")
        if len(m.get("talk_label", "")) > story.LABEL_MAX:
            errors.append(f"{w}: talk_label longer than {story.LABEL_MAX} characters")
        conds(None, w)
        for b in ("win", "friend"):
            branch(m.get(b), f"{w}.{b}")
        try:
            img = artkit.render(m.get("art", [["fill", "K"]]), adv.pal, adv.sprites,
                                when=lambda c: True, icons=adv.icons)
            if len(set(img.getdata())) > 16:
                errors.append(f"{w}: art uses more than 16 colours")
        except Exception as e:
            errors.append(f"{w}: art: {e}")
        for msg in fight_texts(adv, m):
            fits(msg, f"{w} (longest fight message)")
    for f in sorted(flags_used - flags_set):
        errors.append(f"flag {f!r} is tested but never set (typo?)")
    for f in sorted(flags_set - flags_used):
        warnings.append(f"flag {f!r} is set but never tested")
    return errors, warnings


def fight_texts(adv, m):
    """The longest messages a fight with m can show, to check they fit."""
    u, name = adv.UI, m["name"]
    lvl = adv.hero.get("level", u["level"]).format(n=9)
    ko = adv.hero.get("ko") or u["ko"]
    lead = max((u[k] for k in ("hit", "crit", "spell_hit", "miss", "spell_miss")), key=len)
    lead = max(lead, u["talk_miss"].format(name=name), key=len)
    out = [m.get("text", "") + " " + u["foe_hp"].format(name=name, n=99),
           " ".join([lead, u["foe_hit"].format(name=name, n=9), ko]),
           " ".join([lead, u["foe_hit"].format(name=name, n=9), u["foe_hp"].format(name=name, n=99)])]
    for b in ("win", "friend"):
        if m.get(b):
            out.append(" ".join(p for p in [u["crit"], m[b].get("say", ""), lvl] if p))
    return out


def balance(adv, fights=400):
    """Win rate of each class against each monster at level 1, full HP,
    always using its best move. A loss is only a trip back to the inn."""
    if not adv.hero or not adv.monsters:
        return []
    u, h = adv.UI, adv.hero
    report, saved = [], adv.rng.getstate()
    adv.rng.seed(7)
    for mid, m in adv.monsters.items():
        row = []
        for cid in (adv.classes or {"hero": {}}):
            wins = 0
            for _ in range(fights):
                s = adv.new_state()
                if cid in adv.classes:
                    adv.apply(s, [f"class {cid}"])
                adv.apply(s, [f"fight {mid}"])
                st = s["stats"]
                odds = {u["attack"]: st.get(h.get("strength", "force"), 0) - m.get("armor", 10),
                        u["spell"]: st.get(h.get("magic", "magie"), 0) - m.get("armor", 10) + 4,
                        m.get("talk_label", u["talk"]):
                            st.get(h.get("wits", "ruse"), 0) - m.get("talk", 99) + 6}
                kos = s.get("kos", 0)
                for _ in range(80):
                    acts = dict(adv.fight_actions(s))
                    move = max((k for k in acts if k in odds), key=lambda k: odds[k])
                    acts[move](s)
                    s.pop("rolls", None)
                    if not s.get("fight"):
                        break
                wins += not s.get("fight") and s.get("kos", 0) == kos
            row.append(f"{cid} {100 * wins // fights}%")
        report.append(f"{mid}: " + ", ".join(row))
    adv.rng.setstate(saved)
    return report


def walkthrough(adv, verbose=False):
    """Play meta.walkthrough: labels of actions, or item:NAME to tap an item.
    Dice are loaded: the hero always rolls 20, monsters always roll 1."""
    s = adv.new_state()
    dice = adv.dice
    adv.dice = lambda who: 20 if who == "hero" else 1
    try:
        return _walk(adv, s, verbose)
    finally:
        adv.dice = dice


def _walk(adv, s, verbose):
    for step in adv.meta.get("walkthrough", []):
        if step.startswith("item:"):
            name = step[5:]
            if name not in s["stash"]:
                raise StoryError(f"walkthrough: {name!r} is not in the stash at {s['room']}")
            msg = adv.use_item(s, name)
        else:
            acts = dict(adv.actions(s))
            if step not in acts:
                raise StoryError(f"walkthrough: no action {step!r} in {s['room']} "
                                 f"(there is: {', '.join(acts)})")
            msg = acts[step](s)
        s.pop("rolls", None)
        story.check_message(f"walkthrough {step!r}", msg)
        story.check_state(adv, s, f"walkthrough at {s['room']}")
        if verbose:
            print(f"  {step:20} -> {s['room']:14} {(msg or '')[:70]}")
    if s["room"] not in adv.final_rooms:
        raise StoryError(f"walkthrough ends in {s['room']!r}, not in an ending")
    return s


def check(path, games=200, steps=500, verbose=False):
    adv = Adventure(path)
    errors, warnings = static_check(adv)
    for w in warnings:
        print(f"  warning: {w}")
    if errors:
        for e in errors:
            print(f"  ERROR: {e}")
        return False
    if not adv.meta.get("walkthrough"):
        print("  ERROR: meta.walkthrough is missing")
        return False
    try:
        walkthrough(adv, verbose)
        adv.rng.seed(1)
        wins, seen = story.random_games(adv, n=games, steps=steps,
                                        won=lambda s: s["room"] in adv.final_rooms)
    except (StoryError, AssertionError, KeyError, ValueError) as e:
        print(f"  ERROR: {e}")
        return False
    unseen = set(adv.rooms) - seen - adv.final_rooms
    if unseen:
        print(f"  note: random play never reached {sorted(unseen)} (fine if they are deep)")
    for line in balance(adv):
        print(f"  fights won at level 1: {line}")
    print(f"  ok: {len(adv.rooms)} rooms, {len(adv.items)} items, walkthrough "
          f"{len(adv.meta['walkthrough'])} steps, {games} random games clean")
    return True


def preview(path, outdir):
    from PIL import Image
    adv = Adventure(path)
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    shots, seen = [], set()

    def shot(name, s):
        im = adv.art(s)
        if (s["room"], im.tobytes()) not in seen:
            seen.add((s["room"], im.tobytes()))
            shots.append((name, im))
    for rid in adv.rooms:                       # every room as first seen
        s = adv.new_state(); s["room"] = rid
        shot(rid, s)
    s = adv.new_state()                         # then every new picture on the way
    adv.dice = lambda who: 20 if who == "hero" else 1
    for i, step in enumerate(adv.meta.get("walkthrough", [])):
        try:
            if step.startswith("item:"):
                adv.use_item(s, step[5:])
            else:
                dict(adv.actions(s))[step](s)
        except Exception:
            break
        shot(f"{s['room']} ({i + 1})", s)
    scale, cols = 3, 4
    tw, th = 80 * scale, 50 * scale + 14
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 6), rows * (th + 6)), (255, 255, 255))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(shots):
        x, y = (i % cols) * (tw + 6), (i // cols) * (th + 6)
        sheet.paste(im.resize((80 * scale, 50 * scale), Image.NEAREST), (x, y))
        d.text((x + 2, y + 50 * scale + 1), name, fill=(0, 0, 0))
        im.resize((320, 200), Image.NEAREST).save(out / f"{name.replace(' ', '_')}.png")
    icons = list(adv.items)
    strip = Image.new("RGB", (max(1, len(icons)) * 14, 12), (0, 0, 0))
    for i, n in enumerate(icons):
        strip.paste(adv.icon(n, adv.new_state()), (i * 14 + 1, 1))
    strip.resize((strip.width * 5, strip.height * 5), Image.NEAREST).save(out / "items.png")
    sheet.save(out / "sheet.png")
    print(f"wrote {len(shots)} scenes, sheet.png and items.png to {out}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "check":
        ok = True
        for f in [a for a in sys.argv[2:] if a != "-v"]:
            print(f)
            ok = check(f, verbose="-v" in sys.argv) and ok
        sys.exit(0 if ok else 1)
    elif len(sys.argv) == 4 and sys.argv[1] == "preview":
        preview(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "play":
        story.play(Adventure(sys.argv[2]))
    else:
        print(__doc__)
        sys.exit(1)
