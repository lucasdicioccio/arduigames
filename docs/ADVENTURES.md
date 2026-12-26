# Writing adventures

Adventures are TOML files in `host/adventures/`, one per adventure. The menu
(`./ardui host arcade`) lists them all. They run on the board through
HostLink: a picture at the top (80x50 pixels, shown 3x), the room title,
up to five lines of text, up to four action buttons (more are paged), and an
eight-slot stash of items.

```sh
python3 host/storyfile.py check host/adventures/NAME.toml      # must say ok
python3 host/storyfile.py preview host/adventures/NAME.toml DIR  # look at DIR/sheet.png
python3 host/storyfile.py play host/adventures/NAME.toml       # on the board
```

## The screen's limits (the checker enforces them)

| What | Limit |
|---|---|
| Room title | 20 characters (big font) |
| Text (room text, messages, hints, item texts) | 5 lines of 38 characters, about 180 characters |
| Action label | 18 characters |
| Adventure title (`meta.title`) | 22 characters |
| Stash | 8 items at once |
| Art | 80x50 pixels, 16 colours (the palette below) |

The board's font has French accents (é è ê ë à â ç î ï ô ù û É « »), but
not À Â È Ê Î Ô Ù Û or œ (they become A, E, oe...). Write « » for French
quotes; inside a TOML "..." string a plain " must be written \" (or use « »).

Room `texts` take the first match, so put the most specific state first.

## The file

```toml
[meta]
title = "The Lost Rocket"       # shown in the menu
lang = "en"                     # en | fr (button labels follow it)
audience = "kids"               # kids | adults
start = "garden"                # first room
cover = "garden"                # room whose picture is the menu tile (default: start)
intro = "Text shown at the very start."
counter = { label = "Stars", total = 3 }   # optional: a "Stars 1/3" badge, see 'found'
stash = ["torch"]               # optional: items the player starts with
# counter = { label = "Fantômes", total = 4, left = "Encore {n}.", done = "Tous apaisés." }
#                               left/done replace the "found" messages
# counter_messages = false      # or turn those messages off
walkthrough = ["Open the shed", "Take the key", "item:torch", "..."]
# palette = { I = "purple" }    # optional: recolour a palette letter (see below)

[items.torch]
icon = "torch"                  # a library icon, or 10 rows of 12 letters
text = "A little torch."        # shown when the item is tapped in the stash
[[items.torch.use]]             # optional: tapping does something (first match wins)
when = "!torch_on"
do = ["set torch_on"]
say = "Click! The torch is on."

[[hints]]                       # optional: what the "hint" effect says (first match)
when = "!has:key"
text = "Look for a key in the shed."

[rooms.garden]
title = "The garden"
text = "Default text of the room."
[[rooms.garden.texts]]          # optional: replaces the text when it applies (first match)
when = "shed_open"
text = "The shed stands open."
[[rooms.garden.extras]]         # optional: appended when it applies
when = "!has:key"
text = " A key glints in the grass."
art = [
  ["sky", "day", 30],
  ["ground", "grass", 30],
  ["sprite", "kid", 20, 28],
  ["sprite", "chest", 50, 34, {when = "!chest_open"}],
]
[[rooms.garden.actions]]
label = "Take the key"
when = "!has:key"
do = ["give key"]
say = "You pick up the key."
[[rooms.garden.actions]]
label = "Go to the shed"
go = "shed"                     # with no say, the new room's text is shown

[rooms.end]
title = "Home again"
final = true                    # an ending: a "Play again" button is added
text = "The end!"
art = [["sky", "night", 49], ["moon", 60, 5]]
```

### Conditions (`when`)

Space-separated tests, all of which must hold:

| Test | True when |
|---|---|
| `flag` / `!flag` | the flag is set / not set |
| `has:item` / `!has:item` | the item is / isn't in the stash |
| `visited:room` / `!visited:room` | the player has / hasn't been there |
| `count>=3`, `count<3`, `count=3` | the counter (see `found`) |

`|` separates alternatives: `when = "has:key | door_open"` holds when you
have the key or the door is open; `"a b | c"` means (a and b) or c.

### Effects (`do`)

Applied in order:

| Effect | Does |
|---|---|
| `set flag` / `clear flag` | set / unset a flag |
| `give item` / `take item` | put an item in the stash / remove it |
| `go room` | move (same as `go = "room"`) |
| `found` | add one to the counter; the message gets "2 more to find." |
| `hint` | add the first matching hint to the message |
| `end room` | go to an ending |

