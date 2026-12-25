#!/usr/bin/env python3
"""projectz dashboard: one project per screen, rotating every 30 s or on a tap.

Shows how much of the pinned plan is done (features and steps), the plan's
status mix, and how many decisions wait on a person: unanswered chat forms,
developer escalations with the decisions they wait on (their unanswered
questions), and pull requests awaiting merge (cards in review with a PR
link; reviews without one are shown apart, as they are probably stale). Above
five escalations the tile turns red. Refreshes every
minute. Needs the board running games/hostlink.

    python3 host/projectz_dash.py [--key NAME ...] [--base-url URL] [--every S] [--rotate S]

Keys are projectz key files: ~/.config/projectz/<NAME>.key. Which ones, in
what order and under what name come from --key, else the [projectz] table of
~/.config/arduigames/dashboards.toml (see dashboards.example.toml), else every
key file the server accepts. Two keys for the same project show it once. The
server comes from --base-url, the config's base_url, $PROJECTZ_BASE_URL, or
the first base URL in ~/.config/projectz/repos.conf. Keys are read at
startup and never printed.
"""
import argparse
import json
import os
import pathlib
import threading
import time
import urllib.request
from collections import Counter

import dashconf
from hostlink import Board, rgb

CONF = pathlib.Path.home() / ".config" / "projectz"

BG, FG, DIM = rgb(14, 16, 28), rgb(236, 232, 220), rgb(130, 128, 150)
TRACK, HEAD = rgb(44, 48, 70), rgb(255, 210, 110)
GOOD, WARN, BAD = rgb(80, 200, 120), rgb(240, 180, 60), rgb(230, 80, 70)
TILE, TILE_HOT, TILE_ALARM = rgb(30, 34, 56), rgb(96, 60, 20), rgb(150, 28, 28)
STATUS_COLOURS = [("untriaged", rgb(110, 110, 130)), ("todo", rgb(70, 110, 190)),
                  ("doing", rgb(240, 180, 60)), ("review", rgb(190, 110, 220)),
                  ("done", rgb(80, 200, 120))]
DECISIONS = [("forms", "Chat forms"), ("escalations", "Escalations"),
             ("review", "Awaiting merge")]
ALARM_ABOVE = {"escalations": 5}   # tile turns red above this many


# ---------------------------------------------------------------- data
def base_url(arg):
    if arg:
        return arg.rstrip("/")
    if os.environ.get("PROJECTZ_BASE_URL"):
        return os.environ["PROJECTZ_BASE_URL"].rstrip("/")
    for line in (CONF / "repos.conf").read_text().splitlines():
        parts = line.split()
        if parts and not line.startswith("#") and len(parts) >= 4:
            return parts[3].rstrip("/")
    raise SystemExit("no projectz server: pass --base-url or set PROJECTZ_BASE_URL")


class Project:
    def __init__(self, base, key_name, label=None):
        self.base, self.name, self.label = base, key_name, label
        self._key = (CONF / f"{key_name}.key").read_text().strip()
        self.id = self.title = None
        self.data, self.error, self.fetched = None, None, 0.0

    def get(self, path):
        req = urllib.request.Request(self.base + path,
                                     headers={"Authorization": "Bearer " + self._key})
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.load(r)

    def connect(self):
        who = self.get("/whoami")
        self.id = who["projectId"]
        self.title = self.label or who.get("projectName") or self.name

    def refresh(self):
        try:
            ov = self.get(f"/projects/{self.id}/overview")
            forms = self.get(f"/projects/{self.id}/chat-pending-forms")
            steps = ov.get("steps") or []
            cards = [c for s in steps for c in s.get("features", [])]
            status = Counter(c.get("status") for c in cards)
            done_steps = sum(1 for s in steps if s.get("status") == "done")
            reviews = [c for c in cards if c.get("status") == "review"]
            escalations = ov.get("developerEscalations") or []
            decisions = pending_decisions(self, escalations) if escalations else 0
            with_pr = sum(1 for c in reviews if has_pr(c))
            self.data = {
                "pinned": bool(ov.get("pinnedPlan")),
                "features": len(cards), "done": status.get("done", 0), "status": status,
                "steps": len(steps), "done_steps": done_steps,
                "forms": forms.get("count", 0),
                "escalations": len(escalations),
                "decisions": decisions,                     # their unanswered questions
                "review": with_pr,                          # a PR waits on a merge
                "review_nopr": len(reviews) - with_pr,      # in review, but no PR linked
            }
            self.error = None
        except Exception as e:      # keep the last figures, say it's stale
            self.error = f"{type(e).__name__}"
            print(f"{self.name}: refresh failed: {e}")
        self.fetched = time.time()


