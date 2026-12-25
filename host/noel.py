#!/usr/bin/env python3
"""Les cartes perdues du Père Noël: a picture adventure for children, in French.

A storm scattered the children's postcards across the North Pole, in six
bundles. Find them all and bring them back to Santa's workshop. Twenty
places in four regions; only the village is open at first.

    python3 host/noel.py             # play on the board (games/hostlink)
    python3 host/noel.py --preview D # save every scene as PNGs in D
    python3 host/noel.py --check     # play thousands of random games: all fits, all winnable

Map and puzzles (spoilers):
    Village: atelier (start) - place - écurie, boulangerie, poste, patinoire
    Forêt (snowdrift on the path: shovel from the stable):
        lisière - clairière - grand sapin; lisière - tanière; lisière - lac
    Mer gelée (walk on from the lake): banquise - rocher des phoques, plage du
        morse; the island needs the seals, who want a fish: île - terrier du renard
    Montagne (fly from the stable once Comète has eaten a carrot):
        pied - grotte de cristal; pied - pont de glace - sommet
    Bundles: 1 ice rink (hot chocolate from the bakery melts the ice);
    2 big fir tree (the owl fetches it after its riddle); 3 bear's den (honey:
    deliver the post office's parcel to the baker); 4 crystal cave (lantern
    from the post office); 5 summit (rope from the stable mends the bridge);
    6 the fox (a blank card from the post office, so he can write to Santa).
    Carrot: swap the snowman's carrot nose for a pine cone from the big tree.
    Fish: the bear lends his fishing rod; fish at the lake.
"""
import random
import sys

from PIL import Image, ImageDraw

import story

# ---------------------------------------------------------------- palette
PAL = {
    "K": (12, 12, 22), "N": (18, 26, 70), "B": (44, 78, 150), "S": (120, 170, 225),
    "W": (244, 246, 252), "I": (176, 204, 232), "R": (214, 44, 54), "r": (124, 22, 34),
    "G": (46, 150, 80), "g": (22, 84, 54), "O": (140, 88, 44), "o": (84, 52, 28),
    "Y": (255, 212, 72), "P": (250, 200, 160), "A": (124, 124, 140), "F": (242, 132, 40),
}
AW, AH = story.AW, story.AH


def canvas(fill="N"):
    im = Image.new("RGB", (AW, AH), PAL[fill])
    return im, ImageDraw.Draw(im)


def sprite(im, x, y, rows, flip=False):
    """Paste a sprite drawn as strings of palette letters ('.' is see-through)."""
    w = len(rows[0])
    assert all(len(r) == w for r in rows), rows
    for j, row in enumerate(rows):
        for i, c in enumerate(row[::-1] if flip else row):
            if c != "." and 0 <= x + i < AW and 0 <= y + j < AH:
                im.putpixel((x + i, y + j), PAL[c])


# ---------------------------------------------------------------- sprites
SANTA = [
    "....RRRR....",
    "...RRRRRW...",
    "..RRRRRRRW..",
    "..WWWWWWWW..",
    "...PPPPPP...",
    "...PKPPKP...",
    "..WWPPPPWW..",
    ".WWWWWWWWWW.",
    ".RWWWWWWWWR.",
    "RRRWWWWWWRRR",
    "RRRRWWWWRRRR",
    "PRRRRRRRRRRP",
    ".KKKKYYKKKK.",
    ".RRRRRRRRRR.",
    ".RRRR..RRRR.",
    ".KKK....KKK.",
]
ELF = [
    "...GG...",
    "..GGGG..",
    ".GGGGGGY",
    ".PPPPPP.",
    ".PKPPKP.",
    "..PPPP..",
    ".RGGGGR.",
    "PGGYYGGP",
    ".GGGGGG.",
    ".gg..gg.",
    ".RR..RR.",
]
BAKER = [  # elf with a white hat and apron
    "..WWWW..",
    ".WWWWWW.",
    "..WWWW..",
    ".PPPPPP.",
    ".PKPPKP.",
    "..PRRP..",
    ".GWWWWG.",
    "PGWWWWGP",
    ".GWWWWG.",
    ".gg..gg.",
    ".RR..RR.",
]
POSTIE = [  # elf with a blue cap and a satchel
    "........",
    "..BBBB..",
    ".BBBBBBB",
    ".PPPPPP.",
    ".PKPPKP.",
    "..PPPP..",
    ".BBBBBO.",
    "PBBBBOOP",
    ".BBBOOO.",
    ".BB..BB.",
    ".KK..KK.",
]
REINDEER = [
    "o..o............",
    ".oo.............",
    "..OO............",
    ".OKOO...........",
    "OOOOO...........",
    "XO.OOOOOOOOOOO..",
    "...OOOOOOOOOOOOO",
    "...OOOOOOOOOOOO.",
    "...OIIIIIIIIOOO.",
    "...OO.OO...OO.OO",
    "...OO.OO...OO.OO",
    "...KK.KK...KK.KK",
]
OWL = [
    ".O.....O.",
    ".OOOOOOO.",
    "OWWOOOWWO",
    "OWKOOOKWO",
    "OOOOYOOOO",
    ".OIIIIIO.",
    ".OIIIIIO.",
    ".OOIIIOO.",
    "..OOOOO..",
    "..Y...Y..",
]
BEAR_SLEEP = [
    "...OO...............",
    "..OOOOO.............",
    ".OOOOOOOOOOOOOOO....",
    "OOOooOOOOOOOOOOOOO..",
    "OKOOOOOOOOOOOOOOOOO.",
    "OOOOOOOOOOOOOOOOOOOO",
    ".OOOOOOOOOOOOOOOOOOO",
    "..OOOO..OOOOO..OOOO.",
]
BEAR_SIT = [
    ".OO....OO.",
    ".OOOOOOOO.",
    "OOKOOOOKOO",
    "OOOOPPOOOO",
    ".OOPKKPOO.",
    "..OOOOOO..",
    ".OOOOOOOO.",
    "OOOPPPPOOO",
    "OOPPPPPPOO",
    "OOPPPPPPOO",
    ".OOOOOOOO.",
    ".OOO..OOO.",
]
FOX = [
    "F...F.......",
    "FF.FF.......",
    "FFFFF.......",
    "FKFKF.......",
    "WFFFW..FFFF.",
    ".WKW.FFFFFFW",
    "..FFFFFFFFWW",
    "..FFFFFFF...",
    "..K.K..K.K..",
]
SEAL = [
    ".AAA........",
    "AKAAA.......",
    "AAAAAAAAA...",
    ".AAAAAAAAAA.",
    "..AAAAAAAAAA",
    ".......A..AA",
]
WALRUS = [
    "....oooooo....",
    "...oooooooo...",
    "..ooKooooKoo..",
    "..oooPPPPooo..",
    "..ooPPPPPPoo..",
    "..ooWoooWooo..",
    ".ooooWoWoooo..",
    "oooooooooooooo",
    "oooooooooooooo",
    ".oo.......oo..",
]
SNOWMAN = [
    "...KKKKK...",
    "...KKKKK...",
    "..KKKKKKK..",
    "...WWWWW...",
    "..WKWWWKW..",
    "..WWWWWWW..",
    "...WWWWW...",
    "...RRRRR...",
    "..WWWWWWW..",
    ".WWWWKWWWW.",
    ".WWWWWWWWW.",
    ".WWWWKWWWW.",
    ".WWWWWWWWW.",
    "..WWWWWWW..",
]
BUNDLE = [
    "WWRWWW",
    "WIRWIW",
    "RRRRRR",
    "WWRWWW",
    "WIRWIW",
]


def reindeer(im, x, y, glowing=False, flip=False):
    rows = [r.replace("X", "R" if glowing else "o") for r in REINDEER]
    sprite(im, x, y, rows, flip)


