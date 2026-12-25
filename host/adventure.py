#!/usr/bin/env python3
"""Gull Point: a short adventure played on the board through HostLink.

The board (running games/hostlink) is only the screen and touch panel: this
script holds the story, draws the scenes with Pillow and sends them over USB.

    python3 host/adventure.py             # play on the board
    python3 host/adventure.py --preview D # save every scene as PNGs in D

Screen: scene art at the top, room name and text, up to four action buttons,
and the stash along the bottom. Tap an item in the stash to look at it (some
items do something when tapped). Tap the picture to read the room again.
"""
import random
import sys
import time

from PIL import Image, ImageDraw

from hostlink import Board, rgb, wrap

# ---------------------------------------------------------------- palette
# One 16-colour palette for all art, so scenes are sent without loss.
PAL = {
    "night": (18, 22, 58), "dusk": (70, 50, 112), "pink": (168, 92, 128),
    "sea": (30, 62, 112), "foam": (96, 140, 186), "sand": (206, 176, 116),
    "sand2": (156, 124, 82), "rock": (100, 96, 108), "rock2": (52, 48, 64),
    "white": (236, 236, 226), "red": (192, 52, 52), "wood": (128, 80, 42),
    "wood2": (82, 52, 30), "gold": (255, 218, 92), "black": (8, 8, 14),
    "green": (58, 108, 78),
}
C = {k: rgb(*v) for k, v in PAL.items()}
UI_BG, UI_FG, UI_DIM = rgb(16, 18, 30), rgb(236, 230, 210), rgb(140, 136, 150)
BTN, BTN_HI, BTN_TXT = rgb(52, 60, 96), rgb(240, 200, 90), rgb(250, 246, 230)
TITLE = rgb(255, 210, 110)

AW, AH, SCALE = 80, 50, 3                 # art is 80x50, shown 240x150
TITLE_Y, DESC_Y, LINE_H, DESC_LINES = 154, 176, 10, 5
BTN_Y, BTN_H, BTN_W = (228, 258), 26, 114
BTN_X = (4, 122)
STASH_Y, SLOT_W, SLOT_H, SLOTS = 290, 38, 28, 6
TEXT_W = 228                              # 38 characters of the size-1 font


# ---------------------------------------------------------------- art
def canvas():
    im = Image.new("RGB", (AW, AH), PAL["black"])
    return im, ImageDraw.Draw(im)