PR_KINDS = {"pull_request", "merge_request"}


def has_pr(card):
    """Does a card carry a pull/merge request link? The links live in its
    notes' metadata ("rampup/links"), sometimes also on the card itself."""
    links = list(card.get("links") or [])
    for note in card.get("notes") or []:
        links += (note.get("metadata") or {}).get("rampup/links") or []
    return any(isinstance(l, dict) and l.get("kind") in PR_KINDS for l in links)


def pending_decisions(project, escalations):
    """Questions waiting on open escalations. An escalation's questions are all
    answered by the resolution that closes it (a question needing clarification
    becomes a new escalation), so every question on an open one is pending; an
    escalation filed without questions is one decision. The questions are in
    the escalation feature's metadata ("rampup/questions")."""
    features = {f["id"]: f for f in project.get(f"/projects/{project.id}/features")}
    total = 0
    for e in escalations:
        meta = (features.get(e.get("escalationFeatureId")) or {}).get("metadata") or {}
        questions = meta.get("rampup/questions")
        total += max(1, len(questions) if isinstance(questions, (list, dict)) else 0)
    return total


def usable_projects(base, entries):
    """entries: [(key file name, display name or None)]; keeps the ones the
    server accepts, once per project."""
    found, seen = [], set()
    for key, label in entries:
        p = Project(base, key, label)
        try:
            p.connect()
        except Exception as e:
            print(f"skipping {key}: {e}")
            continue
        if p.id in seen:
            print(f"skipping {key}: same project as an earlier key")
            continue
        seen.add(p.id)
        found.append(p)
    return found


def entries_from(cli_keys, conf):
    if cli_keys:
        return [(k, None) for k in cli_keys]
    if conf.get("projects"):
        return [(e["key"], e.get("name")) for e in conf["projects"]]
    return [(p.stem, None) for p in sorted(CONF.glob("*.key"))]


