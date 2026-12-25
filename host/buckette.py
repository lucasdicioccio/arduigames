#!/usr/bin/env python3
"""Buckette dashboard: Claude Code limits on the board's screen.

Shows the remaining share of each limit bucket as a big figure and a
coloured bar, when it next refills, which projects used Claude in the last
hour, and the pacing note. Refreshes every minute; tap the screen to refresh
now. Needs the board running games/hostlink.

    python3 host/buckette.py [--alias NAME] [--every SECONDS]

The API key and address come from buckette-cli's config
(~/.config/buckette/context.json, `buckette-cli config init`), read at
startup and never printed or stored anywhere else.
"""
import argparse
import datetime as dt
import json
import os
import time
import urllib.parse
import urllib.request

import dashconf
from hostlink import Board, rgb, wrap

# What to show by default: (tile label, exact bucket title). Override with
# the [buckette] table of ~/.config/arduigames/dashboards.toml.
TILES = [
    ("Weekly limit", "Claude Code weekly limit (personal)"),
    ("5-hour window", "Claude Code 5-hour window (personal)"),
    ("Fable allowance", "Claude Code fable weekly allowance (personal)"),
]
ACTIVITY_LABEL = "claude-code"   # buckets used in the last hour, by this label

BG, FG, DIM = rgb(14, 16, 28), rgb(236, 232, 220), rgb(130, 128, 150)
TRACK = rgb(44, 48, 70)
GOOD, WARN, BAD = rgb(80, 200, 120), rgb(240, 180, 60), rgb(230, 80, 70)
HEAD = rgb(255, 210, 110)

TILE_Y, TILE_H = 26, 70
FOOT_Y = TILE_Y + 3 * TILE_H + 2          # activity + pacing area


# ---------------------------------------------------------------- data
class Api:
    def __init__(self, alias=None):
        with open(os.path.expanduser("~/.config/buckette/context.json")) as f:
            cfg = json.load(f)
        if alias:
            cfg = cfg["contexts"][alias]
        self.base = cfg["base_url"].rstrip("/")
        self._key = cfg["api_key"]

    def get(self, path, **params):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self._key})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)