# ---------------------------------------------------------------- scenery
def sky(d, h, seed=1, aurora=False, moon=None):
    d.rectangle([0, 0, AW - 1, h], fill=PAL["N"])
    r = random.Random(seed)
    for _ in range(16):
        d.point((r.randrange(AW), r.randrange(max(1, h - 4))), fill=PAL["W"])
    if aurora:
        for x in range(AW):
            y = int(6 + 3 * __import__("math").sin(x / 7 + seed))
            d.line([x, y, x, y + 3], fill=PAL["G"])
            d.point((x, y + 4), fill=PAL["S"])
    if moon:
        mx, my = moon
        d.ellipse([mx, my, mx + 6, my + 6], fill=PAL["W"])


def snow(d, y, seed=2):
    d.rectangle([0, y, AW - 1, AH - 1], fill=PAL["W"])
    r = random.Random(seed)
    for _ in range(14):
        x, yy = r.randrange(AW), r.randrange(y + 1, AH)
        d.line([x, yy, x + r.randrange(2, 6), yy], fill=PAL["I"])


def pine(d, x, base, h):
    """Snowy fir tree centred on x, standing on y=base, h tall."""
    d.rectangle([x - 1, base - 2, x + 1, base], fill=PAL["o"])
    for k in range(3):
        top = base - h + k * h // 4
        bot = base - 2 - (2 - k) * h // 6
        w = h // 4 + k * h // 7
        d.polygon([(x, top), (x - w, bot), (x + w, bot)], fill=PAL["g"])
        d.line([x, top, x - w // 2, top + (bot - top) // 2], fill=PAL["W"])


def house(d, x, y, w, h, wall="R", roof="W", lit=True):
    d.rectangle([x, y, x + w, y + h], fill=PAL[wall])
    d.polygon([(x - 2, y), (x + w // 2, y - h * 2 // 3), (x + w + 2, y)], fill=PAL[roof])
    d.rectangle([x + 2, y + 3, x + 5, y + 6], fill=PAL["Y" if lit else "K"])
    d.rectangle([x + w - 5, y + h - 7, x + w - 2, y + h], fill=PAL["o"])


def wood_room(d, wall="O", floor="o", floor_y=36):
    d.rectangle([0, 0, AW - 1, floor_y], fill=PAL[wall])
    for x in range(0, AW, 9):
        d.line([x, 0, x, floor_y], fill=PAL["o" if wall == "O" else "r"])
    d.rectangle([0, floor_y + 1, AW - 1, AH - 1], fill=PAL[floor])


def window(d, x, y, w=14, h=11):
    d.rectangle([x, y, x + w, y + h], fill=PAL["N"])
    d.rectangle([x, y + h - 2, x + w, y + h], fill=PAL["W"])
    d.rectangle([x, y, x + w, y + h], outline=PAL["o"])
    d.line([x + w // 2, y, x + w // 2, y + h], fill=PAL["o"])
    d.point((x + 3, y + 3), fill=PAL["W"]); d.point((x + w - 3, y + 5), fill=PAL["W"])


def bundle(im, x, y):
    sprite(im, x, y, BUNDLE)


def mountains(d, base, seed=3):
    d.polygon([(0, base), (14, base - 26), (28, base)], fill=PAL["A"])
    d.polygon([(18, base), (40, base - 36), (62, base)], fill=PAL["A"])
    d.polygon([(50, base), (68, base - 24), (86, base)], fill=PAL["A"])
    for px, py, w in [(14, base - 26, 4), (40, base - 36, 6), (68, base - 24, 4)]:
        d.polygon([(px, py), (px - w, py + w + 2), (px + w, py + w + 2)], fill=PAL["W"])


def ice_sea(d, y, seed=4):
    d.rectangle([0, y, AW - 1, AH - 1], fill=PAL["B"])
    r = random.Random(seed)
    for _ in range(12):
        x, yy = r.randrange(AW), r.randrange(y + 1, AH)
        d.line([x, yy, x + r.randrange(2, 5), yy], fill=PAL["S"])


# ---------------------------------------------------------------- scenes
def art_atelier(s):
    im, d = canvas()
    wood_room(d)
    window(d, 52, 6)
    d.rectangle([4, 14, 24, 36], fill=PAL["A"])                     # fireplace
    d.rectangle([8, 22, 20, 36], fill=PAL["K"])
    d.polygon([(10, 36), (14, 26), (18, 36)], fill=PAL["F"])
    d.polygon([(12, 36), (14, 30), (16, 36)], fill=PAL["Y"])
    d.rectangle([2, 12, 26, 14], fill=PAL["o"])
    d.rectangle([44, 30, 76, 32], fill=PAL["O"])                    # workbench
    d.line([46, 33, 46, 42], fill=PAL["O"]); d.line([74, 33, 74, 42], fill=PAL["O"])
    d.rectangle([60, 25, 65, 29], fill=PAL["R"]); d.line([62, 25, 62, 29], fill=PAL["Y"])
    d.rectangle([68, 26, 72, 29], fill=PAL["G"])
    sprite(im, 30, 26, SANTA)
    n = len(s["found"])
    for i in range(n):                                              # bundles brought back
        bundle(im, 48 + (i % 3) * 7, 36 + (i // 3) * 6)
    return im


def art_place(s):
    im, d = canvas()
    sky(d, 30, seed=5, moon=(66, 3))
    house(d, 2, 18, 16, 14, wall="R")
    house(d, 58, 20, 18, 12, wall="G")
    snow(d, 32, seed=6)
    pine(d, 38, 38, 30)                                              # village tree
    for x, y, c in [(34, 22, "R"), (42, 26, "Y"), (36, 30, "S"), (40, 18, "R"), (33, 33, "Y")]:
        d.point((x, y), fill=PAL[c])
    d.polygon([(38, 5), (36, 9), (40, 9)], fill=PAL["Y"])
    d.polygon([(30, 49), (34, 38), (42, 38), (46, 49)], fill=PAL["I"])  # path
    if not s["snow_cleared"]:                                       # drift on the forest path
        d.ellipse([60, 30, 84, 46], fill=PAL["W"])
        d.arc([60, 30, 84, 46], 200, 330, fill=PAL["I"])
    else:
        d.polygon([(66, 49), (70, 34), (78, 34), (80, 49)], fill=PAL["I"])
    sprite(im, 18, 37, ELF)
    return im


def art_ecurie(s):
    im, d = canvas()
    wood_room(d, floor="O", floor_y=34)
    for x in range(0, AW, 4):                                       # hay on the floor
        d.line([x, 44, x + 2, 41], fill=PAL["Y"])
    d.rectangle([0, 45, AW - 1, AH - 1], fill=PAL["Y"])
    d.rectangle([4, 4, 76, 6], fill=PAL["o"])                       # beam with hooks
    if not s["pelle_taken"]:
        d.line([10, 7, 10, 24], fill=PAL["o"])
        d.polygon([(7, 24), (13, 24), (12, 30), (8, 30)], fill=PAL["A"])
    if not s["corde_taken"]:
        d.ellipse([18, 8, 26, 16], outline=PAL["Y"]); d.ellipse([19, 9, 25, 15], outline=PAL["O"])
    reindeer(im, 46, 30, glowing=s["comete_fed"])
    if s["comete_fed"]:
        d.point((44, 34), fill=PAL["Y"]); d.point((43, 36), fill=PAL["Y"])
    return im


def art_boulangerie(s):
    im, d = canvas()
    wood_room(d, wall="F", floor="o", floor_y=34)
    d.rectangle([4, 6, 76, 8], fill=PAL["o"])                       # shelf
    for x in range(8, 76, 10):
        d.ellipse([x, 2, x + 7, 6], fill=PAL["O"]); d.line([x + 2, 3, x + 5, 3], fill=PAL["Y"])
    d.rectangle([0, 30, AW - 1, 40], fill=PAL["W"])                 # counter
    d.rectangle([0, 30, AW - 1, 31], fill=PAL["R"])
    sprite(im, 50, 19, BAKER)
    for x in (8, 18, 28):                                            # gingerbread
        d.ellipse([x, 25, x + 6, 29], fill=PAL["O"]); d.point((x + 3, 27), fill=PAL["W"])
    if not s["thermos_given"]:
        d.rectangle([64, 24, 67, 29], fill=PAL["R"]); d.rectangle([64, 23, 67, 23], fill=PAL["A"])
    return im


def art_poste(s):
    im, d = canvas()
    wood_room(d, wall="B", floor="o", floor_y=34)
    for y in (4, 14):                                               # pigeonholes full of letters
        for x in range(4, 44, 8):
            d.rectangle([x, y, x + 6, y + 8], fill=PAL["o"])
            d.rectangle([x + 1, y + 3, x + 5, y + 7], fill=PAL["W"])
    d.rectangle([0, 30, AW - 1, 40], fill=PAL["O"])                 # counter
    sprite(im, 58, 19, POSTIE)
    if not s["colis_taken"]:
        d.rectangle([46, 23, 54, 29], fill=PAL["O"]); d.line([50, 23, 50, 29], fill=PAL["W"])
    if not s["lanterne_taken"]:
        d.rectangle([72, 23, 76, 29], fill=PAL["K"]); d.rectangle([73, 24, 75, 28], fill=PAL["Y"])
    d.rectangle([4, 42, 12, 49], fill=PAL["R"])                     # letter box
    d.rectangle([5, 44, 11, 45], fill=PAL["K"])
    return im


def art_patinoire(s):
    im, d = canvas()
    sky(d, 22, seed=7, aurora=True)
    snow(d, 22, seed=8)
    d.ellipse([6, 26, 74, 48], fill=PAL["S"])
    d.ellipse([10, 28, 70, 46], fill=PAL["I"])
    d.arc([20, 32, 40, 40], 0, 180, fill=PAL["W"]); d.arc([44, 30, 62, 42], 180, 360, fill=PAL["W"])
    pine(d, 4, 28, 14); pine(d, 76, 28, 14)
    sprite(im, 18, 26, ELF); sprite(im, 58, 27, ELF, flip=True)
    if not s["ice_melted"]:
        bundle(im, 38, 36)
        d.rectangle([37, 35, 44, 41], outline=PAL["S"])
    return im


def art_lisiere(s):
    im, d = canvas()
    sky(d, 24, seed=9)
    snow(d, 24, seed=10)
    for x, h in [(4, 22), (14, 28), (66, 26), (76, 20), (56, 18)]:
        pine(d, x, 28, h)
    d.polygon([(30, 49), (36, 28), (44, 28), (52, 49)], fill=PAL["I"])
    d.line([58, 30, 58, 42], fill=PAL["o"])                         # signpost
    d.rectangle([52, 30, 66, 33], fill=PAL["O"])
    sprite(im, 18, 30, SNOWMAN)
    nose = "o" if s["carrot_swapped"] else "F"
    d.line([24, 35, 26, 35], fill=PAL[nose])
    return im


def art_clairiere(s):
    im, d = canvas()
    sky(d, 26, seed=11, moon=(10, 4))
    snow(d, 30, seed=12)
    for x, h in [(4, 30), (70, 34), (78, 26), (60, 22)]:
        pine(d, x, 32, h)
    d.rectangle([34, 22, 46, 24], fill=PAL["o"])                    # branch
    d.line([46, 23, 52, 34], fill=PAL["o"])
    d.rectangle([48, 34, 56, 42], fill=PAL["o"])                    # stump
    d.ellipse([47, 32, 57, 36], fill=PAL["O"])
    sprite(im, 35, 12, OWL)
    if s["riddle_open"]:
        sprite(im, 8, 32, [".YYY.", "Y...Y", "...Y.", "..Y..", ".....", "..Y.."])
    return im


def art_sapin(s):
    im, d = canvas()
    sky(d, 40, seed=13)
    snow(d, 42, seed=14)
    pine(d, 40, 46, 46)
    pine(d, 8, 44, 18); pine(d, 72, 44, 20)
    if not s["b_sapin"]:
        bundle(im, 42, 6)
    if s["owl_friend"]:
        sprite(im, 60, 4, OWL)
    if not s["pomme_taken"]:
        for x in (30, 50):
            d.ellipse([x, 44, x + 3, 48], fill=PAL["O"]); d.point((x + 1, 45), fill=PAL["o"])
    return im


def art_taniere(s):
    im, d = canvas()
    sky(d, 20, seed=15)
    snow(d, 20, seed=16)
    d.pieslice([4, 6, 76, 70], 180, 360, fill=PAL["A"])            # rocky hill
    d.ellipse([16, 18, 64, 62], fill=PAL["K"])                      # den
    d.rectangle([0, 44, AW - 1, AH - 1], fill=PAL["W"])
    if not s["bear_awake"]:
        bundle(im, 44, 37)
        sprite(im, 26, 34, BEAR_SLEEP)
        sprite(im, 58, 24, ["WWW", ".W.", "WWW"])
        sprite(im, 64, 16, ["WWWW", "..W.", ".W..", "WWWW"])
    else:
        sprite(im, 34, 29, BEAR_SIT)
        if not s["fished"] and "canne" not in s["stash"]:
            d.line([20, 26, 30, 42], fill=PAL["o"])
    return im


def art_lac(s):
    im, d = canvas()
    sky(d, 22, seed=17, aurora=True)
    snow(d, 22, seed=18)
    for x, h in [(4, 16), (12, 20), (70, 18), (78, 14)]:
        pine(d, x, 24, h)
    d.ellipse([2, 26, 78, 50], fill=PAL["I"])
    d.ellipse([34, 34, 46, 40], fill=PAL["B"])                      # fishing hole
    d.arc([34, 34, 46, 40], 180, 360, fill=PAL["N"])
    if s["fished"]:
        d.line([48, 30, 42, 37], fill=PAL["o"])                     # the rod left by the hole
    return im


def art_banquise(s):
    im, d = canvas()
    sky(d, 22, seed=19, aurora=True)
    ice_sea(d, 22, seed=20)
    d.polygon([(0, 49), (0, 34), (20, 32), (34, 38), (40, 49)], fill=PAL["W"])
    d.polygon([(48, 30), (60, 28), (66, 31), (54, 33)], fill=PAL["W"])
    d.polygon([(66, 25), (80, 23), (80, 27)], fill=PAL["W"])        # island, far away
    pine(d, 74, 24, 6)
    d.line([0, 34, 20, 32], fill=PAL["I"])
    return im


def art_rocher(s):
    im, d = canvas()
    sky(d, 20, seed=21)
    ice_sea(d, 20, seed=22)
    d.polygon([(8, 49), (16, 30), (40, 26), (62, 32), (72, 49)], fill=PAL["A"])
    d.polygon([(16, 30), (40, 26), (62, 32), (40, 30)], fill=PAL["W"])
    sprite(im, 20, 30, SEAL); sprite(im, 44, 32, SEAL, flip=True)
    if s["seals_ride"]:
        sprite(im, 34, 14, ["Y", "Y", "Y", ".", "Y"])
    return im


def art_plage(s):
    im, d = canvas()
    sky(d, 22, seed=23, moon=(60, 4))
    ice_sea(d, 22, seed=24)
    d.polygon([(0, 49), (0, 32), (40, 30), (80, 34), (80, 49)], fill=PAL["I"])
    for x in range(4, 80, 9):
        d.point((x, 40 + x % 5), fill=PAL["A"])
    sprite(im, 32, 30, WALRUS)
    return im


def art_ile(s):
    im, d = canvas()
    im2 = im
    sky(d, 30, seed=25, aurora=True)
    for x in range(AW):                                             # big aurora
        y = int(14 + 4 * __import__("math").sin(x / 9))
        d.line([x, y, x, y + 2], fill=PAL["S"])
    ice_sea(d, 34, seed=26)
    d.ellipse([-6, 28, 70, 52], fill=PAL["W"])
    for x, h in [(10, 14), (20, 18), (52, 12)]:
        pine(d, x, 38, h)
    d.polygon([(64, 44), (78, 42), (76, 46)], fill=PAL["I"])        # ice floe
    sprite(im2, 66, 38, SEAL)
    return im


def art_terrier(s):
    im, d = canvas()
    sky(d, 20, seed=27, aurora=True)
    snow(d, 20, seed=28)
    d.pieslice([30, 10, 80, 56], 180, 360, fill=PAL["W"])
    d.arc([30, 10, 80, 56], 180, 360, fill=PAL["I"])
    d.ellipse([46, 22, 64, 40], fill=PAL["K"])                      # burrow
    d.rectangle([44, 33, 66, 40], fill=PAL["W"])
    if not s["fox_happy"]:
        for x, y in [(10, 40), (24, 44), (36, 38)]:                 # cards on the snow
            d.rectangle([x, y, x + 3, y + 2], fill=PAL["W"]); d.point((x + 1, y + 1), fill=PAL["R"])
        sprite(im, 50, 31, FOX, flip=True)
        bundle(im, 66, 36)
    else:
        sprite(im, 22, 34, FOX)
        d.rectangle([36, 36, 42, 40], fill=PAL["W"])                # his own letter
        d.line([37, 38, 41, 38], fill=PAL["B"])
    return im


def art_pied(s):
    im, d = canvas()
    sky(d, 30, seed=29)
    mountains(d, 38)
    snow(d, 38, seed=30)
    d.polygon([(26, 49), (36, 38), (44, 38), (54, 49)], fill=PAL["I"])
    reindeer(im, 4, 34, glowing=True)
    d.ellipse([58, 22, 68, 34], fill=PAL["K"])                      # cave
    return im


def art_grotte(s):
    im, d = canvas("K")
    if "lanterne" not in s["stash"]:
        d.ellipse([60, 4, 76, 18], fill=PAL["N"])                   # the way out, behind you
        for x, y in [(12, 40), (40, 44), (66, 38)]:
            d.point((x, y), fill=PAL["A"])
        return im
    d.ellipse([-10, -10, 90, 64], fill=PAL["N"])
    for x, h, c in [(8, 20, "S"), (18, 28, "I"), (28, 16, "S"), (54, 24, "I"), (64, 30, "S"),
                    (72, 18, "I")]:
        d.polygon([(x - 4, 49), (x, 49 - h), (x + 4, 49)], fill=PAL[c])
        d.line([x, 49 - h, x, 47], fill=PAL["W"])
    for x in range(4, 80, 11):
        d.polygon([(x - 2, 0), (x + 2, 0), (x, 6)], fill=PAL["I"])
    d.ellipse([34, 20, 46, 32], fill=PAL["Y"])                      # lantern light
    d.rectangle([38, 23, 42, 29], fill=PAL["K"]); d.rectangle([39, 24, 41, 28], fill=PAL["Y"])
    if not s["b_grotte"]:
        bundle(im, 44, 42)
    return im


def art_pont(s):
    im, d = canvas()
    sky(d, 26, seed=31)
    d.polygon([(0, 49), (0, 26), (26, 30), (30, 49)], fill=PAL["A"])
    d.polygon([(52, 49), (56, 24), (80, 20), (80, 49)], fill=PAL["A"])
    d.polygon([(0, 26), (26, 30), (0, 30)], fill=PAL["W"])
    d.polygon([(56, 24), (80, 20), (80, 24)], fill=PAL["W"])
    d.rectangle([30, 36, 52, 49], fill=PAL["K"])                    # the gap
    if s["bridge_fixed"]:
        d.line([26, 30, 56, 25], fill=PAL["O"]); d.line([26, 33, 56, 28], fill=PAL["O"])
        for x in range(28, 56, 4):
            d.line([x, 30 - (x - 26) // 6, x, 33 - (x - 26) // 6], fill=PAL["o"])
    else:
        d.polygon([(26, 30), (34, 31), (34, 33), (26, 33)], fill=PAL["I"])   # broken ice
        d.polygon([(48, 27), (56, 25), (56, 28), (48, 30)], fill=PAL["I"])
    return im


def art_sommet(s):
    im, d = canvas()
    sky(d, 49, seed=33, aurora=True)
    d.polygon([(10, 49), (40, 16), (70, 49)], fill=PAL["A"])
    d.polygon([(40, 16), (32, 26), (36, 25), (40, 28), (44, 25), (48, 26)], fill=PAL["W"])
    d.polygon([(70, 46), (76, 44), (80, 46)], fill=PAL["W"])        # the island, far off
    for y in (10, 22, 34):                                          # wind
        d.line([2, y, 14, y], fill=PAL["I"]); d.line([60, y + 4, 76, y + 4], fill=PAL["I"])
    if not s["b_sommet"]:
        bundle(im, 41, 10)
    return im


def art_fin(s):
    im, d = canvas()
    sky(d, 49, seed=35, aurora=True, moon=(50, 6))
    snow(d, 40, seed=36)
    house(d, 4, 32, 12, 8); house(d, 62, 33, 12, 7, wall="G")
    pine(d, 40, 42, 14)
    d.polygon([(28, 22), (44, 22), (42, 27), (30, 27)], fill=PAL["R"])     # sleigh
    d.line([26, 28, 44, 28], fill=PAL["Y"])
    sprite(im, 30, 14, ["..RRRR..", ".RRRRRR.", "..PPPP..", ".WWWWWW."])
    bundle(im, 38, 17)
    reindeer(im, 48, 16, glowing=True, flip=True)
    d.line([44, 24, 50, 22], fill=PAL["O"])
    sprite(im, 6, 42, FOX)
    return im


# ---------------------------------------------------------------- items
def icon(name, s):
    im = Image.new("RGB", (story.ITEM_W, story.ITEM_H), PAL["N"])
    d = ImageDraw.Draw(im)
    if name == "thermos":
        d.rectangle([4, 2, 8, 9], fill=PAL["R"]); d.rectangle([4, 0, 8, 1], fill=PAL["A"])
        d.line([5, 4, 7, 4], fill=PAL["W"])
    elif name == "pelle":
        d.line([2, 0, 7, 5], fill=PAL["O"]); d.polygon([(6, 5), (10, 4), (11, 9), (7, 9)], fill=PAL["A"])
    elif name == "corde":
        d.ellipse([1, 1, 10, 8], outline=PAL["Y"]); d.ellipse([3, 3, 8, 6], outline=PAL["O"])
    elif name == "colis":
        d.rectangle([1, 2, 10, 9], fill=PAL["O"]); d.line([5, 2, 5, 9], fill=PAL["W"])
        d.line([1, 5, 10, 5], fill=PAL["W"])
    elif name == "miel":
        d.rectangle([2, 3, 9, 9], fill=PAL["Y"]); d.rectangle([1, 1, 10, 2], fill=PAL["R"])
        d.line([3, 5, 8, 5], fill=PAL["O"])
    elif name == "lanterne":
        d.line([5, 0, 6, 0], fill=PAL["A"]); d.rectangle([3, 1, 8, 9], fill=PAL["K"])
        d.rectangle([4, 2, 7, 8], fill=PAL["Y"])
    elif name == "carte":
        d.rectangle([0, 1, 11, 8], fill=PAL["W"]); d.rectangle([8, 2, 10, 4], fill=PAL["R"])
        d.line([2, 6, 6, 6], fill=PAL["I"])
    elif name == "pomme":
        d.ellipse([3, 0, 8, 9], fill=PAL["O"])
        for y in (2, 4, 6):
            d.line([4, y, 7, y], fill=PAL["o"])
    elif name == "carotte":
        d.polygon([(1, 4), (9, 2), (9, 6)], fill=PAL["F"]); d.line([9, 4, 11, 1], fill=PAL["G"])
        d.line([9, 4, 11, 7], fill=PAL["G"])
    elif name == "canne":
        d.line([1, 9, 10, 0], fill=PAL["O"]); d.line([10, 0, 10, 8], fill=PAL["W"])
    elif name == "poisson":
        d.ellipse([1, 3, 8, 7], fill=PAL["S"]); d.polygon([(8, 5), (11, 2), (11, 8)], fill=PAL["S"])
        d.point((3, 4), fill=PAL["K"])
    return im


ITEM_TEXT = {
    "thermos": "Un thermos de chocolat chaud. Ça sent super bon, et c'est brûlant !",
    "pelle": "Une grosse pelle à neige.",
    "corde": "Une longue corde bien solide.",
    "colis": "Un colis pour Mirabelle, la boulangère. Il est collant et sent le miel...",
    "miel": "Un pot de miel doré. Miam !",
    "lanterne": "Une lanterne. Elle éclaire très bien dans le noir.",
    "carte": "Une carte postale toute blanche, avec un joli timbre.",
    "pomme": "Une pomme de pin. Elle a une forme rigolote... comme un nez ?",
    "carotte": "Une belle carotte croquante.",
    "canne": "La canne à pêche de Bruno l'ours.",
    "poisson": "Un poisson tout frais. Il frétille encore !",
}


def use_item(s, name):
    return ITEM_TEXT[name]


# ---------------------------------------------------------------- state
BUNDLES = ["b_patinoire", "b_sapin", "b_ours", "b_grotte", "b_sommet", "b_renard"]
FLAGS = ["intro_done", "thermos_given", "pelle_taken", "corde_taken", "snow_cleared",
         "colis_taken", "colis_given", "lanterne_taken", "carte_taken", "ice_melted",
         "riddle_open", "owl_friend", "pomme_taken", "carrot_swapped", "comete_fed",
         "bear_awake", "fished", "seals_ride", "bridge_fixed", "fox_met", "fox_happy",
         "skates", "jokes"] + BUNDLES


def new_state():
    s = {f: False for f in FLAGS}
    s.update(room="atelier", stash=[], found=[], skates=0, jokes=0)
    return s


UI = {"more": "Suite >", "menu": "Menu", "resume": "Continuer"}   # story.py button labels


START_TEXT = ("Oh oh oh... Oh non ! Cette nuit, la tempête a secoué mon traîneau, et les "
              "cartes des enfants se sont envolées ! Aide-moi à retrouver les 6 paquets !")


def counter(s):
    return None if s["room"] == "fin" else f"Cartes {len(s['found'])}/6"


def find(s, bundle_flag):
    s[bundle_flag] = True
    s["found"].append(bundle_flag)
    left = 6 - len(s["found"])
    return (" Plus qu'un paquet !" if left == 1 else
            f" Encore {left} paquets à trouver." if left else
            " Tu as tous les paquets ! Vite, chez le Père Noël !")


def give(s, item):
    s["stash"].append(item)


def take(s, item):
    s["stash"].remove(item)


def has(s, item):
    return item in s["stash"]


def go(room):
    def act(s):
        s["room"] = room
        return None
    return act


def say(text):
    return lambda s: text


# ---------------------------------------------------------------- rooms
TITLES = {
    "atelier": "Atelier du Père Noël", "place": "Place du village",
    "ecurie": "Écurie des rennes", "boulangerie": "La boulangerie", "poste": "Bureau de poste",
    "patinoire": "La patinoire", "lisiere": "Lisière de la forêt",
    "clairiere": "Clairière du hibou", "sapin": "Le grand sapin", "taniere": "Tanière de l'ours",
    "lac": "Le lac gelé", "banquise": "La banquise", "rocher": "Rocher des phoques",
    "plage": "Plage du morse", "ile": "L'île aux aurores", "terrier": "Terrier du renard",
    "pied": "Pied de la montagne", "grotte": "Grotte de cristal", "pont": "Pont de glace",
    "sommet": "Sommet venteux", "fin": "Joyeux Noël !",
}
ART = {
    "atelier": art_atelier, "place": art_place, "ecurie": art_ecurie,
    "boulangerie": art_boulangerie, "poste": art_poste, "patinoire": art_patinoire,
    "lisiere": art_lisiere, "clairiere": art_clairiere, "sapin": art_sapin,
    "taniere": art_taniere, "lac": art_lac, "banquise": art_banquise, "rocher": art_rocher,
    "plage": art_plage, "ile": art_ile, "terrier": art_terrier, "pied": art_pied,
    "grotte": art_grotte, "pont": art_pont, "sommet": art_sommet, "fin": art_fin,
}


def title(s):
    return TITLES[s["room"]]


def art(s):
    return ART[s["room"]](s)


def describe(s):
    r = s["room"]
    if r == "atelier":
        if len(s["found"]) == 6:
            return "Le Père Noël t'attend, tout impatient. Tu as les 6 paquets de cartes !"
        return ("L'atelier sent le sapin et le pain d'épices. Le Père Noël tourne en rond "
                "devant la cheminée. Il a l'air très inquiet.")
    if r == "place":
        t = "Les maisons brillent sous la neige. Un lutin te fait coucou."
        if not s["snow_cleared"]:
            return t + " Au fond, un énorme tas de neige bloque le chemin de la forêt."
        return t + " Au fond, le chemin de la forêt est dégagé."
    if r == "ecurie":
        t = "Ça sent bon le foin. "
        if s["comete_fed"]:
            return t + "Comète, le renne, a le nez qui brille. Il est prêt à voler !"
        return t + "Comète, le renne, est tout mou. Il a trop faim pour voler."
    if r == "boulangerie":
        return ("Mmm, ça sent le pain chaud ! Mirabelle, la lutine boulangère, "
                "sort des biscuits du four.")
    if r == "poste":
        return ("Des milliers de lettres d'enfants attendent dans les casiers. "
                "Gaspard, le lutin postier, trie le courrier.")
    if r == "patinoire":
        if not s["ice_melted"]:
            return ("Des lutins font des glissades. Au milieu de la glace, un paquet de "
                    "cartes est coincé, tout gelé !")
        return "Des lutins font des glissades et des pirouettes sur la glace."
    if r == "lisiere":
        nose = "une pomme de pin" if s["carrot_swapped"] else "une belle carotte"
        return (f"Les sapins commencent ici. Un bonhomme de neige garde le chemin. "
                f"Son nez, c'est {nose} !")
    if r == "clairiere":
        if s["riddle_open"]:
            return RIDDLE
        if s["owl_friend"]:
            return "Hulotte le hibou cligne des yeux. «Hou hou ! Bonjour, mon ami !»"
        return ("Sur une branche, un vieux hibou te regarde avec ses grands yeux. "
                "Il a l'air très malin.")
    if r == "sapin":
        t = "Le plus grand sapin de la forêt ! Il monte jusqu'aux étoiles."
        if not s["b_sapin"]:
            t += " Tout en haut, un paquet de cartes est coincé dans les branches."
        return t
    if r == "taniere":
        if not s["bear_awake"]:
            return ("Un gros ours ronfle devant sa tanière... couché sur un paquet de "
                    "cartes ! Il rêve en souriant.")
        return "Bruno l'ours se lèche les babines. Il est tout content."
    if r == "lac":
        return ("Le lac est gelé, sauf un petit trou rond dans la glace. "
                "Des poissons nagent dessous.")
    if r == "banquise":
        t = "La mer est pleine de morceaux de glace. Au loin, on voit une île sous les aurores."
        return t
    if r == "rocher":
        if s["seals_ride"]:
            return "Les phoques jouent dans l'eau. «On t'emmène sur l'île quand tu veux !»"
        return "Deux phoques se reposent sur un rocher. Ils ont l'air d'avoir faim."
    if r == "plage":
        return "Gustave le morse se dore au clair de lune. Il adore les blagues."
    if r == "ile":
        return ("Les aurores dansent dans le ciel, vertes et bleues. "
                "Des petites traces de pattes partent vers un terrier.")
    if r == "terrier":
        if s["fox_happy"]:
            return "Malice le renard écrit sa lettre au Père Noël, tout fier."
        if s["fox_met"]:
            return "Malice le renard serre le paquet de cartes contre lui. Il a l'air triste."
        return "Un petit renard roux est assis devant son terrier... avec un paquet de cartes !"
    if r == "pied":
        return ("Les montagnes de glace sont immenses. Il y a une grotte toute noire "
                "et un chemin vers un pont.")
    if r == "grotte":
        if not has(s, "lanterne"):
            return "Il fait tout noir ! On n'y voit rien du tout. Il faudrait de la lumière."
        t = "Ta lanterne fait briller des cristaux de toutes les couleurs. C'est magique !"
        return t + (" Un paquet de cartes brille par terre." if not s["b_grotte"] else "")
    if r == "pont":
        if s["bridge_fixed"]:
            return "Ta corde fait un joli pont jusqu'à l'autre côté."
        return "Le pont de glace est cassé au milieu ! Le sommet est juste de l'autre côté."
    if r == "sommet":
        t = "Le vent souffle fort ! On voit tout le Pôle Nord d'ici."
        if not s["b_sommet"]:
            t += " Un paquet de cartes est coincé contre un rocher."
        return t
    return ("Le traîneau s'envole avec toutes les cartes. Malice le renard est invité à la "
            "fête ! Merci, et joyeux Noël !")


RIDDLE = ("«Hou hou ! Une devinette : je suis blanche, je tombe du ciel en hiver, "
          "et je fonds au soleil. Qui suis-je ?»")


def actions(s):
    r, a = s["room"], []
    if r == "atelier":
        if len(s["found"]) == 6:
            a.append(("Rendre les cartes", finish))
        a.append(("Voir le Père Noël", santa))
        a.append(("Sortir", go("place")))
    elif r == "place":
        a += [("Atelier", go("atelier")), ("Écurie", go("ecurie")),
              ("Boulangerie", go("boulangerie")), ("Poste", go("poste")),
              ("Patinoire", go("patinoire"))]
        if s["snow_cleared"]:
            a.append(("Forêt", go("lisiere")))
        elif has(s, "pelle"):
            a.append(("Pelleter la neige", shovel))
        else:
            a.append(("Chemin de la forêt", say("Le tas de neige est bien trop gros ! "
                                                "Il faudrait une pelle.")))
    elif r == "ecurie":
        if not s["pelle_taken"]:
            a.append(("Prendre la pelle", take_pelle))
        if not s["corde_taken"]:
            a.append(("Prendre la corde", take_corde))
        if s["comete_fed"]:
            a.append(("Voler en montagne", fly("pied")))
        elif has(s, "carotte"):
            a.append(("Donner la carotte", feed_comete))
        else:
            a.append(("Caresser Comète", say("Comète frotte sa tête contre toi. Son ventre "
                                             "gargouille : il a très faim !")))
        a.append(("Sortir", go("place")))
    elif r == "boulangerie":
        if has(s, "colis"):
            a.append(("Donner le colis", give_colis))
        a.append(("Parler à Mirabelle", mirabelle))
        a.append(("Sortir", go("place")))
    elif r == "poste":
        a.append(("Parler à Gaspard", gaspard))
        if not s["lanterne_taken"]:
            a.append(("Prendre la lampe", take_lanterne))
        if s["fox_met"] and not s["carte_taken"]:
            a.append(("Demander une carte", ask_card))
        a.append(("Sortir", go("place")))
    elif r == "patinoire":
        if not s["ice_melted"]:
            if has(s, "thermos"):
                a.append(("Verser le chocolat", melt_ice))
            else:
                a.append(("Tirer le paquet", say("Tu tires, tu tires... Rien à faire, la glace "
                                                 "est trop dure. Il faudrait la réchauffer.")))
        a.append(("Patiner", skate))
        a.append(("Retour", go("place")))
    elif r == "lisiere":
        if not s["carrot_swapped"]:
            if has(s, "pomme"):
                a.append(("Changer son nez", swap_nose))
            else:
                a.append(("Prendre la carotte", say("Si tu prends sa carotte, le bonhomme "
                                                    "n'aura plus de nez ! Il faut le remplacer.")))
        a += [("Clairière", go("clairiere")), ("Tanière", go("taniere")),
              ("Lac gelé", go("lac")), ("Village", go("place"))]
    elif r == "clairiere":
        if s["riddle_open"]:
            return [("La neige", answer(True)), ("Le chocolat", answer(False)),
                    ("Un renne", answer(False))]
        if not s["owl_friend"]:
            a.append(("Parler au hibou", owl))
        else:
            a.append(("Parler à Hulotte", say("«Hou hou ! Si tu as besoin de moi, appelle-moi "
                                              "près du grand sapin !»")))
        a += [("Grand sapin", go("sapin")), ("Lisière", go("lisiere"))]
    elif r == "sapin":
        if not s["b_sapin"]:
            if s["owl_friend"]:
                a.append(("Appeler Hulotte", owl_fetch))
            else:
                a.append(("Grimper", say("Tu grimpes un peu... mais c'est beaucoup trop haut ! "
                                         "Il faudrait quelqu'un qui vole.")))
        if not s["pomme_taken"]:
            a.append(("Ramasser une pomme", take_pomme))
        a.append(("Clairière", go("clairiere")))
    elif r == "taniere":
        if not s["bear_awake"]:
            if has(s, "miel"):
                a.append(("Donner le miel", wake_bear))
            else:
                a.append(("Réveiller l'ours", say("«Grrr... zzz... miel...» L'ours se "
                                                  "retourne et continue de dormir.")))
        else:
            a.append(("Parler à Bruno", say("«Merci pour le miel ! Si tu vas pêcher, "
                                            "fais attention à ne pas glisser !»")))
        a.append(("Lisière", go("lisiere")))
    elif r == "lac":
        if has(s, "canne"):
            a.append(("Pêcher", fish))
        else:
            a.append(("Regarder le trou", say("Des poissons argentés passent sous la glace. "
                                              "Avec une canne à pêche, peut-être...")))
        a += [("Banquise", go("banquise")), ("Lisière", go("lisiere"))]
    elif r == "banquise":
        a += [("Rocher des phoques", go("rocher")), ("Plage du morse", go("plage"))]
        if s["seals_ride"]:
            a.append(("Aller sur l'île", ride("ile")))
        else:
            a.append(("Nager vers l'île", say("Brrr ! L'eau est bien trop froide pour nager. "
                                              "Les phoques, eux, nagent très bien...")))
        a.append(("Lac gelé", go("lac")))
    elif r == "rocher":
        if not s["seals_ride"]:
            if has(s, "poisson"):
                a.append(("Donner le poisson", feed_seals))
            else:
                a.append(("Parler aux phoques", say("«Ouf ouf ! On a si faim... Un bon poisson, "
                                                    "et on t'emmène où tu veux !»")))
        a.append(("Banquise", go("banquise")))
    elif r == "plage":
        a += [("Écouter une blague", joke), ("Parler au morse", walrus_hint),
              ("Banquise", go("banquise"))]
    elif r == "ile":
        a += [("Terrier du renard", go("terrier")),
              ("Admirer le ciel", say("Le ciel ondule comme un grand rideau vert. "
                                      "Tu fais un vœu en silence...")),
              ("Retour en phoque", ride("banquise"))]
    elif r == "terrier":
        if not s["fox_happy"]:
            if has(s, "carte"):
                a.append(("Donner la carte", give_card))
            a.append(("Parler au renard", fox))
        else:
            a.append(("Parler à Malice", say("«Merci ! Je vais mettre ma lettre dans la boîte "
                                             "de la poste. À la fête !»")))
        a.append(("Île", go("ile")))
    elif r == "pied":
        a += [("Grotte", go("grotte")), ("Pont de glace", go("pont")),
              ("Voler au village", fly("ecurie"))]
    elif r == "grotte":
        if has(s, "lanterne") and not s["b_grotte"]:
            a.append(("Prendre le paquet", cave_bundle))
        elif not has(s, "lanterne"):
            a.append(("Avancer", say("Aïe ! Tu te cognes contre un cristal. "
                                     "Il te faut une lanterne.")))
        a.append(("Sortir", go("pied")))
    elif r == "pont":
        if s["bridge_fixed"]:
            a.append(("Traverser", go("sommet")))
        elif has(s, "corde"):
            a.append(("Attacher la corde", fix_bridge))
        else:
            a.append(("Sauter", say("Oh là là, c'est beaucoup trop loin pour sauter ! "
                                    "Avec une corde, on pourrait faire un pont.")))
        a.append(("Redescendre", go("pied")))
    elif r == "sommet":
        if not s["b_sommet"]:
            a.append(("Attraper le paquet", summit_bundle))
        a.append(("Regarder au loin", say("Tout là-bas, sur l'île aux aurores, un petit "
                                          "renard roux court avec des cartes !")))
        a.append(("Redescendre", go("pont")))
    elif r == "fin":
        a.append(("Rejouer", restart))
    return a


# ---------------------------------------------------------------- deeds
def santa(s):
    if not s["intro_done"]:
        s["intro_done"] = True
        return ("«Les cartes des enfants sont tombées de mon traîneau ! Il y en a dans le "
                "village, la forêt, la mer et même la montagne. Reviens me voir si tu "
                "es perdu !»")
    return "«" + hint(s) + "»"


def hint(s):
    if not s["ice_melted"]:
        if has(s, "thermos"):
            return "Verse ton chocolat chaud sur la glace de la patinoire !"
        return ("Un paquet est gelé à la patinoire. Il faudrait quelque chose de bien chaud... "
                "Va voir Mirabelle à la boulangerie !")
    if not s["snow_cleared"]:
        return "Pour dégager le chemin de la forêt, il te faut une pelle. Cherche à l'écurie !"
    if not s["b_sapin"]:
        return ("Un paquet est coincé tout en haut du grand sapin. Le hibou de la clairière "
                "pourrait t'aider... s'il t'apprécie !")
    if not s["b_ours"]:
        if has(s, "miel"):
            return "Les ours adorent le miel ! Va vite à la tanière."
        return ("L'ours dort sur un paquet. Il rêve de miel... Gaspard a un colis pour "
                "Mirabelle : apporte-le-lui !")
    if not s["comete_fed"]:
        if has(s, "carotte"):
            return "Donne ta carotte à Comète, à l'écurie !"
        return ("Comète a faim, et les rennes adorent les carottes. Le bonhomme de neige en a "
                "une... mais il lui faut un autre nez !")
    if not s["b_grotte"]:
        return ("Dans la montagne, la grotte de cristal est toute noire. Gaspard, à la poste, "
                "a une lanterne.")
    if not s["b_sommet"]:
        return "Le pont de la montagne est cassé. Avec une corde de l'écurie, tu pourrais passer !"
    if not s["seals_ride"]:
        if has(s, "poisson"):
            return "Les phoques adorent le poisson. Va au rocher des phoques !"
        if has(s, "canne"):
            return "Avec la canne de Bruno, va pêcher au lac gelé !"
        return "Les phoques pourraient t'emmener sur l'île. Ils aiment le poisson..."
    if not s["b_renard"]:
        if has(s, "carte"):
            return "Donne la carte blanche au petit renard !"
        if s["fox_met"]:
            return ("Le renard voudrait recevoir des lettres, lui aussi. Gaspard a sûrement "
                    "une carte toute blanche...")
        return "Sur l'île aux aurores, il y a un petit renard. Va lui parler !"
    return "Tu as tout trouvé ! Donne-moi les cartes !"


def finish(s):
    s["room"] = "fin"
    return None


def restart(s):
    s.clear()
    s.update(new_state())
    s["intro_done"] = True
    return None


def shovel(s):
    s["snow_cleared"] = True
    take(s, "pelle")
    return "Pelletée après pelletée... Ouf ! Le chemin de la forêt est dégagé. Tu poses la pelle."


def take_pelle(s):
    s["pelle_taken"] = True
    give(s, "pelle")
    return "Tu décroches la grosse pelle à neige."


def take_corde(s):
    s["corde_taken"] = True
    give(s, "corde")
    return "Tu prends la longue corde. Elle peut toujours servir !"


def feed_comete(s):
    s["comete_fed"] = True
    take(s, "carotte")
    return ("Crounch crounch ! Comète mange la carotte. Son nez se met à briller. "
            "Il peut voler maintenant !")


def fly(room):
    def act(s):
        s["room"] = room
        return ("Hop ! Comète s'envole au-dessus des nuages..." if room == "pied" else
                "Comète te ramène doucement à l'écurie.")
    return act


def mirabelle(s):
    if not s["thermos_given"]:
        s["thermos_given"] = True
        give(s, "thermos")
        return ("«Tu cherches les cartes ? Tiens, prends ce thermos de chocolat chaud. "
                "Ça réchauffe, même la glace !»")
    if s["colis_given"]:
        return "«Merci encore pour mon miel ! Tu veux un biscuit ? Tiens, croque !»"
    return "«Gaspard devait m'apporter un colis... Il est en retard, ce coquin !»"


def give_colis(s):
    s["colis_given"] = True
    take(s, "colis")
    give(s, "miel")
    return ("«Mon colis ! Mon miel pour les biscuits ! Merci ! Tiens, garde un pot de miel "
            "pour toi.»")


def gaspard(s):
    if not s["colis_taken"]:
        s["colis_taken"] = True
        give(s, "colis")
        return ("«Bonjour ! Tu veux bien porter ce colis à Mirabelle, la boulangère ? "
                "Moi, j'ai trop de lettres à trier !»")
    if s["fox_met"] and not s["carte_taken"]:
        return "«Un renard qui veut une carte ? Demande-moi, j'en ai plein !»"
    return "«Des lettres, des lettres, encore des lettres ! Les enfants écrivent tant !»"


def take_lanterne(s):
    s["lanterne_taken"] = True
    give(s, "lanterne")
    return "«Prends ma lanterne, elle éclaire même au fond des grottes !» dit Gaspard."


def ask_card(s):
    s["carte_taken"] = True
    give(s, "carte")
    return "«Une carte pour un renard ? Quelle bonne idée ! Tiens, avec un beau timbre.»"


def melt_ice(s):
    s["ice_melted"] = True
    take(s, "thermos")
    return ("Pschhh ! Le chocolat chaud fait fondre la glace. Tu récupères le paquet !"
            + find(s, "b_patinoire"))


def skate(s):
    s["skates"] += 1
    return ["Tu glisses... et tu fais une pirouette ! Les lutins applaudissent.",
            "Boum ! Tu tombes sur les fesses. Les lutins rigolent avec toi.",
            "Tu patines main dans la main avec un lutin. Youpi !"][s["skates"] % 3]


def swap_nose(s):
    s["carrot_swapped"] = True
    take(s, "pomme")
    give(s, "carotte")
    return ("Tu mets la pomme de pin à la place de la carotte. Le bonhomme a l'air ravi "
            "de son nouveau nez !")


def owl(s):
    s["riddle_open"] = True
    return RIDDLE


def answer(right):
    def act(s):
        if not right:
            return "«Hou hou ! Non, ce n'est pas ça. Écoute bien et essaie encore !» " + RIDDLE[1:]
        s["riddle_open"] = False
        s["owl_friend"] = True
        return ("«Bravo ! C'est la neige ! Tu es très malin. Je serai ton amie : "
                "appelle-moi près du grand sapin.»")
    return act


def owl_fetch(s):
    return ("Hulotte s'envole en haut du sapin et redescend avec le paquet dans son bec !"
            + find(s, "b_sapin"))


def take_pomme(s):
    s["pomme_taken"] = True
    give(s, "pomme")
    return "Tu ramasses une jolie pomme de pin."


def wake_bear(s):
    s["bear_awake"] = True
    take(s, "miel")
    give(s, "canne")
    return ("L'ours se réveille et mange le miel. «Merci ! Prends le paquet... et ma canne à "
            "pêche aussi !»" + find(s, "b_ours"))


def fish(s):
    s["fished"] = True
    take(s, "canne")
    give(s, "poisson")
    return "Tu attends... ça mord ! Tu attrapes un beau poisson. Tu laisses la canne au bord."


def feed_seals(s):
    s["seals_ride"] = True
    take(s, "poisson")
    return "«Ouf ouf ! Merci ! Monte sur notre bloc de glace, on t'emmène sur l'île !»"


def ride(room):
    def act(s):
        s["room"] = room
        return ("Les phoques poussent ton bloc de glace sur l'eau. Splash !"
                if room == "ile" else "Les phoques te ramènent à la banquise.")
    return act


def joke(s):
    s["jokes"] += 1
    return ["«Quel est le comble pour un morse ? D'avoir les dents longues ! Ho ho !»",
            "«Pourquoi les pingouins n'ont pas froid ? Parce qu'ils ont un manteau ! Ha !»",
            "«Que dit un flocon à un autre flocon ? Rien, il fond de rire !»"][s["jokes"] % 3]


def walrus_hint(s):
    if not s["seals_ride"]:
        return "«Les phoques sont gourmands. Pour un poisson, ils feraient n'importe quoi !»"
    if s["fox_met"] and not s["fox_happy"]:
        if has(s, "carte"):
            return "«Tu as une carte ? Cours vite la donner au petit renard !»"
        return ("«Le petit renard rêve de recevoir une carte, rien qu'à lui. "
                "Gaspard, à la poste, en a plein !»")
    return "«Sur l'île vit un petit renard tout seul. Il est un peu triste, je crois.»"


def fox(s):
    if s["fox_met"]:
        if has(s, "carte"):
            return "«Oh... c'est une carte, que tu as là ? Elle est pour moi ?»"
        return ("«Si seulement j'avais une carte à moi... J'écrirais au Père Noël ! "
                "Le postier du village en a, je crois.»")
    s["fox_met"] = True
    return ("«C'est moi qui ai pris les cartes... Personne ne m'écrit jamais, à moi. "
            "Je voulais juste en lire une.» Il renifle.")


def give_card(s):
    s["fox_happy"] = True
    take(s, "carte")
    return ("«Une carte pour moi ? Je vais écrire au Père Noël ! Tiens, je te rends le "
            "paquet. Merci !»" + find(s, "b_renard"))


def cave_bundle(s):
    return "Entre deux cristaux, tu ramasses le paquet de cartes !" + find(s, "b_grotte")


def fix_bridge(s):
    s["bridge_fixed"] = True
    take(s, "corde")
    return "Tu lances la corde et tu l'attaches bien fort. Voilà un pont tout neuf !"


def summit_bundle(s):
    return "Le vent tire, mais tu tiens bon ! Tu attrapes le paquet." + find(s, "b_sommet")


# ---------------------------------------------------------------- main
WALKTHROUGH = [
    "Voir le Père Noël", "Sortir", "Boulangerie", "Parler à Mirabelle", "Sortir",
    "Patinoire", "Verser le chocolat", "Retour", "Écurie", "Prendre la pelle",
    "Prendre la corde", "Sortir", "Pelleter la neige", "Poste", "Parler à Gaspard",
    "Prendre la lampe", "Sortir", "Boulangerie", "Donner le colis", "Sortir", "Forêt",
    "Clairière", "Parler au hibou", "Le chocolat", "La neige", "Grand sapin",
    "Appeler Hulotte", "Ramasser une pomme", "Clairière", "Lisière", "Changer son nez",
    "Tanière", "Donner le miel", "Lisière", "Lac gelé", "Pêcher", "Banquise",
    "Rocher des phoques", "Donner le poisson", "Banquise", "Aller sur l'île",
    "Terrier du renard", "Parler au renard", "Île", "Retour en phoque", "Lac gelé",
    "Lisière", "Village", "Poste", "Demander une carte", "Sortir", "Écurie",
    "Donner la carotte", "Voler en montagne", "Grotte", "Prendre le paquet", "Sortir",
    "Pont de glace", "Attacher la corde", "Traverser", "Attraper le paquet", "Redescendre",
    "Redescendre", "Voler au village", "Sortir", "Forêt", "Lac gelé", "Banquise",
    "Aller sur l'île", "Terrier du renard", "Donner la carte", "Île", "Retour en phoque",
    "Lac gelé", "Lisière", "Village", "Atelier", "Rendre les cartes",
]


def walkthrough(verbose=False):
    s = new_state()
    for label in WALKTHROUGH:
        acts = dict(actions(s))
        assert label in acts, (s["room"], label, list(acts))
        msg = acts[label](s)
        if verbose:
            print(f"{label:22} -> {s['room']:11} {msg or ''}"[:120])
    assert s["room"] == "fin" and len(s["found"]) == 6
    return s


def check():
    walkthrough(verbose=True)
    wins, rooms = story.random_games(sys.modules[__name__], n=4000, steps=1500,
                                     won=lambda s: s["room"] == "fin")
    missing = set(ART) - rooms
    print(f"random games: {wins}/4000 reached the end; rooms never visited: {missing or 'none'}")
    # no dead ends: from many random mid-game states, Santa's hint path still wins
    assert not missing


def preview(outdir):
    import pathlib
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    s = new_state()
    shots = []
    for room in ART:
        shots.append((room, dict(s, room=room)))
    done = walkthrough()
    for room in ["atelier", "place", "ecurie", "patinoire", "lisiere", "sapin", "taniere",
                 "terrier", "grotte", "pont", "sommet"]:
        shots.append((room + "_after", dict(done, room=room)))
    shots.append(("grotte_lit", dict(s, room="grotte", stash=["lanterne"])))
    for name, st in shots:
        art(st).resize((AW * 4, AH * 4), Image.NEAREST).save(out / f"{name}.png")
    names = list(ITEM_TEXT)
    strip = Image.new("RGB", (len(names) * 14, 12), PAL["K"])
    for i, n in enumerate(names):
        strip.paste(icon(n, s), (i * 14 + 1, 1))
    strip.resize((strip.width * 5, strip.height * 5), Image.NEAREST).save(out / "items.png")
    print(f"wrote {len(shots)} scenes to {out}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "--check":
        check()
    else:
        story.play(sys.modules[__name__])