# ---------------------------------------------------------------- display
class Dashboard:
    def __init__(self, board):
        self.b = board
        self.shown = {}

    def put(self, key, value, draw):
        if self.shown.get(key) != value:
            draw()
            self.shown[key] = value

    def show(self, p, index, total):
        b = self.b
        d = p.data
        self.put("frame", (p.name,), lambda: b.clear(BG))
        self.put("head", (p.title, index, total), lambda: self.header(p.title, index, total))
        state = "error" if p.error else time.strftime("%H:%M", time.localtime(p.fetched)) \
            if p.fetched else "loading"
        self.put("state", state, lambda: self.state(state, BAD if p.error else DIM))
        if d is None:
            return
        self.put("completion", (d["done"], d["features"], d["done_steps"], d["steps"],
                                d["pinned"]), lambda: self.completion(d))
        self.put("mix", tuple(sorted(d["status"].items())), lambda: self.mix(d))
        for i, (key, label) in enumerate(DECISIONS):
            extra = (f"+{d['review_nopr']} in review, no PR" if key == "review" and d.get("review_nopr")
                     else f"{d['decisions']} decision{'s' * (d['decisions'] != 1)} pending"
                     if key == "escalations" and d.get("decisions") else "")
            alarm = d[key] > ALARM_ABOVE.get(key, float("inf"))
            self.put(("tile", i), (d[key], extra, alarm),
                     lambda i=i, key=key, label=label, extra=extra, alarm=alarm:
                     self.tile(i, label, d[key], extra, alarm))

    def header(self, title, index, total):
        b = self.b
        b.fill_rect(0, 0, 240, 26, BG)
        b.text(6, 6, title[:15], size=2, fg=HEAD)
        page = f"{index + 1}/{total}"
        b.text(234 - len(page) * 6, 4, page, fg=DIM)

    def state(self, text, colour):
        self.b.fill_rect(150, 14, 90, 10, BG)
        self.b.text(234 - len(text) * 6, 15, text, fg=colour)

    def completion(self, d):
        b = self.b
        b.fill_rect(0, 30, 240, 100, BG)
        if not d["pinned"] or not d["features"]:
            b.text(6, 40, "No pinned plan", size=2, fg=DIM)
            return
        frac = d["done"] / d["features"]
        col = GOOD if frac >= 0.75 else WARN if frac >= 0.35 else FG
        b.text(6, 36, f"{frac * 100:.0f}%", size=5, fg=col)
        b.text(130, 44, "of the plan", fg=DIM)
        b.text(130, 56, "is done", fg=DIM)
        b.fill_round_rect(6, 82, 228, 12, 5, TRACK)
        if frac > 0:
            b.fill_round_rect(6, 82, max(10, int(228 * frac)), 12, 5, col)
        b.text(6, 100, f"{d['done']} of {d['features']} features", fg=FG)
        b.text(6, 112, f"{d['done_steps']} of {d['steps']} steps done", fg=DIM)

    def mix(self, d):
        """One strip, its width split by status, with counts underneath."""
        b = self.b
        b.fill_rect(0, 130, 240, 44, BG)
        total = max(1, d["features"])
        x = 6
        for name, col in STATUS_COLOURS:
            w = round(228 * d["status"].get(name, 0) / total)
            if w:
                b.fill_rect(x, 134, min(w, 234 - x), 8, col)
                x += w
        for i, (name, col) in enumerate(STATUS_COLOURS):
            cx = 6 + i * 46
            b.fill_rect(cx, 150, 6, 6, col)
            b.text(cx + 9, 149, str(d["status"].get(name, 0)), fg=FG)
            b.text(cx, 161, name[:7], fg=DIM)

    def tile(self, i, label, n, extra="", alarm=False):
        b = self.b
        y = 180 + i * 46
        hot = n > 0
        b.fill_round_rect(6, y, 228, 40, 6, TILE_ALARM if alarm else TILE_HOT if hot else TILE)
        if extra:   # a second line: reviews without a PR, decisions pending
            b.text(16, y + 10, label, fg=FG)
            b.text(16, y + 23, extra, fg=FG if alarm else WARN)
        else:
            b.text(16, y + 16, label, fg=FG)
        num = str(n)
        b.text(222 - len(num) * 18, y + 8, num, size=3,
               fg=FG if alarm else WARN if hot else DIM)

    def reset(self):
        self.shown = {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--key", action="append", help="key file name in ~/.config/projectz (repeatable)")
    ap.add_argument("--base-url")
    ap.add_argument("--every", type=int, help="seconds between refreshes (default 60)")
    ap.add_argument("--rotate", type=int,
                    help="seconds before moving to the next project (default 30; 0: only on tap)")
    args = ap.parse_args()
    conf = dashconf.section("projectz")
    args.every = dashconf.pick(args.every, conf, "every", 60)
    args.rotate = dashconf.pick(args.rotate, conf, "rotate", 30)
    base = base_url(args.base_url or conf.get("base_url"))
    projects = usable_projects(base, entries_from(args.key, conf))
    if not projects:
        raise SystemExit("no usable projectz key")
    print("projects:", ", ".join(p.title for p in projects))

    def refresher():                # keep every project fresh in the background
        while True:
            for p in projects:
                if time.time() - p.fetched >= args.every:
                    p.refresh()
            time.sleep(2)

    projects[0].refresh()
    threading.Thread(target=refresher, daemon=True).start()
    with Board() as board:
        dash = Dashboard(board)
        i, shown_at = 0, time.time()
        while True:
            dash.show(projects[i], i, len(projects))
            left = shown_at + args.rotate - time.time() if args.rotate > 0 else 5
            tapped = board.wait_tap(timeout=max(0.1, min(5, left)))
            if board.was_reset():                   # the board rebooted: redraw it all
                board.flush_taps()
                dash.reset()
                continue
            if tapped or (args.rotate > 0 and time.time() - shown_at >= args.rotate):
                board.flush_taps()                  # tap, or rotation time: next project
                i = (i + 1) % len(projects)
                shown_at = time.time()
                dash.reset()


if __name__ == "__main__":
    main()