def next_reset(cfg, now):
    """Next refill time from a bucket's replenish config, or None."""
    sched = (cfg or {}).get("rcSchedule") or {}
    if sched.get("tag") != "Every":
        return None
    unit = {"minutes": 60, "hours": 3600, "days": 86400, "weeks": 7 * 86400}.get(sched.get("unit"))
    if not unit:
        return None
    step = unit * sched.get("count", 1)
    anchor = dt.datetime.fromisoformat(sched["anchor"].replace("Z", "+00:00")).timestamp()
    # first anchor + k*step strictly after now (k may be negative)
    return anchor + ((now - anchor) // step + 1) * step


def fetch(api, tiles=None, activity_label=ACTIVITY_LABEL):
    """Everything the screen shows, as plain values."""
    tiles_conf = tiles or TILES
    now = time.time()
    tiles = []
    pacing = ""
    for label, title in tiles_conf:
        found = [b for b in api.get("/buckets", q=title, status="active", limit=20)
                 if b["bucketMetadata"].get("buckette/bucket-title") == title]
        if not found:
            tiles.append({"label": label, "missing": True})
            continue
        b = found[0]
        dim, res = next(iter(b["bucketResources"].items()))
        cur, cap = res["raAvailable"], res["raMaximum"] or 0
        tiles.append({
            "label": label, "unit": res.get("raUnit", ""), "value": cur, "max": cap,
            "frac": max(0.0, min(1.0, cur / cap)) if cap else None,
            "reset": next_reset(b.get("bucketReplenishConfig"), now),
        })
        pacing = pacing or b["bucketMetadata"].get("buckette/description", "")
    active = api.get("/buckets", label=activity_label, status="active",
                     used_within_hours=1, limit=50)
    names = sorted({short_name(b["bucketMetadata"].get("buckette/bucket-title", "?"))
                    for b in active
                    if "pacing" not in b["bucketMetadata"].get("buckette/labels", [])}
                   - {short_name(t) for _, t in tiles_conf})
    return {"tiles": tiles, "active": names, "pacing": pacing}


def short_name(title):
    """'budgetz (personal)' -> 'budgetz'."""
    return title.split(" (")[0]


# ---------------------------------------------------------------- display
def colour(frac):
    return GOOD if frac > 0.5 else WARN if frac > 0.2 else BAD


def fmt_value(t):
    v, unit = t["value"], t["unit"]
    if unit == "%":
        return f"{v:.0f}%"
    if unit == "usd":
        return f"${v:,.0f}"
    return f"{v:,.0f} {unit}"


def fmt_eta(seconds):
    m = int(seconds // 60)
    d, h, m = m // 1440, m % 1440 // 60, m % 60
    return f"{d}d {h}h" if d else f"{h}h {m:02d}m" if h else f"{m}m"


class Dashboard:
    def __init__(self, board):
        self.b = board
        self.shown = {}

    def frame(self):
        b = self.b
        b.clear(BG)
        b.text(6, 6, "Claude usage", size=2, fg=HEAD)
        self.shown = {}

    def put(self, key, value, draw):
        """Redraw one area only when what it shows changed."""
        if self.shown.get(key) != value:
            draw()
            self.shown[key] = value

    def status(self, text, colour_):
        def draw():
            self.b.fill_rect(150, 4, 90, 18, BG)
            self.b.text(234 - len(text) * 6, 10, text, fg=colour_)
        self.put("status", (text, colour_), draw)

    def show(self, data, now):
        for i, t in enumerate(data["tiles"]):
            y = TILE_Y + i * TILE_H
            eta = fmt_eta(t["reset"] - now) if t.get("reset") else None
            key = (t.get("value"), t.get("max"), t.get("missing"), eta)
            self.put(("tile", i), key, lambda t=t, y=y, eta=eta: self.tile(t, y, eta))
        active = "Active in the last hour: " + (", ".join(data["active"]) or "none")
        self.put("active", active, lambda: self.paragraph(FOOT_Y, active, 3, FG))
        self.put("pacing", data["pacing"],
                 lambda: self.paragraph(FOOT_Y + 36, data["pacing"], 5, DIM))

    def tile(self, t, y, eta):
        b = self.b
        b.fill_rect(0, y, 240, TILE_H, BG)
        b.text(6, y + 4, t["label"], fg=FG)
        if t.get("missing"):
            b.text(6, y + 22, "bucket not found", fg=BAD)
            return
        frac = t["frac"]
        col = colour(frac) if frac is not None else FG
        b.text(6, y + 18, fmt_value(t), size=3, fg=col)
        right = f"of {fmt_value(dict(t, value=t['max']))}" if t["max"] else ""
        b.text(234 - len(right) * 6, y + 30, right, fg=DIM)
        if frac is not None:
            w = 228
            b.fill_round_rect(6, y + 46, w, 10, 4, TRACK)
            if frac > 0:
                b.fill_round_rect(6, y + 46, max(8, int(w * frac)), 10, 4, col)
        b.text(6, y + 59, f"refills in {eta}" if eta else "no refill schedule", fg=DIM)

    def paragraph(self, y, text, lines, colour_):
        self.b.fill_rect(0, y, 240, lines * 10 + 2, BG)
        for i, line in enumerate(wrap(text, 228)[:lines]):
            self.b.text(6, y + 2 + i * 10, line, fg=colour_)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--alias", help="buckette-cli context to use (default: the default one)")
    ap.add_argument("--every", type=int, help="seconds between refreshes (default 60)")
    args = ap.parse_args()
    conf = dashconf.section("buckette")
    args.alias = dashconf.pick(args.alias, conf, "alias", None)
    args.every = dashconf.pick(args.every, conf, "every", 60)
    tiles = ([(e["label"], e["title"]) for e in conf.get("tiles", [])] or TILES)[:3]  # room for 3
    activity_label = conf.get("activity_label", ACTIVITY_LABEL)
    api = Api(args.alias)
    with Board() as board:
        dash = Dashboard(board)
        dash.frame()
        data = None
        while True:
            dash.status("updating", DIM)
            try:
                data = fetch(api, tiles, activity_label)
                dash.status(time.strftime("%H:%M"), DIM)
            except Exception as e:   # network or API trouble: keep the last figures
                print("fetch failed:", type(e).__name__, e)
                dash.status("offline", BAD)
            if data:
                dash.show(data, time.time())
            board.wait_tap(timeout=args.every)    # a tap refreshes at once
            if board.was_reset():                 # the board rebooted: redraw it all
                dash.frame()
            board.flush_taps()


if __name__ == "__main__":
    main()