def sky(d, y1, stars=True, seed=1):
    """Dusk sky from night (top) to pink (horizon at y1), dithered bands."""
    bands = [("night", 0), ("dusk", y1 * 4 // 10), ("pink", y1 * 8 // 10)]
    for i, (col, y0) in enumerate(bands):
        end = bands[i + 1][1] if i + 1 < len(bands) else y1
        d.rectangle([0, y0, AW - 1, end - 1], fill=PAL[col])
        if i:  # checker dither one row above each band edge
            prev = PAL[bands[i - 1][0]]
            for x in range(0, AW, 2):
                d.point((x + (y0 % 2), y0), fill=prev)
    if stars:
        r = random.Random(seed)
        for _ in range(14):
            d.point((r.randrange(AW), r.randrange(y1 * 4 // 10)), fill=PAL["white"])


def sea(d, y0, y1, seed=2):
    d.rectangle([0, y0, AW - 1, y1], fill=PAL["sea"])
    r = random.Random(seed)
    for _ in range(18):
        x, y = r.randrange(AW), r.randrange(y0 + 1, y1 + 1)
        d.line([x, y, x + r.randrange(2, 6), y], fill=PAL["foam"])


def lighthouse(d, x, y, h, lit):
    """Small tower with its base centred on x, top at y."""
    w_top, w_bot = 3, 5
    d.polygon([(x - w_top, y + 4), (x + w_top, y + 4), (x + w_bot, y + h), (x - w_bot, y + h)],
              fill=PAL["white"])
    for k in range(y + 8, y + h - 1, 6):
        d.rectangle([x - 4, k, x + 4, k + 2], fill=PAL["red"])
    d.rectangle([x - 2, y + 1, x + 2, y + 3], fill=PAL["gold"] if lit else PAL["rock2"])
    d.polygon([(x - 3, y + 1), (x + 3, y + 1), (x, y - 2)], fill=PAL["red"])
    if lit:  # beams
        d.polygon([(x + 2, y + 2), (AW, y - 6), (AW, y + 8)], fill=PAL["gold"])
        d.polygon([(x - 2, y + 2), (0, y - 4), (0, y + 6)], fill=PAL["gold"])


def art_shore(s):
    im, d = canvas()
    sky(d, 28)
    sea(d, 28, 37)
    d.polygon([(46, 38), (58, 24), (70, 20), (79, 21), (79, 38)], fill=PAL["rock2"])
    d.polygon([(52, 38), (60, 28), (70, 25), (79, 26), (79, 38)], fill=PAL["green"])
    lighthouse(d, 68, 8, 17, s["lit"])
    d.rectangle([0, 38, AW - 1, AH - 1], fill=PAL["sand"])
    r = random.Random(3)
    for _ in range(40):
        d.point((r.randrange(AW), r.randrange(39, AH)), fill=PAL["sand2"])
    d.polygon([(4, 40), (32, 40), (28, 47), (8, 47)], fill=PAL["wood"])  # rowboat
    d.line([4, 40, 32, 40], fill=PAL["wood2"])
    d.line([12, 41, 12, 46], fill=PAL["wood2"])
    if not s["searched"]:
        d.ellipse([14, 37, 20, 41], outline=PAL["sand2"])            # rope coil
        d.rectangle([23, 37, 26, 41], fill=PAL["red"])               # oil can
        d.point((26, 36), fill=PAL["red"])
    if s["lit"]:  # the Wren, coming home
        d.polygon([(30, 33), (38, 33), (37, 35), (31, 35)], fill=PAL["wood2"])
        d.line([34, 27, 34, 33], fill=PAL["wood2"])
        d.point((34, 26), fill=PAL["gold"])
    return im


def art_cottage(s):
    im, d = canvas()
    d.rectangle([0, 0, AW - 1, 37], fill=PAL["wood"])
    for x in range(0, AW, 8):
        d.line([x, 0, x, 37], fill=PAL["wood2"])
    d.rectangle([0, 38, AW - 1, AH - 1], fill=PAL["wood2"])
    d.rectangle([48, 6, 70, 22], fill=PAL["night"])                  # window
    d.ellipse([60, 9, 65, 14], fill=PAL["white"])
    d.rectangle([48, 6, 70, 22], outline=PAL["wood2"])
    d.line([59, 6, 59, 22], fill=PAL["wood2"]); d.line([48, 14, 70, 14], fill=PAL["wood2"])
    d.rectangle([24, 31, 56, 33], fill=PAL["sand2"])                 # table
    d.line([27, 34, 27, 44], fill=PAL["sand2"]); d.line([53, 34, 53, 44], fill=PAL["sand2"])
    d.rectangle([36, 29, 42, 30], fill=PAL["white"])                 # note
    d.rectangle([4, 26, 18, 40], fill=PAL["sand2"])                  # dresser
    d.rectangle([6, 29, 16, 33], fill=PAL["wood2"] if s["drawer"] else PAL["wood"])
    d.point((11, 31), fill=PAL["gold"])
    if s["drawer"] and "matches" not in s["stash"] and not s["matches_taken"]:
        d.rectangle([8, 30, 11, 32], fill=PAL["red"])
    d.line([10, 6, 10, 10], fill=PAL["rock"])                        # lantern hook
    if not s["lantern_taken"]:
        d.rectangle([8, 11, 12, 17], fill=PAL["rock2"])
        d.rectangle([9, 12, 11, 16], fill=PAL["rock"])
    return im


def art_cave(s):
    im, d = canvas()
    r = random.Random(5)
    if not s["lantern_lit"]:
        # looking back at the cave mouth: a dusk arch, everything else black
        d.pieslice([22, 6, 58, 50], 180, 360, fill=PAL["dusk"])
        d.rectangle([22, 28, 58, 34], fill=PAL["dusk"])
        d.rectangle([22, 32, 58, 34], fill=PAL["pink"])
        d.polygon([(14, 49), (24, 34), (34, 36), (46, 33), (56, 34), (66, 49)], fill=PAL["black"])
        d.line([24, 34, 34, 36], fill=PAL["rock2"]); d.line([46, 33, 56, 34], fill=PAL["rock2"])
        for x, y in [(10, 42), (64, 45), (38, 46)]:
            d.point((x, y), fill=PAL["foam"])   # drips catching the last light
        return im
    d.rectangle([0, 0, AW - 1, AH - 1], fill=PAL["rock2"])
    d.ellipse([4, -4, 76, 54], fill=PAL["rock"])          # lantern glow on the walls
    for _ in range(60):                                    # moss and wet rock
        x, y = r.randrange(AW), r.randrange(AH)
        if (x - 40) ** 2 / 36 ** 2 + (y - 25) ** 2 / 29 ** 2 < 1:
            d.point((x, y), fill=PAL["green"] if r.random() < 0.6 else PAL["rock2"])
    for x, y in [(10, 7), (22, 4), (33, 9), (52, 5), (66, 8)]:   # stalactites
        d.polygon([(x - 3, 0), (x + 3, 0), (x, y + 4)], fill=PAL["rock2"])
    d.polygon([(0, 49), (0, 34), (14, 36), (22, 44), (58, 44), (68, 35), (79, 33), (79, 49)],
              fill=PAL["rock2"])
    d.ellipse([20, 36, 60, 47], fill=PAL["sea"])          # rock pool
    d.line([27, 39, 33, 39], fill=PAL["foam"]); d.line([46, 44, 50, 44], fill=PAL["foam"])
    if not s["key_taken"]:
        d.rectangle([38, 41, 42, 42], fill=PAL["gold"])
        d.point((43, 41), fill=PAL["gold"]); d.point((43, 43), fill=PAL["gold"])
    d.polygon([(50, 40), (54, 38), (58, 40), (54, 42)], fill=PAL["red"])  # crab
    d.point((50, 38), fill=PAL["red"]); d.point((58, 38), fill=PAL["red"])
    d.point((53, 37), fill=PAL["black"]); d.point((55, 37), fill=PAL["black"])
    return im


def art_base(s):
    im, d = canvas()
    sky(d, 40, seed=4)
    d.polygon([(26, 49), (30, 0), (50, 0), (54, 49)], fill=PAL["white"])
    for y in range(4, 40, 12):
        d.polygon([(30 - y // 12, y), (50 + y // 12, y), (50 + y // 12, y + 4),
                   (30 - y // 12, y + 4)], fill=PAL["red"])
    d.rectangle([35, 30, 45, 49], fill=PAL["black"] if s["door_open"] else PAL["rock2"])
    if not s["door_open"]:
        d.line([35, 36, 45, 36], fill=PAL["rock"]); d.line([35, 43, 45, 43], fill=PAL["rock"])
        d.point((43, 40), fill=PAL["gold"])
    d.polygon([(0, 49), (0, 40), (12, 38), (22, 44), (26, 49)], fill=PAL["rock2"])
    d.polygon([(54, 49), (60, 42), (72, 40), (79, 43), (79, 49)], fill=PAL["rock2"])
    return im


def art_stairs(s):
    im, d = canvas()
    d.rectangle([0, 0, AW - 1, AH - 1], fill=PAL["rock2"])
    d.ellipse([8, -20, 72, 70], fill=PAL["rock"])
    for i in range(7):                                               # spiral steps
        y = 46 - i * 5
        x0 = 14 + (i % 2) * 22
        d.rectangle([x0, y, x0 + 28, y + 2], fill=PAL["black"])
        d.line([x0, y, x0 + 28, y], fill=PAL["white"])
    d.line([36, 2, 36, 12], fill=PAL["wood"]); d.line([44, 2, 44, 12], fill=PAL["wood"])
    for y in (10, 12):
        d.line([36, y, 44, y], fill=PAL["wood"])
    d.line([36, 6, 38, 8], fill=PAL["wood2"])                       # broken rungs
    d.rectangle([34, 0, 46, 1], fill=PAL["wood2"])                   # hatch
    d.point((48, 2), fill=PAL["white"])                              # hook
    if s["rope_tied"]:
        d.line([48, 2, 48, 16], fill=PAL["sand"])
        d.line([48, 16, 47, 17], fill=PAL["sand"])
    return im


def art_lamp(s):
    im, d = canvas()
    sky(d, 34, seed=6)
    sea(d, 34, 49, seed=7)
    for x in range(0, AW, 20):                                       # window frames
        d.line([x, 0, x, AH - 1], fill=PAL["black"])
    d.line([0, 30, AW - 1, 30], fill=PAL["black"])
    d.point((70, 37), fill=PAL["gold"])                              # the Wren far out
    if s["lit"]:
        d.polygon([(40, 26), (79, 12), (79, 40)], fill=PAL["gold"])
        d.polygon([(40, 26), (0, 14), (0, 38)], fill=PAL["gold"])
    d.rectangle([33, 30, 47, 49], fill=PAL["rock2"])                 # pedestal
    d.ellipse([32, 18, 48, 34], fill=PAL["white"] if s["lit"] else PAL["rock"])
    d.ellipse([36, 22, 44, 30], fill=PAL["gold"] if s["lit"] else PAL["rock2"])
    if s["filled"] and not s["lit"]:
        d.point((40, 26), fill=PAL["sand2"])
    return im


def art_win(s):
    im, d = canvas()
    sky(d, 30, seed=8)
    sea(d, 30, 49, seed=9)
    d.polygon([(0, 49), (0, 26), (14, 22), (24, 30), (30, 49)], fill=PAL["rock2"])
    lighthouse(d, 10, 6, 18, True)
    d.polygon([(46, 38), (62, 38), (60, 41), (48, 41)], fill=PAL["wood2"])  # the Wren
    d.line([54, 28, 54, 38], fill=PAL["wood2"])
    d.polygon([(55, 29), (61, 36), (55, 36)], fill=PAL["white"])
    d.point((54, 27), fill=PAL["gold"])
    return im


# ---------------------------------------------------------------- items
ITEM_W, ITEM_H = 12, 10


def icon(name, s):
    im = Image.new("RGB", (ITEM_W, ITEM_H), PAL["night"])
    d = ImageDraw.Draw(im)
    if name == "rope":
        d.ellipse([1, 1, 10, 8], outline=PAL["sand"]); d.ellipse([3, 3, 8, 6], outline=PAL["sand2"])
    elif name == "oil":
        d.rectangle([2, 3, 8, 9], fill=PAL["red"]); d.line([8, 3, 11, 0], fill=PAL["red"])
        d.rectangle([3, 5, 7, 6], fill=PAL["white"])
    elif name == "lantern":
        d.line([6, 0, 6, 1], fill=PAL["rock"])
        d.rectangle([3, 2, 9, 9], fill=PAL["rock2"])
        d.rectangle([4, 3, 8, 8], fill=PAL["gold"] if s["lantern_lit"] else PAL["rock"])
    elif name == "matches":
        d.rectangle([1, 4, 10, 8], fill=PAL["red"]); d.line([3, 1, 6, 4], fill=PAL["white"])
        d.point((3, 1), fill=PAL["red"])
    elif name == "key":
        d.ellipse([0, 2, 5, 7], outline=PAL["gold"]); d.line([5, 4, 11, 4], fill=PAL["gold"])
        d.line([9, 5, 9, 7], fill=PAL["gold"]); d.line([11, 5, 11, 6], fill=PAL["gold"])
    return im


ITEM_TEXT = {
    "rope": "A long coil of rope. A bit salty.",
    "oil": "A can of lamp oil. It sloshes nicely.",
    "matches": "A box of matches. Mostly dry.",
    "key": "A heavy iron key, crusted with salt.",
}


# ---------------------------------------------------------------- story
ROOMS = {
    "shore": ("Gull Point", art_shore),
    "cottage": ("Keeper's Cottage", art_cottage),
    "cave": ("Sea Cave", art_cave),
    "base": ("The Lighthouse", art_base),
    "stairs": ("Tower Stairs", art_stairs),
    "lamp": ("Lamp Room", art_lamp),
    "win": ("Home Safe", art_win),
}


def new_state():
    return {"room": "shore", "stash": [], "searched": False, "lantern_taken": False,
            "drawer": False, "matches_taken": False, "lantern_lit": False,
            "key_taken": False, "door_open": False, "rope_tied": False,
            "filled": False, "lit": False}


def describe(s):
    r = s["room"]
    if r == "shore":
        if s["lit"]:
            return "The lighthouse beam sweeps the bay. Out on the water, a small boat turns towards it."
        return ("Dusk. Somewhere out there the Wren is rowing home in the dark, and the "
                "lighthouse on the hill is unlit. A rowboat lies on the sand.")
    if r == "cottage":
        t = "The old keeper's cottage smells of salt and pipe smoke."
        bits = []
        if not s["lantern_taken"]:
            bits.append("a lantern hangs on a hook")
        bits.append("a note lies on the table")
        if not s["drawer"]:
            bits.append("the dresser has a drawer")
        return t + " " + ", ".join(bits).capitalize() + "."
    if r == "cave":
        if not s["lantern_lit"]:
            return "Pitch black. Water drips, and waves suck at the rocks. You'd need a light in here."
        t = "Your lantern lights up wet green walls and a still rock pool."
        return t + (" Something glints at the bottom." if not s["key_taken"] else "")
    if r == "base":
        return ("The white tower rises above you. Its iron door is "
                + ("open. Steps lead up into the dark." if s["door_open"] else "shut tight."))
    if r == "stairs":
        if s["rope_tied"]:
            return "Your rope hangs from the hook beside the hatch. Up there is the lamp."
        return ("Iron steps spiral up to a wooden ladder. Its top rungs have rotted away, "
                "but there's a hook beside the hatch.")
    if r == "lamp":
        t = "The great lamp sits behind thick glass. Far out on the black sea, a tiny light bobs: the Wren."
        return t + (" The wick is soaked in oil." if s["filled"] else " The lamp is dry.")
    return ("The beam sweeps across the bay. Minutes later the Wren rounds the point and "
            "scrapes onto the sand. Someone down there is cheering.")


def go(room):
    def act(s):
        s["room"] = room
        return None
    return act


def actions(s):
    """Buttons for the current room: (label, function returning a message or None)."""
    r, a = s["room"], []
    if r == "shore":
        if not s["searched"]:
            a.append(("Search boat", search_boat))
        a += [("Cottage", go("cottage")), ("Sea cave", go("cave")), ("Lighthouse", go("base"))]
    elif r == "cottage":
        if not s["lantern_taken"]:
            a.append(("Take lantern", take_lantern))
        if not s["drawer"]:
            a.append(("Open drawer", open_drawer))
        a += [("Read note", lambda s: NOTE), ("Back to shore", go("shore"))]
    elif r == "cave":
        if not s["lantern_lit"]:
            a.append(("Feel around", lambda s: "Cold, slimy rock. Something nips your finger. "
                                               "Better come back with a light."))
        elif not s["key_taken"]:
            a.append(("Reach into pool", take_key))
        a.append(("Back to shore", go("shore")))
    elif r == "base":
        if s["door_open"]:
            a.append(("Go inside", go("stairs")))
        elif "key" in s["stash"]:
            a.append(("Unlock door", unlock))
        else:
            a.append(("Try door", lambda s: "Locked. A big old keyhole, rusty around the edges."))
        a.append(("Back to shore", go("shore")))
    elif r == "stairs":
        if s["rope_tied"]:
            a.append(("Climb up", go("lamp")))
        else:
            a.append(("Climb ladder", lambda s: "Three rungs up, one snaps under your boot. "
                                                "You need something to hold on to."))
            if "rope" in s["stash"]:
                a.append(("Tie rope to hook", tie_rope))
        a.append(("Go outside", go("base")))
    elif r == "lamp":
        if "oil" in s["stash"] and not s["filled"]:
            a.append(("Pour in oil", fill_lamp))
        a.append(("Light lamp", light_lamp))
        a.append(("Climb down", go("stairs")))
    elif r == "win":
        a.append(("Play again", restart))
    return a


NOTE = ("The note reads: \"Lamp oil's in the boat. Key's where the crabs live. "
        "Mind that ladder. - Old Ned\"")


def search_boat(s):
    s["searched"] = True
    s["stash"] += ["rope", "oil"]
    return "Under the seat: a coil of rope and a can of lamp oil. You take both."


def take_lantern(s):
    s["lantern_taken"] = True
    s["stash"].append("lantern")
    return "You lift the lantern off its hook. It's cold and unlit."


def open_drawer(s):
    s["drawer"] = True
    s["matches_taken"] = True
    s["stash"].append("matches")
    return "Inside the drawer: a box of matches. You pocket them."


def take_key(s):
    s["key_taken"] = True
    s["stash"].append("key")
    return "You reach past an indignant crab and pull out a heavy iron key."


def unlock(s):
    s["door_open"] = True
    s["stash"].remove("key")
    return "The key turns with a groan, and the door swings open."


def tie_rope(s):
    s["rope_tied"] = True
    s["stash"].remove("rope")
    return "You loop the rope over the hook and knot it. It should hold you."


def fill_lamp(s):
    s["filled"] = True
    s["stash"].remove("oil")
    return "You pour the oil into the lamp. The wick drinks it up."


def light_lamp(s):
    if not s["filled"]:
        return "The wick is bone dry. It needs oil first."
    if "matches" not in s["stash"]:
        return "You have nothing to light it with."
    s["lit"] = True
    s["room"] = "win"
    return None


def restart(s):
    s.clear()
    s.update(new_state())
    return None


def use_item(s, name):
    """Tapping an item in the stash."""
    if name == "lantern":
        if s["lantern_lit"]:
            return "Your lantern, burning steadily."
        if "matches" in s["stash"]:
            s["lantern_lit"] = True
            return "You strike a match. The lantern glows warm and yellow."
        return "An unlit lantern. You'd need something to light it with."
    if name == "matches" and "lantern" in s["stash"] and not s["lantern_lit"]:
        return use_item(s, "lantern")
    return ITEM_TEXT[name]


# ---------------------------------------------------------------- screen
def btn_rect(i):
    return BTN_X[i % 2], BTN_Y[i // 2], BTN_W, BTN_H


def slot_rect(i):
    return 3 + i * (SLOT_W + 1), STASH_Y, SLOT_W, SLOT_H


def inside(x, y, r):
    rx, ry, rw, rh = r
    return rx <= x < rx + rw and ry <= y < ry + rh


class Screen:
    """Draws the game state, and only what changed since last time."""

    def __init__(self, board):
        self.b = board
        self.last_art = self.last_title = self.last_text = None
        self.last_buttons = self.last_stash = None

    def draw(self, s, text):
        b = self.b
        if self.last_art is None:
            b.clear(UI_BG)
            b.fill_rect(0, STASH_Y - 4, 240, 1, UI_DIM)
        title, art_fn = ROOMS[s["room"]]
        art = art_fn(s)
        if art.tobytes() != self.last_art:
            b.image(0, 0, art, scale=SCALE)
            self.last_art = art.tobytes()
        if title != self.last_title:
            b.fill_rect(0, 150, 240, 22, UI_BG)
            b.text(6, TITLE_Y, title, size=2, fg=TITLE)
            self.last_title = title
        if text != self.last_text:
            b.fill_rect(0, DESC_Y - 2, 240, DESC_LINES * LINE_H + 2, UI_BG)
            for i, line in enumerate(wrap(text, TEXT_W)[:DESC_LINES]):
                b.text(6, DESC_Y + i * LINE_H, line, fg=UI_FG)
            self.last_text = text
        labels = [label for label, _ in actions(s)]
        if labels != self.last_buttons:
            for i in range(4):
                x, y, w, h = btn_rect(i)
                b.fill_rect(x, y, w, h, UI_BG)
                if i < len(labels):
                    self.button(i, labels[i], BTN, BTN_TXT)
            self.last_buttons = labels
        stash = [(n, icon(n, s).tobytes()) for n in s["stash"]]
        if stash != self.last_stash:
            for i in range(SLOTS):
                x, y, w, h = slot_rect(i)
                b.fill_rect(x, y, w, h, PAL_UI_SLOT)
                if i < len(s["stash"]):
                    b.image(x + (w - ITEM_W * 2) // 2, y + (h - ITEM_H * 2) // 2,
                            icon(s["stash"][i], s), scale=2)
            self.last_stash = stash

    def button(self, i, label, bg, fg):
        x, y, w, h = btn_rect(i)
        self.b.fill_round_rect(x, y, w, h, 5, bg)
        self.b.text(x + (w - len(label) * 6) // 2, y + 9, label, fg=fg, bg=bg)

    def flash_button(self, i, label):
        self.button(i, label, BTN_HI, rgb(30, 30, 40))
        self.last_buttons = None   # redraw normally afterwards


PAL_UI_SLOT = rgb(*PAL["night"])


# ---------------------------------------------------------------- main
def play():
    s = new_state()
    with Board() as board:
        screen = Screen(board)
        text = describe(s)
        screen.draw(s, text)
        while True:
            tap = board.wait_tap()
            if board.was_reset():    # the board rebooted: redraw everything
                screen = Screen(board)
                screen.draw(s, text)
                board.flush_taps()
                continue
            if tap is None:
                continue
            x, y = tap
            text = None
            acts = actions(s)
            for i, (label, fn) in enumerate(acts):
                if inside(x, y, btn_rect(i)):
                    screen.flash_button(i, label)
                    time.sleep(0.08)
                    text = fn(s)
                    break
            else:
                for i, name in enumerate(list(s["stash"])):
                    if inside(x, y, slot_rect(i)):
                        text = use_item(s, name)
                        break
                else:
                    if y < 150:
                        text = describe(s)
                    else:
                        continue
            text = text or describe(s)
            screen.draw(s, text)
            board.flush_taps()   # ignore taps made while drawing


def preview(outdir):
    """Save every scene (in several states) as enlarged PNGs, and check texts fit."""
    import pathlib
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    s = new_state()
    shots = [("shore", {}), ("shore", {"searched": True, "lit": True}), ("cottage", {}),
             ("cottage", {"lantern_taken": True, "drawer": True, "matches_taken": True}),
             ("cave", {}), ("cave", {"lantern_lit": True}), ("base", {}),
             ("base", {"door_open": True}), ("stairs", {}), ("stairs", {"rope_tied": True}),
             ("lamp", {}), ("lamp", {"lit": True}), ("win", {})]
    for room, extra in shots:
        st = dict(s, room=room, **extra)
        img = ROOMS[room][1](st).resize((AW * 4, AH * 4), Image.NEAREST)
        name = room + ("_" + "_".join(extra) if extra else "")
        img.save(out / f"{name}.png")
        colours = len(set(ROOMS[room][1](st).getdata()))
        assert colours <= 16, (room, colours)
    st = dict(s, lantern_lit=True)
    strip = Image.new("RGB", (5 * 14, 12), PAL["black"])
    for i, n in enumerate(["rope", "oil", "lantern", "matches", "key"]):
        strip.paste(icon(n, st), (i * 14 + 1, 1))
    strip.resize((strip.width * 6, strip.height * 6), Image.NEAREST).save(out / "items.png")
    # every text must fit the description box
    texts = [NOTE, *ITEM_TEXT.values()]
    for room in ROOMS:
        for extra in [{}, {"lantern_lit": True, "filled": True, "rope_tied": True,
                           "door_open": True, "key_taken": True, "lit": True}]:
            texts.append(describe(dict(s, room=room, **extra)))
    import inspect
    src = inspect.getsource(sys.modules[__name__])
    for t in texts:
        n = len(wrap(t, TEXT_W))
        assert n <= DESC_LINES, (n, t)
    for label in ["Search boat", "Take lantern", "Open drawer", "Read note", "Back to shore",
                  "Feel around", "Reach into pool", "Unlock door", "Try door", "Go inside",
                  "Climb up", "Climb ladder", "Tie rope to hook", "Go outside", "Pour in oil",
                  "Light lamp", "Climb down", "Play again"]:
        assert len(label) * 6 <= BTN_W - 8, label
    print(f"wrote {len(shots)} scenes and items.png to {out}; all texts fit")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    else:
        play()
