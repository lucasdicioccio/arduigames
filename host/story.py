"""A small engine for picture adventures on the HostLink board.

A game is a module (or any object) providing:

    new_state()            -> dict; must hold "room" and "stash" (list of item names)
    title(s)               -> room title, at most 20 characters
    art(s)                 -> 80x50 Pillow image, at most 16 colours (shown 3x)
    describe(s)            -> the room's text
    actions(s)             -> [(label, fn)], fn(s) changes s and returns a message or None
    icon(name, s)          -> 12x10 Pillow image for a stash item
    use_item(s, name)      -> message when the item is tapped in the stash
    counter(s)             -> short text shown on the picture (e.g. "Cartes 2/6"), or None
    START_TEXT (optional)  -> text shown at the very start instead of describe()

An action may leave dice rolls in s["rolls"] (a list of dicts with who
"hero"/"foe", die, ok, label, line, verdict): the screen animates each roll
over the picture before showing the message.

The screen: picture on top, title, up to five lines of text, action buttons
(more than four are paged with a "Suite" button), and the stash. Tap the
picture to read the room again.
"""
import random
import time

from hostlink import Board, rgb, wrap

UI_BG, UI_FG, UI_DIM = rgb(16, 18, 30), rgb(236, 230, 210), rgb(120, 116, 136)
BTN, BTN_HI, BTN_TXT, BTN_MORE = rgb(52, 60, 96), rgb(240, 200, 90), rgb(250, 246, 230), rgb(36, 40, 64)
TITLE, BADGE_BG, BADGE_FG = rgb(255, 210, 110), rgb(16, 18, 30), rgb(255, 230, 140)
SLOT_BG = rgb(24, 30, 64)

AW, AH, SCALE = 80, 50, 3
TITLE_Y, DESC_Y, LINE_H, DESC_LINES = 154, 175, 10, 5
BTN_Y, BTN_H, BTN_W, BTN_X = (227, 257), 26, 114, (4, 122)
STASH_Y, SLOT_W, SLOT_H, SLOTS = 289, 29, 28, 8
ITEM_W, ITEM_H = 12, 10
TEXT_W = 228                               # 38 characters of the size-1 font
TITLE_MAX, LABEL_MAX = 20, (BTN_W - 6) // 6
MORE = "Suite >"


