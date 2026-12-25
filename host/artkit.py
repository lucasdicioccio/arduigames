"""Art kit for story adventures: 80x50 scenes from layers, a sprite library
and 12x10 item icons, all in one 16-colour palette (one letter per colour).

A scene is a list of layers, each a list: the op name, its arguments, and
optionally a last element {when = "..."} (see storyfile.py for conditions):

    ["sky", "dusk", 30]                  night | dusk | day | space | dawn, horizon y
    ["stars", seed], ["moon", x, y], ["aurora"], ["sun", x, y], ["clouds", seed]
    ["ground", kind, y]                  snow | sand | grass | rock | dirt | lava | ice
    ["sea", y]                           water from y down, with foam
    ["room", wall, floor, floor_y]       interior: wall wood | stone | metal | plaster
    ["window", x, y, w, h], ["door", x, y, w, h, colour]
    ["tree", kind, x, base, h]           pine | palm | round | dead | fern
    ["house", x, y, w, h, wall, roof], ["mountains", base], ["volcano", x, base, h]
    ["hill", colour, x0, x1, top_y], ["cave", x, y, w, h]
    ["planet", x, y, r, colour, ring?], ["torch", x, y], ["web", x, y]
    ["rect", c, x0, y0, x1, y1], ["box", c, x0, y0, x1, y1] (outline)
    ["ellipse", c, x0, y0, x1, y1], ["line", c, x0, y0, x1, y1], ["dot", c, x, y]
    ["poly", c, [x0, y0, x1, y1, ...]]
    ["sprite", name, x, y], ["sprite", name, x, y, "flip"]

Colours are palette letters (see PALETTE). A sprite is a list of strings
of palette letters, '.' being see-through; adventures can add their own.
"""
import math
import random

from PIL import Image, ImageDraw

W, H = 80, 50
ICON_W, ICON_H = 12, 10

PALETTE = {
    "K": (12, 12, 22),    # black
    "N": (18, 26, 70),    # night blue
    "B": (44, 78, 150),   # blue
    "S": (120, 170, 225), # sky
    "W": (244, 246, 252), # white
    "I": (176, 204, 232), # ice / pale blue
    "R": (214, 44, 54),   # red
    "r": (124, 22, 34),   # dark red
    "G": (46, 150, 80),   # green
    "g": (22, 84, 54),    # dark green
    "O": (140, 88, 44),   # brown
    "o": (84, 52, 28),    # dark brown
    "Y": (255, 212, 72),  # gold / yellow
    "P": (250, 200, 160), # skin / peach
    "A": (124, 124, 140), # grey
    "F": (242, 132, 40),  # orange
}
EXTRA_COLOURS = {          # usable in a palette override (see storyfile: palette)
    "purple": (130, 70, 170), "violet": (190, 120, 220), "pink": (240, 140, 180),
    "teal": (40, 150, 150), "lime": (150, 210, 70), "sand": (220, 190, 130),
    "darkgrey": (64, 64, 78), "cream": (250, 236, 200),
}

