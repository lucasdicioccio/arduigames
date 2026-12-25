#!/usr/bin/env python3
"""projectz dashboard: one project per screen, rotating every 30 s or on a tap.

Shows how much of the pinned plan is done (features and steps), the plan's
status mix, and how many decisions wait on a person: unanswered chat forms,
developer escalations and pull requests awaiting merge. Refreshes every
minute. Needs the board running games/hostlink.

    python3 host/projectz_dash.py [--key NAME ...] [--base-url URL] [--every S] [--rotate S]

Keys are projectz key files: ~/.config/projectz/<NAME>.key. Without --key,
every key file there that the server accepts is used, one screen each. The
server comes from --base-url, $PROJECTZ_BASE_URL, or the first base URL in
~/.config/projectz/repos.conf. Keys are read at startup and never printed.
"""
import argparse
import json
import os
import pathlib
import threading
import time
import urllib.request
from collections import Counter

from hostlink import Board, rgb

CONF = pathlib.Path.home() / ".config" / "projectz"

BG, FG, DIM = rgb(14, 16, 28), rgb(236, 232, 220), rgb(130, 128, 150)
TRACK, HEAD = rgb(44, 48, 70), rgb(255, 210, 110)
GOOD, WARN, BAD = rgb(80, 200, 120), rgb(240, 180, 60), rgb(230, 80, 70)
TILE, TILE_HOT = rgb(30, 34, 56), rgb(96, 60, 20)
STATUS_COLOURS = [("untriaged", rgb(110, 110, 130)), ("todo", rgb(70, 110, 190)),
                  ("doing", rgb(240, 180, 60)), ("review", rgb(190, 110, 220)),
                  ("done", rgb(80, 200, 120))]
DECISIONS = [("forms", "Chat forms"), ("escalations", "Escalations"),
             ("review", "Awaiting merge")]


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
    def __init__(self, base, key_name):
        self.base, self.name = base, key_name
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
        self.id, self.title = who["projectId"], who.get("projectName") or self.name

    def refresh(self):
        try:
            ov = self.get(f"/projects/{self.id}/overview")
            forms = self.get(f"/projects/{self.id}/chat-pending-forms")
            steps = ov.get("steps") or []
            cards = [c for s in steps for c in s.get("features", [])]
            status = Counter(c.get("status") for c in cards)
            done_steps = sum(1 for s in steps if s.get("status") == "done")
            self.data = {
                "pinned": bool(ov.get("pinnedPlan")),
                "features": len(cards), "done": status.get("done", 0), "status": status,
                "steps": len(steps), "done_steps": done_steps,
                "forms": forms.get("count", 0),
                "escalations": len(ov.get("developerEscalations") or []),
                "review": status.get("review", 0),
            }
            self.error = None
        except Exception as e:      # keep the last figures, say it's stale
            self.error = f"{type(e).__name__}"
            print(f"{self.name}: refresh failed: {e}")
        self.fetched = time.time()


def usable_projects(base, names):
    found = []
    for n in names:
        p = Project(base, n)
        try:
            p.connect()
            found.append(p)
        except Exception as e:
            print(f"skipping {n}: {e}")
    return found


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
            self.put(("tile", i), d[key], lambda i=i, key=key, label=label:
                     self.tile(i, label, d[key]))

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

    def tile(self, i, label, n):
        b = self.b
        y = 180 + i * 46
        hot = n > 0
        b.fill_round_rect(6, y, 228, 40, 6, TILE_HOT if hot else TILE)
        b.text(16, y + 16, label, fg=FG)
        num = str(n)
        b.text(222 - len(num) * 18, y + 8, num, size=3, fg=WARN if hot else DIM)

    def reset(self):
        self.shown = {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--key", action="append", help="key file name in ~/.config/projectz (repeatable)")
    ap.add_argument("--base-url")
    ap.add_argument("--every", type=int, default=60, help="seconds between refreshes")
    ap.add_argument("--rotate", type=int, default=30,
                    help="seconds before moving to the next project (0: only on tap)")
    args = ap.parse_args()
    base = base_url(args.base_url)
    names = args.key or sorted(p.stem for p in CONF.glob("*.key"))
    projects = usable_projects(base, names)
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
            if tapped or (args.rotate > 0 and time.time() - shown_at >= args.rotate):
                board.flush_taps()                  # tap, or rotation time: next project
                i = (i + 1) % len(projects)
                shown_at = time.time()
                dash.reset()


if __name__ == "__main__":
    main()