def btn_rect(i):
    return BTN_X[i % 2], BTN_Y[i // 2], BTN_W, BTN_H


def slot_rect(i):
    return 3 + i * SLOT_W, STASH_Y, SLOT_W - 2, SLOT_H


def inside(x, y, r):
    rx, ry, rw, rh = r
    return rx <= x < rx + rw and ry <= y < ry + rh


def page_of(acts, page, more=MORE):
    """The buttons shown for one page: 4 actions, or 3 plus "Suite"."""
    if len(acts) <= 4:
        return acts, 0
    pages = (len(acts) + 2) // 3
    page %= pages
    return acts[page * 3:page * 3 + 3] + [(more, None)], page


def ui(game, key, default):
    """A label in the game's language (game.UI), e.g. the "Suite >" button."""
    return getattr(game, "UI", {}).get(key, default)


BACK = object()   # returned by Screen.tap when the player asks for the menu


def ask_resume(board, game, menu=False):
    """After a reconnect or a reboot of the board: "Continue" (True) or
    "Restart" (False), in the game's language. Launched from the menu, the
    second button is "Menu" instead (still False)."""
    fr = getattr(game, "UI", {}).get("more", MORE) == "Suite >"
    title = "Reconnecté !" if fr else "Reconnected!"
    line = "On reprend où on en était ?" if fr else "Pick up where you left off?"
    labels = ("Continuer", "Recommencer") if fr else ("Continue", "Restart")
    if menu:
        labels = (labels[0], ui(game, "menu", "Menu"))
    board.clear(UI_BG)
    board.text((240 - len(title) * 12) // 2, 100, title, size=2, fg=TITLE)
    board.text((240 - len(line) * 6) // 2, 130, line, fg=UI_FG)
    rects = [(20, 170, 200, 36), (20, 220, 200, 36)]
    for (x, y, w, h), label, bg in zip(rects, labels, (BTN, BTN_MORE)):
        board.fill_round_rect(x, y, w, h, 6, bg)
        board.text(x + (w - len(label) * 12) // 2, y + 11, label, size=2, fg=BTN_TXT, bg=bg)
    board.flush_taps()
    while True:
        tap = board.wait_tap()
        if board.was_reset():           # lost again while asking: ask again
            return ask_resume(board, game, menu)
        if tap is None:
            continue
        for (x, y, w, h), answer in zip(rects, (True, False)):
            if inside(*tap, (x, y, w, h)):
                board.flush_taps()
                return answer


class Screen:
    def __init__(self, board, game, menu=False):
        self.b, self.g = board, game
        self.page = 0
        self.last = {}
        self.menu = menu            # launched from the menu: tapping the title offers it
        self.asking = False         # showing "Menu / Continue" instead of the actions
        self.more = ui(game, "more", MORE)

    def changed(self, key, value):
        if self.last.get(key) == value:
            return False
        self.last[key] = value
        return True

    def draw(self, s, text):
        b, g = self.b, self.g
        if not self.last:
            b.clear(UI_BG)
        art = g.art(s)
        counter = g.counter(s)
        if self.changed("art", art.tobytes()):
            b.image(0, 0, art, scale=SCALE)
            self.last.pop("badge", None)
        if counter and self.changed("badge", counter):
            w = len(counter) * 6 + 8
            b.fill_round_rect(236 - w, 3, w, 13, 4, BADGE_BG)
            b.text(240 - w, 6, counter, fg=BADGE_FG)
        if self.changed("title", g.title(s)):
            b.fill_rect(0, 150, 240, 24, UI_BG)
            b.text(4, TITLE_Y, g.title(s), size=2, fg=TITLE)
        if self.changed("text", text):
            b.fill_rect(0, DESC_Y - 1, 240, DESC_LINES * LINE_H + 1, UI_BG)
            for i, line in enumerate(wrap(text, TEXT_W)[:DESC_LINES]):
                b.text(6, DESC_Y + i * LINE_H, line, fg=UI_FG)
        acts = g.actions(s)
        if self.changed("acts_all", [label for label, _ in acts]):
            self.page = 0
        shown, self.page = page_of(acts, self.page, self.more)
        if self.asking:
            shown = [(ui(g, "menu", "Menu"), None), (ui(g, "resume", "Continue"), None)]
        if self.changed("buttons", [label for label, _ in shown]):
            for i in range(4):
                x, y, w, h = btn_rect(i)
                b.fill_rect(x, y, w, h, UI_BG)
                if i < len(shown):
                    label = shown[i][0]
                    self.button(i, label, BTN_MORE if label == self.more else BTN, BTN_TXT)
        stash = [(n, g.icon(n, s).tobytes()) for n in s["stash"]]
        if self.changed("stash", stash):
            for i in range(SLOTS):
                x, y, w, h = slot_rect(i)
                b.fill_round_rect(x, y, w, h, 3, SLOT_BG)
                if i < len(s["stash"]):
                    b.image(x + (w - ITEM_W * 2) // 2, y + (h - ITEM_H * 2) // 2,
                            g.icon(s["stash"][i], s), scale=2)

    def show_rolls(self, s):
        """Animate the dice rolls an action made, one after the other."""
        rolls = s.pop("rolls", None)
        if not rolls:
            return
        b = self.b
        for r in rolls:
            hero = r["who"] == "hero"
            face, edge = (rgb(255, 212, 72), rgb(150, 100, 20)) if hero else \
                         (rgb(220, 70, 60), rgb(110, 20, 20))
            b.fill_round_rect(30, 8, 180, 134, 10, UI_BG)
            b.text(120 - len(r["label"]) * 6, 14, r["label"], size=2, fg=TITLE)
            cx, cy, rad = 120, 66, 30
            pts = [(cx + int(rad * c), cy + int(rad * d)) for c, d in
                   ((0, -1), (0.87, -0.5), (0.87, 0.5), (0, 1), (-0.87, 0.5), (-0.87, -0.5))]
            for i in range(6):          # a hexagon: the outline of a d20
                b.fill_triangle(cx, cy, *pts[i], *pts[(i + 1) % 6], edge)
            inner = [(cx + (x - cx) * 4 // 5, cy + (y - cy) * 4 // 5) for x, y in pts]
            for i in range(6):
                b.fill_triangle(cx, cy, *inner[i], *inner[(i + 1) % 6], face)
            for n in [random.randint(1, 20) for _ in range(5)] + [r["die"]]:
                b.fill_rect(cx - 18, cy - 10, 36, 21, face)
                t = str(n)
                b.text(cx - len(t) * 9, cy - 10, t, size=3, fg=rgb(30, 24, 20), bg=face)
                time.sleep(0.07)
            big = len(r["line"]) * 12 <= 176
            b.text(120 - len(r["line"]) * (6 if big else 3), 102 if big else 106, r["line"],
                   size=2 if big else 1, fg=UI_FG)
            v = r["verdict"]
            b.text(120 - len(v) * 6, 122, v, size=2,
                   fg=rgb(120, 230, 120) if r["ok"] == hero else rgb(255, 120, 100))
            time.sleep(1.0)
        self.last.pop("art", None)      # redraw the picture under the dice
        self.last.pop("badge", None)

    def button(self, i, label, bg, fg):
        x, y, w, h = btn_rect(i)
        self.b.fill_round_rect(x, y, w, h, 5, bg)
        self.b.text(x + (w - len(label) * 6) // 2, y + 9, label, fg=fg, bg=bg)

    def tap(self, s, x, y):
        """Handle a tap; returns the text to show, or None to ignore the tap."""
        g = self.g
        if self.asking:             # "Menu" or "Continue"
            for i in range(2):
                if inside(x, y, btn_rect(i)):
                    self.asking = False
                    self.last.pop("buttons", None)
                    return BACK if i == 0 else self.last.get("text")
            return None
        if self.menu and 150 <= y < 174:   # tap on the title: offer the menu
            self.asking = True
            self.last.pop("buttons", None)
            return self.last.get("text")
        shown, _ = page_of(g.actions(s), self.page, self.more)
        for i, (label, fn) in enumerate(shown):
            if inside(x, y, btn_rect(i)):
                self.button(i, label, BTN_HI, rgb(30, 30, 40))
                self.last.pop("buttons", None)
                time.sleep(0.08)
                if fn is None:          # "Suite": next page of actions
                    self.page += 1
                    return self.last.get("text")
                msg = fn(s)
                self.show_rolls(s)
                return msg or g.describe(s)
        for i, name in enumerate(list(s["stash"])):
            if inside(x, y, slot_rect(i)):
                msg = g.use_item(s, name)
                self.show_rolls(s)
                return msg
        if y < 150:
            return g.describe(s)
        return None


def play(game, port=None, board=None, state=None):
    """Play a game. Standalone it opens the board and never returns; given a
    board (from the menu), tapping the title offers "Menu", and choosing it
    returns the game state, so the menu can resume it later."""
    if board is None:
        with Board(port) as b:
            return run(game, b, state, menu=False)
    return run(game, board, state, menu=True)


def run(game, board, state=None, menu=False):
    s = state or game.new_state()
    screen = Screen(board, game, menu)
    text = (game.describe(s) if state else
            getattr(game, "START_TEXT", None) or game.describe(s))
    screen.draw(s, text)
    while True:
        tap = board.wait_tap()
        if board.was_reset():   # reconnected or rebooted: the screen is lost
            if not ask_resume(board, game, menu):
                if menu:            # back to the list, game kept in progress
                    board.flush_taps()
                    return s
                s.clear()
                s.update(game.new_state())
                text = getattr(game, "START_TEXT", None) or game.describe(s)
            screen.last = {}
            screen.asking = False
            screen.draw(s, text)
            board.flush_taps()
            continue
        if tap is None:
            continue
        new_text = screen.tap(s, *tap)
        if new_text is BACK:
            board.flush_taps()
            return s
        if new_text is not None:
            text = new_text
            screen.draw(s, text)
        board.flush_taps()      # ignore taps made while drawing


# ---------------------------------------------------------------- checks
def check_state(game, s, where):
    """Everything the screen would show for s must fit."""
    assert len(game.title(s)) <= TITLE_MAX, (where, game.title(s))
    lines = wrap(game.describe(s), TEXT_W)
    assert len(lines) <= DESC_LINES, (where, len(lines), game.describe(s))
    assert len(s["stash"]) <= SLOTS, (where, s["stash"])
    assert len(set(s["stash"])) == len(s["stash"]), (where, "duplicate item", s["stash"])
    img = game.art(s)
    assert img.size == (AW, AH), (where, img.size)
    assert len(set(img.getdata())) <= 16, (where, "too many colours")
    for label, _ in game.actions(s):
        assert len(label) <= LABEL_MAX, (where, label)
    for n in s["stash"]:
        assert game.icon(n, s).size == (ITEM_W, ITEM_H), n


def check_message(where, msg):
    if msg:
        assert len(wrap(msg, TEXT_W)) <= DESC_LINES, (where, msg)


def random_games(game, n=3000, steps=400, seed=1, won=lambda s: False):
    """Play n random games: every screen must fit, and report how many won.
    Taps buttons and stash items at random (like a small child would)."""
    import copy
    rng = random.Random(seed)
    wins, rooms = 0, set()
    for _ in range(n):
        s = game.new_state()
        for step in range(steps):
            check_state(game, s, s["room"])
            rooms.add(s["room"])
            acts = game.actions(s)
            choices = [("act", a) for a in acts] + [("item", it) for it in s["stash"]]
            kind, c = rng.choice(choices)
            before = copy.deepcopy(s)
            msg = c[1](s) if kind == "act" else game.use_item(s, c)
            s.pop("rolls", None)
            check_message((before["room"], c[0] if kind == "act" else c), msg)
            if won(s):
                wins += 1
                break
    return wins, rooms
