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
import re
import sys
import tomllib

import artkit
import story
from hostlink import wrap

UI_TEXT = {
    "fr": {"more": "Suite >", "menu": "Menu", "resume": "Continuer", "again": "Rejouer",
           "left": "Encore {n} à trouver.", "found_all": "Tu as tout trouvé !"},
    "en": {"more": "More >", "menu": "Menu", "resume": "Continue", "again": "Play again",
           "left": "{n} more to find.", "found_all": "You found them all!"},
}
COND_RE = re.compile(r"^(!?)(has:|visited:|count(?:>=|<=|=|<|>))?([\w-]+)$")
EFFECT_VERBS = {"set", "clear", "give", "take", "go", "found", "hint", "end"}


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

    # ---- conditions and effects
    def holds(self, s, cond):
        """Space-separated tests that must all hold; " | " separates alternatives."""
        return any(self._holds_all(s, alt) for alt in (cond or "").split("|"))

    def _holds_all(self, s, cond):
        for tok in cond.split():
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
            else:
                raise StoryError(f"unknown effect {eff!r}")
        return extra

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
        return s

    def title(self, s):
        return self.rooms[s["room"]]["title"]

    def art(self, s):
        room = self.rooms[s["room"]]
        return artkit.render(room.get("art", [["fill", "K"]]), self.pal, self.sprites,
                             when=lambda c: self.holds(s, c), icons=self.icons)

    def describe(self, s):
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
        if not c or s["room"] in self.final_rooms:
            return None
        return f"{c['label']} {s['count']}/{c['total']}"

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
    "actions": {"label", "when", "do", "say", "go"},
    "item": {"icon", "text", "use"}, "use": {"when", "do", "say"}, "hints": {"when", "text"},
}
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


def static_check(adv):
    """Problems a reader would hit: missing rooms/items, typos in flags,
    texts too long. Returns (errors, warnings)."""
    errors, warnings = [], []
    key_check(adv, errors)
    rooms, items = adv.rooms, adv.items
    flags_set, flags_used = set(), set()

    def conds(c, where):
        for tok in (c or "").replace("|", " ").split():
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
    for f in sorted(flags_used - flags_set):
        errors.append(f"flag {f!r} is tested but never set (typo?)")
    for f in sorted(flags_set - flags_used):
        warnings.append(f"flag {f!r} is set but never tested")
    return errors, warnings


def walkthrough(adv, verbose=False):
    """Play meta.walkthrough: labels of actions, or item:NAME to tap an item."""
    s = adv.new_state()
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
        wins, seen = story.random_games(adv, n=games, steps=steps,
                                        won=lambda s: s["room"] in adv.final_rooms)
    except (StoryError, AssertionError, KeyError, ValueError) as e:
        print(f"  ERROR: {e}")
        return False
    unseen = set(adv.rooms) - seen - adv.final_rooms
    if unseen:
        print(f"  note: random play never reached {sorted(unseen)} (fine if they are deep)")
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