# ---------------------------------------------------------------- sprites
SPRITES = {
    # --- people
    "santa": [
        "....RRRR....", "...RRRRRW...", "..RRRRRRRW..", "..WWWWWWWW..", "...PPPPPP...",
        "...PKPPKP...", "..WWPPPPWW..", ".WWWWWWWWWW.", ".RWWWWWWWWR.", "RRRWWWWWWRRR",
        "RRRRWWWWRRRR", "PRRRRRRRRRRP", ".KKKKYYKKKK.", ".RRRRRRRRRR.", ".RRRR..RRRR.",
        ".KKK....KKK.",
    ],
    "elf": [
        "...GG...", "..GGGG..", ".GGGGGGY", ".PPPPPP.", ".PKPPKP.", "..PPPP..",
        ".RGGGGR.", "PGGYYGGP", ".GGGGGG.", ".gg..gg.", ".RR..RR.",
    ],
    "pirate": [
        "..RRRRRR..", ".RRWRRRRR.", "RRRRRRRRRR", "..PPPPPP..", "..PKPPKK..",
        "..PPPPPP..", "...oooo...", "..WRWRWR..", ".PWRWRWRP.", ".PWRWRWRP.",
        "..oooooo..", "..BB..BB..", "..BB..O...", "..KK..O...",
    ],
    "kid": [
        "...oooo...", "..oooooo..", "..PPPPPP..", "..PKPPKP..", "...PPPP...",
        "..FFFFFF..", ".PFFFFFFP.", ".PFFFFFFP.", "..BBBBBB..", "..BB..BB..",
        "..KK..KK..",
    ],
    "astronaut": [
        "...WWWW...", "..WWWWWW..", ".WWSSSSWW.", ".WSSKSSSW.", ".WWSSSSWW.",
        "..WWWWWW..", ".WWWRRWWW.", "WWWWWWWWWW", "W.WWWWWW.W", "..WWWWWW..",
        "..WW..WW..", "..AA..AA..",
    ],
    "knight": [
        "...AAAA...", "..AAAAAA..", "..AKKKKA..", "..AAAAAA..", "...AAAA...",
        ".AARRRRAA.", "AAARRRRAAA", "A.ARRRRA.A", "..AAAAAA..", "..AA..AA..",
        "..AA..AA..", ".KKK..KKK.",
    ],
    "witch": [
        "....KK....", "...KKK....", "..KKKKK...", "KKKKKKKKKK", "..PPPPPP..",
        "..PGPPGP..", "...PPPP...", "..KKKKKK..", ".KKKKKKKK.", ".KKKKKKKK.",
        "KKKKKKKKKK", "..KK..KK..",
    ],
    # --- animals and creatures
    "owl": [
        ".O.....O.", ".OOOOOOO.", "OWWOOOWWO", "OWKOOOKWO", "OOOOYOOOO",
        ".OIIIIIO.", ".OIIIIIO.", ".OOIIIOO.", "..OOOOO..", "..Y...Y..",
    ],
    "fox": [
        "F...F.......", "FF.FF.......", "FFFFF.......", "FKFKF.......", "WFFFW..FFFF.",
        ".WKW.FFFFFFW", "..FFFFFFFFWW", "..FFFFFFF...", "..K.K..K.K..",
    ],
    "cat": [
        "K...K.......", "KK.KK.......", "KKKKK.......", "KYKYK.......", "KKKKK..K....",
        ".KKK..K.....", ".KKKKKK.....", ".KKKKKK.....", ".K.K.K.K....",
    ],
    "seal": [
        ".AAA........", "AKAAA.......", "AAAAAAAAA...", ".AAAAAAAAAA.", "..AAAAAAAAAA",
        ".......A..AA",
    ],
    "parrot": [
        "..RRR...", ".RRKRY..", ".RRRRYY.", "..RRR...", ".GRRRG..", "GGRRRGG.",
        "..BBB...", "..BBB...", "...BB...", "...YY...",
    ],
    "crab": [
        "R........R", "RR......RR", ".R.K..K.R.", "..RRRRRR..", ".RRRRRRRR.",
        "R.R.RR.R.R",
    ],
    "monkey": [
        "..oooo..", ".oPPPPo.", "ooPKPKoo", ".oPPPPo.", "..oPPo..", ".oooooo.",
        "oooPPooo", ".oooooo.", ".oo..oo.", "o......o",
    ],
    "dino": [
        "......GGGGG.", ".....GGKGGGG", ".....GGGGGGG", ".....GGGWWW.", "G...GGGG....",
        "GG.GGGGGG...", ".GGGGGGGGGG.", "..GGGGGGG...", "..GG...GG...", "..gg...gg...",
    ],
    "bigdino": [
        "..........GGGG....", ".........GGGGGG...", "........GGKGGGGG..", "........GGGGGGGG..",
        "........GGGGWWW...", "...GGGGGGGGG......", "..GGGGGGGGGGG.....", ".GGGgGGgGGGGGG....",
        "GG..GGGGGGGGGGG...", "G....GGGGGGG.GG...", ".....GG...GG......", ".....gg...gg......",
    ],
    "egg": [
        "..WWW..", ".WWGWW.", "WWWWWWW", "WGWWWGW", "WWWWWWW", ".WWWWW.",
    ],
    "ghost": [
        "..WWWWWW..", ".WWWWWWWW.", "WWKKWWKKWW", "WWKKWWKKWW", "WWWWWWWWWW",
        "WWWWKKWWWW", "WWWWWWWWWW", "WWWWWWWWWW", "WW.WWW.WWW", "W...W...W.",
    ],
    "bat": [
        "K....KK....K", "KK..KKKK..KK", "KKKKKYKYKKKK", ".KKKKKKKKKK.", "..K..KK..K..",
    ],
    "alien": [
        "G......G", ".G....G.", "..GGGG..", ".GKGGKG.", ".GGGGGG.", "..GKKG..",
        "...GG...", ".GGGGGG.", "G.GGGG.G", "..G..G..",
    ],
    "robot": [
        "....Y.....", "....A.....", "..AAAAAA..", "..AYAAYA..", "..AAAAAA..",
        "..AKKKKA..", "AAAAAAAAAA", "A.ABBBBA.A", "..AAAAAA..", "..AA..AA..",
        "..AA..AA..",
    ],
    "bear": [
        ".OO....OO.", ".OOOOOOOO.", "OOKOOOOKOO", "OOOOPPOOOO", ".OOPKKPOO.",
        "..OOOOOO..", ".OOOOOOOO.", "OOOPPPPOOO", "OOPPPPPPOO", "OOPPPPPPOO",
        ".OOOOOOOO.", ".OOO..OOO.",
    ],
    "snowman": [
        "...KKKKK...", "...KKKKK...", "..KKKKKKK..", "...WWWWW...", "..WKWWWKW..",
        "..WWWFFWW..", "...WWWWW...", "...RRRRR...", "..WWWWWWW..", ".WWWWKWWWW.",
        ".WWWWWWWWW.", ".WWWWKWWWW.", ".WWWWWWWWW.", "..WWWWWWW..",
    ],
    "reindeer": [
        "o..o............", ".oo.............", "..OO............", ".OKOO...........",
        "OOOOO...........", "RO.OOOOOOOOOOO..", "...OOOOOOOOOOOOO", "...OOOOOOOOOOOO.",
        "...OIIIIIIIIOOO.", "...OO.OO...OO.OO", "...OO.OO...OO.OO", "...KK.KK...KK.KK",
    ],
    # --- things
    "chest": [
        ".oooooooooo.", "oOOOOOOOOOOo", "oOOOOOOOOOOo", "YYYYYYYYYYYY", "oOOOOYYOOOOo",
        "oOOOOOOOOOOo", "oOOOOOOOOOOo", "oooooooooooo",
    ],
    "chest_open": [
        "oOOOOOOOOOOo", "oooooooooooo", "............", "YYYYYYYYYYYY", "oYYWYYYYWYYo",
        "oOYYYYYYYYOo", "oOOOOOOOOOOo", "oooooooooooo",
    ],
    "ship": [
        ".....W..........", ".....WW.........", ".....WWW........", ".....WWWW.......",
        ".....WWWWW......", ".....K..........", "OOOOOOOOOOOOOOOO", ".OOOOOOOOOOOOOO.",
        "..oooooooooooo..",
    ],
    "boat": [
        "O..........O", "OOOOOOOOOOOO", ".OOOOOOOOOO.", "..oooooooo..",
    ],
    "rocket": [
        "....R....", "...RRR...", "...WWW...", "..WWSWW..", "..WSSSW..", "..WWSWW..",
        "..WWWWW..", "..WWWWW..", ".RWWWWWR.", "RRWWWWWRR", "R.FFYFF.R", "...FYF...",
        "....F....",
    ],
    "ufo": [
        "....SSS.....", "...SSSSS....", ".AAAAAAAAA..", "AAYAAYAAYAA.", ".AAAAAAAAA..",
    ],
    "candle": ["..Y..", ".YFY.", "..F..", ".WWW.", ".WWW.", ".WWW.", ".WWW.", "OOOOO"],
    "skull": [".WWWW.", "WWWWWW", "WKWWKW", "WWWWWW", ".WKKW.", ".W.WW."],
    "bundle": ["WWRWWW", "WIRWIW", "RRRRRR", "WWRWWW", "WIRWIW"],
    "sign": ["OOOOOOOO", "OWWWWWWO", "OOOOOOOO", "...oo...", "...oo...", "...oo..."],
    "flag": ["oRRRRR", "oRRWRR", "oRRRRR", "o.....", "o.....", "o.....", "o....."],
    "barrel": [".oooo.", "oOOOOo", "AAAAAA", "oOOOOo", "AAAAAA", "oOOOOo", ".oooo."],
    "crystal": ["..S..", ".SIS.", "SIWIS", ".SIS.", "..S.."],
    "gem": ["..R..", ".RRR.", "RRWRR", ".RRR.", "..R.."],
    "coins": ["..YY..", ".YYYY.", "YYooYY", ".YYYY.", "YYYYYY", "YooYoY"],
    "bones": ["W.....W", "WWWWWWW", "W.....W"],
    "nest": ["..WWW..", ".WWWWW.", "oOoOoOo", ".oOoOo."],
    "lamp": ["..A..", ".AYA.", "AYYYA", ".AAA.", "..A..", ".AAA."],
}

