#!/usr/bin/env python3
"""The adventure menu: every adventure, with its picture. Tap one to play;
during a game, tap the room title for "Menu / Continue". Games left for the
menu resume where they were.

    python3 host/arcade.py            on the board (flash games/hostlink first)
    python3 host/arcade.py --list     list the adventures
    python3 host/arcade.py --preview FILE.png   draw the menu pages to a PNG

Adventures are host/adventures/*.toml (see docs/ADVENTURES.md), plus the
ones written in Python (noel.py).
"""
import importlib
import pathlib
import sys

import story
import storyfile
from hostlink import Board, rgb

HERE = pathlib.Path(__file__).resolve().parent
BG, FG, DIM = rgb(16, 18, 30), rgb(236, 230, 210), rgb(140, 136, 156)
HEAD, ROW, ROW_HI, GOLD = rgb(36, 40, 64), rgb(26, 30, 50), rgb(240, 200, 90), rgb(255, 210, 110)
ROW_Y, ROW_H, ROWS = 28, 56, 5          # five adventures per page
NAV_Y = ROW_Y + ROWS * ROW_H + 2        # 310: page buttons

FLAG = {"fr": "FR", "en": "EN"}
WHO = {("kids", "fr"): "enfants", ("adults", "fr"): "adultes",
       ("kids", "en"): "kids", ("adults", "en"): "grown-ups"}
SIZE = {"fr": "{n} lieux", "en": "{n} places"}

# The adventures written as Python modules.
MODULES = [
    ("noel", "Les cartes du Père Noël", "fr", "kids", 20),
]


class Entry:
    def __init__(self, game, title, lang, audience, places, cover):
        self.game, self.title, self.lang = game, title, lang
        self.audience, self.places, self.cover = audience, places, cover
        self.state = None               # a game in progress

    @property
    def tag(self):
        return (f"{FLAG.get(self.lang, self.lang)} · {WHO.get((self.audience, self.lang), self.audience)}"
                f" · {SIZE.get(self.lang, SIZE['en']).format(n=self.places)}")


def load():
    entries = []
    for f in sorted((HERE / "adventures").glob("*.toml")):
        try:                        # skip drafts that don't pass the checker yet
            adv = storyfile.Adventure(f)
            errors, _ = storyfile.static_check(adv)
            if errors:
                raise storyfile.StoryError(errors[0])
            storyfile.walkthrough(adv)
        except Exception as e:
            print(f"skipping {f.name}: {e}", file=sys.stderr)
            continue
        m = adv.meta
        entries.append(Entry(adv, m["title"], adv.lang, m.get("audience", "kids"),
                             len(adv.rooms) - len(adv.final_rooms), adv.cover()))
    for mod, title, lang, audience, places in MODULES:
        g = importlib.import_module(mod)
        entries.append(Entry(g, title, lang, audience, places, g.art(g.new_state())))
    # kids first, then by language and title
    entries.sort(key=lambda e: (e.audience != "kids", e.lang, e.title))
    return entries


class Menu:
    def __init__(self, board, entries):
        self.b, self.e = board, entries
        self.page = 0
        self.pages = max(1, (len(entries) + ROWS - 1) // ROWS)

    def draw(self):
        b = self.b
        b.clear(BG)
        b.fill_rect(0, 0, 240, 24, HEAD)
        b.text(6, 5, "Aventures", size=2, fg=GOLD, bg=HEAD)
        if self.pages > 1:
            b.text(176, 9, f"{self.page + 1}/{self.pages}", fg=DIM, bg=HEAD)
        for i, e in enumerate(self.shown()):
            self.row(i, e)
        if self.pages > 1:
            b.text(6, NAV_Y, "< prev", fg=FG)
            b.text(196, NAV_Y, "next >", fg=FG)

    def shown(self):
        return self.e[self.page * ROWS:(self.page + 1) * ROWS]

    def row(self, i, e, hi=False):
        b = self.b
        y = ROW_Y + i * ROW_H
        b.fill_round_rect(2, y, 236, ROW_H - 4, 4, ROW_HI if hi else ROW)
        b.image(4, y + 1, e.cover, scale=1)
        fg = rgb(30, 30, 40) if hi else FG
        bg = ROW_HI if hi else ROW
        title = e.title if len(e.title) <= 24 else e.title[:23] + "."
        b.text(88, y + 6, title, fg=GOLD if not hi else fg, bg=bg)
        b.text(88, y + 20, e.tag, fg=fg if hi else DIM, bg=bg)
        if e.state is not None:
            b.text(88, y + 34, "> en cours" if e.lang == "fr" else "> in progress", fg=fg, bg=bg)

    def tap(self, x, y):
        """Returns the chosen entry, or None."""
        if y >= NAV_Y - 2 and self.pages > 1:
            self.page = (self.page + (1 if x >= 120 else -1)) % self.pages
            self.draw()
            return None
        i = (y - ROW_Y) // ROW_H
        shown = self.shown()
        if y >= ROW_Y and 0 <= i < len(shown):
            self.row(i, shown[i], hi=True)
            return shown[i]
        return None


def run(port=None):
    entries = load()
    with Board(port) as board:
        menu = Menu(board, entries)
        menu.draw()
        while True:
            tap = board.wait_tap()
            if board.was_reset():
                menu.draw()
                board.flush_taps()
                continue
            if tap is None:
                continue
            e = menu.tap(*tap)
            board.flush_taps()
            if e is None:
                continue
            state = story.play(e.game, board=board, state=e.state)
            final = getattr(e.game, "final_rooms", ())
            e.state = None if state.get("room") in final else state
            menu.draw()


def preview(path):
    from PIL import Image, ImageDraw
    entries = load()
    pages = (len(entries) + ROWS - 1) // ROWS
    sheet = Image.new("RGB", (pages * 250, 320), (16, 18, 30))
    d = ImageDraw.Draw(sheet)
    for p in range(pages):
        ox = p * 250
        d.rectangle([ox, 0, ox + 239, 23], fill=(36, 40, 64))
        d.text((ox + 6, 6), "Aventures", fill=(255, 210, 110))
        for i, e in enumerate(entries[p * ROWS:(p + 1) * ROWS]):
            y = ROW_Y + i * ROW_H
            d.rounded_rectangle([ox + 2, y, ox + 237, y + ROW_H - 5], 4, fill=(26, 30, 50))
            sheet.paste(e.cover, (ox + 4, y + 1))
            d.text((ox + 88, y + 6), e.title[:24], fill=(255, 210, 110))
            d.text((ox + 88, y + 20), e.tag.replace("·", "-"), fill=(140, 136, 156))
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
    sheet.save(path)
    print(f"wrote {path} ({len(entries)} adventures, {pages} page(s))")


if __name__ == "__main__":
    if "--list" in sys.argv:
        for e in load():
            print(f"{e.title:28} {e.tag}")
    elif "--preview" in sys.argv:
        preview(sys.argv[sys.argv.index("--preview") + 1])
    else:
        run()