Messages are: the action's `say`, then what effects add. When an action
says nothing, the (new) room's text is shown.

## Art

A scene is a list of layers drawn in order. Colours are palette letters:

| Letter | Colour | Letter | Colour |
|---|---|---|---|
| `K` | black | `r` | dark red |
| `N` | night blue | `G` | green |
| `B` | blue | `g` | dark green |
| `S` | sky blue | `O` | brown |
| `W` | white | `o` | dark brown |
| `I` | ice / pale blue | `Y` | gold / yellow |
| `R` | red | `P` | skin / peach |
| `A` | grey | `F` | orange |

`palette = { I = "purple" }` in `[meta]` swaps a letter for another colour
in the whole adventure: purple, violet, pink, teal, lime, sand, darkgrey,
cream, or `[r, g, b]`. Library sprites using that letter change too.

| Layer | Arguments |
|---|---|
| `["fill", c]` | the whole picture in one colour (a start for dark rooms) |
| `["sky", kind, horizon]` | night (N), dusk (N, B, R bands), day (S, I), dawn (B, S, F), space (K); stars come with night, dusk, space |
| `["stars", seed]`, `["moon", x, y]`, `["sun", x, y]`, `["clouds", seed]`, `["aurora"]` | |
| `["ground", kind, y]` | snow, sand, grass, rock, dirt, lava, ice: from y to the bottom |
| `["sea", y]` | water from y down |
| `["room", wall, floor, floor_y]` | inside: walls wood, stone, metal, plaster; floor wood, stone, metal, carpet, dirt, grass |
| `["window", x, y, w, h]`, `["door", x, y, w, h, colour]` | |
| `["tree", kind, x, base, height]` | pine, palm, round, dead, fern |
| `["house", x, y, w, h, wall, roof]` | |
| `["mountains", base]`, `["volcano", x, base, h]`, `["hill", colour, x0, x1, top]` | |
| `["cave", x, y, w, h]` | a black arch |
| `["planet", x, y, r, colour, ring]` | ring: true/false |
| `["torch", x, y]`, `["web", x, y]` | wall torch, cobweb |
| `["rect", c, x0, y0, x1, y1]`, `["box", ...]` (outline), `["ellipse", ...]`, `["line", ...]` | |
| `["dot", c, x, y]`, `["poly", c, [x0, y0, x1, y1, ...]]` | |
| `["sprite", name, x, y]`, add `"flip"` to mirror | options: `{scale = 2, tint = {G = "Y"}}`, see below; an item icon name works too |

Any layer can end with `{when = "..."}` to appear only then: a chest that
opens, a door, a character who leaves.

A sprite's options go in the same table: `{scale = 2}` draws it twice as big
(or 3), `{tint = {G = "Y"}}` swaps colours (a yellow dino from the green
one), `{flip = true}` mirrors it:
`["sprite", "dino", 30, 20, {scale = 2, tint = {G = "F", g = "r"}, when = "!dino_gone"}]`.

**Library sprites** (`host/artkit.py`): santa, elf, pirate, kid, astronaut,
knight, witch, owl, fox, cat, seal, parrot, crab, monkey, dino, bigdino, egg,
ghost, bat, alien, robot, bear, snowman, reindeer, chest, chest_open, ship,
boat, rocket, ufo, candle, skull, bundle, sign, flag, barrel, crystal, gem,
coins, bones, nest, lamp.

**Library icons** (12x10, for items): key, rope, lantern, map, coin, shovel,
fish, bottle, gem, torch, battery, bone, egg, feather, potion, book, cookie,
flower, apple, star, card, carrot, crystal, wrench, net, candle, ring, leaf,
banana, compass.

Your own sprites go in the file, as rows of letters (`.` is see-through):

```toml
[sprites]
lighthouse = ["..R..", ".WWW.", ".RRR.", ".WWW.", ".RRR."]

[icons]           # exactly 12 wide, 10 tall
shell = ["............", "....FFFF....", ...]
```

## Heroes, dice and fights (optional)

Add a `[hero]` table and the adventure becomes a little role-playing game:
the hero has hit points and stats, actions can roll a d20, and monsters
fight back. The badge on the picture then shows `PV 5/8  Niv 2`. Nothing
here is needed for a plain adventure.