# 12x10 item icons
ICONS = {
    "key": ["............", "....YYY.....", "...Y...Y....", "...Y...Y....", "....YYY.....",
            ".....Y......", ".....YY.....", ".....Y......", ".....YY.....", "............"],
    "rope": ["............", "...YYYYYY...", "..YOOOOOOY..", ".YO......OY.", ".YO.OOOO.OY.",
             ".YO.O..O.OY.", ".YO.OOOO.OY.", "..YO....OY..", "...YYYYYY...", "............"],
    "lantern": ["....AAAA....", ".....AA.....", "...KKKKKK...", "...KYYYYK...", "...KYWYYK...",
                "...KYYYYK...", "...KYYYYK...", "...KKKKKK...", "....KKKK....", "............"],
    "map": ["............", ".WIWWWWIWW..", ".WWWRWWWWW..", ".WIWWRWWIW..", ".WWWWWRRWW..",
            ".WIWWWWWRW..", ".WWWWWWWXW..", ".WIWWWWWWW..", "............", "............"],
    "coin": ["............", "....YYYY....", "...YYooYY...", "..YYoYYoYY..", "..YYYoYYYY..",
             "..YYYYoYYY..", "..YYoYYoYY..", "...YYooYY...", "....YYYY....", "............"],
    "shovel": ["..........O.", ".........O..", "........O...", ".......O....", "......O.....",
               "..AAAAA.....", "..AAAAA.....", "..AAAA......", "...AA.......", "............"],
    "fish": ["............", "............", "...SSSS.....", "..SSSSSS..S.", ".SKSSSSSSSS.",
             "..SSSSSS..S.", "...SSSS.....", "............", "............", "............"],
    "bottle": [".....AA.....", ".....GG.....", ".....GG.....", "....GGGG....", "...GGWWGG...",
               "...GGWWGG...", "...GGGGGG...", "...GGGGGG...", "....GGGG....", "............"],
    "gem": ["............", "....RRRR....", "...RWRRRR...", "..RRRRRRRR..", "...RRRRRR...",
            "....RRRR....", ".....RR.....", "............", "............", "............"],
    "torch": ["....Y.......", "...YFY......", "...FYF......", "....F.......", "....O.......",
              "....O.......", "....O.......", "....O.......", "....o.......", "............"],
    "battery": ["............", ".....AA.....", "....GGGG....", "....GWWG....", "....GGGG....",
                "....GWWG....", "....GGGG....", "....AAAA....", "............", "............"],
    "bone": ["............", "............", ".WW......WW.", "WWWWWWWWWWWW", ".WW......WW.",
             "............", "............", "............", "............", "............"],
    "egg": ["............", ".....WW.....", "....WWWW....", "...WWGWWW...", "...WWWWWW...",
            "...WGWWGW...", "...WWWWWW...", "....WWWW....", "............", "............"],
    "feather": ["........RR..", ".......RRR..", "......RRRR..", ".....RRRR...", "....RRRR....",
                "...RRRR.....", "..RRR.......", ".O..........", "O...........", "............"],
    "potion": [".....OO.....", ".....AA.....", ".....AA.....", "....AAAA....", "...AGGGGA...",
               "...GGWGGG...", "...GGGGGG...", "....GGGG....", "............", "............"],
    "book": ["............", "..RRRRRRRR..", "..RWWWWWWR..", "..RWWWWWWR..", "..RWYYYYWR..",
             "..RWWWWWWR..", "..RWWWWWWR..", "..RRRRRRRR..", "............", "............"],
    "cookie": ["............", "....OOOO....", "...OOoOOO...", "..OOOOOoOO..", "..OoOOOOOO..",
               "..OOOOoOOO..", "...OOOOOO...", "....OOOO....", "............", "............"],
    "flower": ["............", "....R.R.....", "...RRYRR....", "....RRR.....", ".....G......",
               "....GG......", ".....G......", ".....G......", "............", "............"],
    "apple": [".....o......", "......G.....", "...RRRRR....", "..RRRRWRR...", "..RRRRRRR...",
              "..RRRRRRR...", "...RRRRR....", "....R.R.....", "............", "............"],
    "star": ["............", ".....Y......", ".....Y......", "..YYYYYYY...", "...YYYYY....",
             "....YYY.....", "...YY.YY....", "..Y.....Y...", "............", "............"],
    "card": ["............", "............", "WWWWWWWWWWW.", "WWWWWWWRRRW.", "WWWWWWWRRRW.",
             "WIIIIWWWWWW.", "WIIIWWWWWWW.", "WWWWWWWWWWW.", "............", "............"],
    "carrot": ["............", "........G.G.", ".........G..", ".......FFF..", "......FFF...",
               ".....FFF....", "....FFF.....", "...FF.......", "..F.........", "............"],
    "crystal": ["............", ".....S......", "....SIS.....", "...SIWIS....", "...SIIIS....",
                "...SIIIS....", "....SIS.....", ".....S......", "............", "............"],
    "wrench": ["............", ".AA...AA....", ".AAA.AAA....", "..AAAAA.....", "....A.......",
               ".....A......", "......A.....", ".......AA...", "........AA..", "............"],
    "net": ["....O.......", "...O.O......", "..OWAWO.....", "..WAWAW.....", "...WAW......",
            "....O.......", "....O.......", "....O.......", "....O.......", "............"],
    "candle": ["......Y.....", ".....YFY....", "......F.....", ".....WWW....", ".....WWW....",
               ".....WWW....", ".....WWW....", "....OOOOO...", "............", "............"],
    "ring": ["............", "....RRR.....", "....YYY.....", "...Y...Y....", "..Y.....Y...",
             "..Y.....Y...", "...Y...Y....", "....YYY.....", "............", "............"],
    "leaf": ["............", ".........G..", "......GGGG..", "....GGGgGG..", "...GGGgGGG..",
             "..GGgGGGG...", "..GgGGG.....", ".g..........", "............", "............"],
    "banana": ["............", ".........o..", "........YY..", ".......YYY..", "......YYY...",
               "....YYYY....", "..YYYYY.....", "..YYY.......", "............", "............"],
    "compass": ["............", "....AAAA....", "...AWWWWA...", "..AWWRWWWA..", "..AWWRWWWA..",
                "..AWWBWWWA..", "..AWWBWWWA..", "...AWWWWA...", "....AAAA....", "............"],
}


def palette(overrides=None):
    pal = dict(PALETTE)
    for letter, colour in (overrides or {}).items():
        pal[letter] = tuple(EXTRA_COLOURS.get(colour, colour)) if not isinstance(colour, list) \
            else tuple(colour)
    return pal


def paste(im, pal, rows, x, y, flip=False, scale=1, tint=None):
    """Draw a sprite. scale: 2 or 3 makes it bigger; tint: {"G": "Y"} swaps
    colours (a yellow dino from the green one)."""
    w = len(rows[0])
    assert all(len(r) == w for r in rows), f"ragged sprite rows: {rows}"
    tint = tint or {}
    for j, row in enumerate(rows):
        for i, c in enumerate(row[::-1] if flip else row):
            if c == ".":
                continue
            c = tint.get(c, c)
            if c not in pal:
                raise ValueError(f"unknown colour letter {c!r} in a sprite")
            for dy in range(scale):
                for dx in range(scale):
                    px, py = x + i * scale + dx, y + j * scale + dy
                    if 0 <= px < im.width and 0 <= py < im.height:
                        im.putpixel((px, py), pal[c])


# ---------------------------------------------------------------- layers
def _sky(d, P, kind, h, seed=1):
    bands = {"night": ["N"], "space": ["K"], "day": ["S", "I"], "dusk": ["N", "B", "R"],
             "dawn": ["B", "S", "F"]}[kind]
    n = len(bands)
    for i, c in enumerate(bands):       # the last band runs to the bottom: no gap above the ground
        d.rectangle([0, h * i // n, W - 1, H - 1 if i == n - 1 else h * (i + 1) // n], fill=P[c])
    if kind in ("night", "space", "dusk"):
        r = random.Random(seed)
        for _ in range(20 if kind == "space" else 14):
            d.point((r.randrange(W), r.randrange(max(1, h * 2 // 3))), fill=P["W"])


def _ground(d, P, kind, y, seed=2):
    base, spot = {"snow": ("W", "I"), "sand": ("Y", "O"), "grass": ("G", "g"),
                  "rock": ("A", "K"), "dirt": ("O", "o"), "lava": ("r", "F"),
                  "ice": ("I", "W")}[kind]
    d.rectangle([0, y, W - 1, H - 1], fill=P[base])
    r = random.Random(seed)
    for _ in range(18):
        x, yy = r.randrange(W), r.randrange(y + 1, H)
        d.line([x, yy, x + r.randrange(1, 4), yy], fill=P[spot])


def _tree(d, P, kind, x, base, h):
    if kind == "pine":
        d.rectangle([x - 1, base - 2, x + 1, base], fill=P["o"])
        for k in range(3):
            top = base - h + k * h // 4
            bot = base - 2 - (2 - k) * h // 6
            w = h // 4 + k * h // 7
            d.polygon([(x, top), (x - w, bot), (x + w, bot)], fill=P["g"])
    elif kind == "palm":
        d.line([x, base, x + 2, base - h], fill=P["O"], width=2)
        tx, ty = x + 2, base - h
        for dx, dy in [(-8, 3), (8, 3), (-6, -2), (6, -2), (0, -4)]:
            d.line([tx, ty, tx + dx, ty + dy], fill=P["G"], width=2)
    elif kind == "round":
        d.rectangle([x - 1, base - h // 2, x + 1, base], fill=P["o"])
        d.ellipse([x - h // 3, base - h, x + h // 3, base - h // 3], fill=P["G"])
        d.ellipse([x - h // 5, base - h + 1, x + h // 8, base - h * 2 // 3], fill=P["g"])
    elif kind == "dead":
        d.line([x, base, x, base - h], fill=P["o"], width=2)
        d.line([x, base - h * 2 // 3, x - h // 3, base - h], fill=P["o"])
        d.line([x, base - h // 2, x + h // 3, base - h * 5 // 6], fill=P["o"])
    elif kind == "fern":
        for dx in (-5, -3, 0, 3, 5):
            d.line([x, base, x + dx, base - h + abs(dx)], fill=P["G"])
    else:
        raise ValueError(f"unknown tree kind {kind!r}")


def _room(d, P, wall, floor, floor_y):
    wc, lc = {"wood": ("O", "o"), "stone": ("A", "K"), "metal": ("A", "S"),
              "plaster": ("I", "A")}[wall]
    d.rectangle([0, 0, W - 1, floor_y], fill=P[wc])
    if wall == "wood":
        for x in range(0, W, 9):
            d.line([x, 0, x, floor_y], fill=P[lc])
    elif wall == "stone":
        for y in range(0, floor_y, 6):
            off = 0 if (y // 6) % 2 else 5
            d.line([0, y, W, y], fill=P[lc])
            for x in range(off, W, 10):
                d.line([x, y, x, y + 6], fill=P[lc])
    elif wall == "metal":
        for x in range(0, W, 16):
            d.line([x, 0, x, floor_y], fill=P[lc])
            for y in range(4, floor_y, 10):
                d.point((x + 2, y), fill=P["W"])
    fc = {"wood": "o", "stone": "K", "metal": "A", "carpet": "r", "dirt": "O", "grass": "G"}[floor]
    d.rectangle([0, floor_y + 1, W - 1, H - 1], fill=P[fc])


def render(layers, pal, sprites, when=lambda cond: True, icons=None):
    """Draw a scene. `when` decides layer conditions."""
    im = Image.new("RGB", (W, H), pal["K"])
    d = ImageDraw.Draw(im)
    P = pal
    icons = icons or {}
    for layer in layers:
        layer = list(layer)
        cond = layer.pop() if layer and isinstance(layer[-1], dict) else {}
        bad = set(cond) - {"when", "scale", "tint", "flip"}
        if bad:
            raise ValueError(f"unknown layer option(s) {sorted(bad)}")
        if "when" in cond and not when(cond["when"]):
            continue
        op, a = layer[0], layer[1:]
        if op == "fill":
            d.rectangle([0, 0, W - 1, H - 1], fill=P[a[0]])
        elif op == "sky":
            _sky(d, P, a[0], a[1] if len(a) > 1 else H - 1, *(a[2:3]))
        elif op == "stars":
            r = random.Random(a[0] if a else 3)
            for _ in range(16):
                d.point((r.randrange(W), r.randrange(H * 2 // 3)), fill=P["W"])
        elif op == "moon":
            d.ellipse([a[0], a[1], a[0] + 6, a[1] + 6], fill=P["W"])
        elif op == "sun":
            d.ellipse([a[0], a[1], a[0] + 8, a[1] + 8], fill=P["Y"])
        elif op == "clouds":
            r = random.Random(a[0] if a else 4)
            for _ in range(3):
                x, y = r.randrange(W - 14), r.randrange(2, 14)
                d.ellipse([x, y, x + 14, y + 5], fill=P["W"])
        elif op == "aurora":
            for x in range(W):
                y = int(6 + 3 * math.sin(x / 7))
                d.line([x, y, x, y + 3], fill=P["G"])
                d.point((x, y + 4), fill=P["S"])
        elif op == "ground":
            _ground(d, P, a[0], a[1])
        elif op == "sea":
            d.rectangle([0, a[0], W - 1, H - 1], fill=P["B"])
            r = random.Random(5)
            for _ in range(14):
                x, y = r.randrange(W), r.randrange(a[0] + 1, H)
                d.line([x, y, x + r.randrange(2, 5), y], fill=P["S"])
        elif op == "room":
            _room(d, P, a[0], a[1], a[2] if len(a) > 2 else 36)
        elif op == "window":
            x, y, w, h = a
            d.rectangle([x, y, x + w, y + h], fill=P["N"])
            d.rectangle([x, y, x + w, y + h], outline=P["o"])
            d.line([x + w // 2, y, x + w // 2, y + h], fill=P["o"])
            d.point((x + 3, y + 3), fill=P["W"])
        elif op == "door":
            x, y, w, h = a[:4]
            d.rectangle([x, y, x + w, y + h], fill=P[a[4] if len(a) > 4 else "o"])
            d.point((x + w - 2, y + h // 2), fill=P["Y"])
        elif op == "tree":
            _tree(d, P, *a)
        elif op == "house":
            x, y, w, h = a[:4]
            wall, roof = (a[4] if len(a) > 4 else "R"), (a[5] if len(a) > 5 else "o")
            d.rectangle([x, y, x + w, y + h], fill=P[wall])
            d.polygon([(x - 2, y), (x + w // 2, y - h * 2 // 3), (x + w + 2, y)], fill=P[roof])
            d.rectangle([x + 2, y + 3, x + 5, y + 6], fill=P["Y"])
            d.rectangle([x + w - 5, y + h - 7, x + w - 2, y + h], fill=P["o"])
        elif op == "mountains":
            base = a[0]
            for x0, peak, x1, top in [(0, 14, 28, 26), (18, 40, 62, 36), (50, 68, 86, 24)]:
                d.polygon([(x0, base), (peak, base - top), (x1, base)], fill=P["A"])
                d.polygon([(peak, base - top), (peak - 4, base - top + 6),
                           (peak + 4, base - top + 6)], fill=P["W"])
        elif op == "volcano":
            x, base, h = a
            d.polygon([(x - h, base), (x - 4, base - h), (x + 4, base - h), (x + h, base)],
                      fill=P["o"])
            d.polygon([(x - 4, base - h), (x + 4, base - h), (x + 2, base - h + 5),
                       (x - 2, base - h + 5)], fill=P["F"])
            d.ellipse([x - 6, base - h - 8, x + 6, base - h - 2], fill=P["A"])
        elif op == "hill":
            c, x0, x1, top = a
            d.pieslice([x0, top, x1, top + (x1 - x0)], 180, 360, fill=P[c])
        elif op == "cave":
            x, y, w, h = a
            d.pieslice([x, y, x + w, y + 2 * h], 180, 360, fill=P["K"])
        elif op == "planet":
            x, y, r, c = a[:4]
            d.ellipse([x - r, y - r, x + r, y + r], fill=P[c])
            if len(a) > 4 and a[4]:
                d.ellipse([x - r - 4, y - 2, x + r + 4, y + 2], outline=P["Y"])
        elif op == "torch":
            x, y = a
            d.line([x, y + 2, x, y + 8], fill=P["o"])
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=P["F"])
            d.point((x, y - 1), fill=P["Y"])
        elif op == "web":
            x, y = a
            for k in range(0, 12, 3):
                d.line([x, y, x + 12 - k, y + k], fill=P["W"])
            d.arc([x - 6, y - 6, x + 6, y + 6], 0, 90, fill=P["W"])
        elif op == "rect":
            d.rectangle(a[1:5], fill=P[a[0]])
        elif op == "box":
            d.rectangle(a[1:5], outline=P[a[0]])
        elif op == "ellipse":
            d.ellipse(a[1:5], fill=P[a[0]])
        elif op == "line":
            d.line(a[1:5], fill=P[a[0]])
        elif op == "dot":
            d.point((a[1], a[2]), fill=P[a[0]])
        elif op == "poly":
            pts = a[1]
            d.polygon(list(zip(pts[::2], pts[1::2])), fill=P[a[0]])
        elif op == "sprite":
            name, x, y = a[0], a[1], a[2]
            rows = sprites.get(name) or SPRITES.get(name) or icons.get(name) or ICONS.get(name)
            if rows is None:
                raise ValueError(f"unknown sprite {name!r}")
            paste(im, P, rows, x, y, flip=(len(a) > 3 and a[3] == "flip") or cond.get("flip", False),
                  scale=int(cond.get("scale", 1)), tint=cond.get("tint"))
        else:
            raise ValueError(f"unknown art op {op!r}")
    return im


def icon(rows_or_name, pal, icons):
    rows = rows_or_name if isinstance(rows_or_name, list) else \
        icons.get(rows_or_name) or ICONS.get(rows_or_name)
    if rows is None:
        raise ValueError(f"unknown icon {rows_or_name!r}")
    im = Image.new("RGB", (ICON_W, ICON_H), pal["N"])
    paste(im, pal, [r.replace("X", "R") for r in rows], 0, 0)
    return im