```toml
[hero]
hp = 6                                    # starting (and maximum) hit points
stats = {force = 0, magie = 0, ruse = 0}  # every stat the adventure uses
levels = [2, 5]                           # xp for level 2, 3: +2 max HP, +1 best stat
inn = "auberge"                           # where a knocked-out hero wakes up
ko = "Pouf ! Une petite sieste..."        # optional: the knock-out message
level = "Niveau {n} ! Bravo !"            # optional: the level-up message

[classes.guerriere]                       # effect "class guerriere" picks it
stats = {force = 3, ruse = 1}             # added on top of hero.stats
hp = 8
stash = ["epee"]                          # starting items
```

Picking a class also sets a flag of the same name (`when = "guerriere"`).
The stat names `force`, `magie` and `ruse` are what fights use; in English
write `strength`, `magic` and `wits` and set `strength = "strength"`,
`magic = "magic"` and `wits = "wits"` in `[hero]`.

**Dice checks.** An action with `roll = "force 12"` rolls d20 + force
against 12 (a 20 always works, a 1 always fails), then runs `win` or `fail`,
each a table of `say`, `do` and `go`. The action's own `say` and `do` run
first. The roll is animated on the board. Let a failed roll be tried again
(keep the action available): never lock progress behind luck.

```toml
[[rooms.pont.actions]]
label = "Sauter le ruisseau"
when = "!saute"
roll = "force 10"
win = {say = "Hop ! De l'autre côté.", do = ["set saute"]}
fail = {say = "Plouf ! Les pieds mouillés. On réessaie ?"}
```

**Fights.** The effect `fight gobelin` starts a fight with `[monsters.gobelin]`.
The screen then shows the monster's art, title and text, and the buttons
Attaquer (d20 + force against `armor`, 1 damage, 2 on a 20), Lancer un sort
(only if magie > 0: d20 + magie, 2 damage), Parler (only if the monster has
`talk`: d20 + ruse against `talk`; success makes it a friend at once) and
Fuir (back to the room, the monster at full HP). After each move the
monster rolls d20 against `to_hit` and takes `damage` HP. At 0 HP the hero
wakes up at the inn (or the last `rest`), healed, keeping items: no game
over. Items can be used during a fight (a potion with `do = ["heal 3"]`).

```toml
[monsters.gobelin]
name = "Le gobelin"              # used in sentences: "Le gobelin te rate."
title = "Un gobelin !"           # screen title (20 characters)
text = "Un gobelin grognon te barre la route."
art = [["fill", "g"], ["sprite", "dino", 30, 20, {tint = {G = "R"}}]]
hp = 3                           # 2-5 for kids
armor = 10                       # what Attaquer and Lancer un sort must reach
to_hit = 13                      # what the monster must roll: higher is gentler
damage = 1
xp = 1
talk = 12                        # optional: makes "Parler" available
talk_label = "Offrir un gâteau"  # optional: the Parler button's label
flee = true                      # false: no Fuir (a boss)
win = {say = "Le gobelin s'enfuit en pleurnichant.", do = ["set gobelin_parti"]}
friend = {say = "Le gobelin rit et te laisse passer.", do = ["set gobelin_parti"]}
```

`win` runs when its HP reach 0, `friend` when Parler works (`win` if
there is no `friend`). Both must set whatever lets the story go on.

More effects: `class NAME`, `fight MONSTER`, `heal 3` (or `heal` for full),
`hurt 1`, `stat force 1`, `xp 2`, `rest` (full HP, and wake up here after a
knock-out). More conditions: `stat:force>=2`, `hp<3`, `level>=2`.

The checker plays the walkthrough with loaded dice (the hero always rolls
20, monsters always 1), so a fight takes `ceil(hp / 2)` Attaquer steps in
it. It also prints how often each class wins each fight at level 1; for
young children keep every class above about 70%. Long fight messages are
checked too: keep monster names short.

## Writing tips

- One idea per room. Two or three puzzles per region; gate regions with an
  item or a helper ("not all places are connected to the start").
- For children: short sentences, a friendly helper who gives hints (an
  action with `do = ["hint"]`), wrong answers that say "try again", no way
  to get stuck for good, no scary deaths.
- For grown-ups: more text, wit, harder (but fair) chains, red herrings.
- Every item should be used; every locked thing should have a clue.
- Riddles: a "Listen" action sets `riddle_open`; answers are actions with
  `when = "riddle_open"`; the right one clears it and sets a reward flag.
- Keep at most 8 items in the stash: take items away when they are used.
- The walkthrough must reach an ending; the checker also plays random games
  and fails on any screen that doesn't fit.
