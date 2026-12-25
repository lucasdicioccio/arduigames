# arduigames

Small touch-screen games for an Arduino Uno clone with a 2.4" MCUFRIEND
ILI9341 shield (240x320, resistive touch). The board holds one game at a time:
flash the one you want.

| Sketch | What | Flash used |
|---|---|---|
| `picross` | Nonograms: drawn puzzles and random 5x5 / 10x10 / 15x15 | 84% |
| `xmassums` | Add up the numbers on the tree's ornaments to light the star | 76% |
| `carrots` | Carrot Catch: tap carrots before they vanish | 78% |
| `hexspin` | Hex Spin: rotate rings of hex tiles to match a picture | 83% |
| `memory` | Memory: find the matching pairs | 95% |
| `echopads` | Echo Pads: repeat a growing sequence | 73% |
| `lanterns` | Lanterns: switch lanterns until all are lit, with solver hints | 80% |
| `snake` | Snake with an on-screen arrow pad | 76% |
| `holiday` | Not a game: pixel tree with falling snow | 53% |
| `hostlink` | Touch terminal for games that run on the PC (see below) | 66% |
| `diag` (in `tools/`) | Hardware check and touch calibration | 63% |

Each game folder has its own README with rules and tuning notes.

## Building and flashing

```sh
./ardui list               # list sketches
./ardui flash snake        # compile and upload
./ardui build picross      # compile only
./ardui build-all          # compile everything; run after changing shared code
./ardui monitor            # serial monitor, 115200 baud
./ardui snap out.jpg       # webcam photo of the screen
PORT=/dev/ttyUSB1 ./ardui flash memory   # force a port
```

The board's CH340 port moves between `/dev/ttyUSB0` and `/dev/ttyUSB1` when it
reconnects, so `ardui` uses whichever is present.

Requirements:

- `arduino-cli`, found on `PATH`, in `$ARDUINO_CLI`, or in `~/extras/installs`
- The `arduino:avr` core
- The `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries:
  `arduino-cli lib install "Adafruit TouchScreen"`

## Games that run on the PC

With the `hostlink` sketch flashed, the board becomes a touch screen for a
Python program on the PC: the PC sends drawing commands over USB (500,000
baud, each one acknowledged, about 3 ms per round trip) and gets taps back.
Game logic, art and text then have no flash or RAM limits.

```sh
./ardui flash hostlink     # once
./ardui host arcade        # menu of every adventure, with pictures: tap one to play
./ardui host noel          # « Les cartes perdues du Père Noël », 20 places, for children (French)
./ardui host buckette      # dashboard: Claude Code limits from Buckette
./ardui host projectz_dash # dashboard: projectz plan completion and waiting decisions
```

`host/story.py` is a small engine for picture adventures (scene art, text,
paged action buttons, an item stash). Adventures are written as data, one
TOML file each in `host/adventures/`, with pictures built from the scenery
and sprite library in `host/artkit.py`: see [docs/ADVENTURES.md](docs/ADVENTURES.md)
to write one. `python3 host/storyfile.py check FILE` validates a file, plays
its walkthrough and random games, and checks that every screen fits;
`preview FILE DIR` draws every scene. In the menu, tap a room's title during
a game to go back to the menu; the game resumes where it was.
`noel.py` is written directly in Python on the same engine. The Buckette dashboard reads its API key from
buckette-cli's config (`~/.config/buckette/context.json`) at runtime.

Both dashboards read their settings (which projects or buckets, display names,
refresh and rotation times) from `~/.config/arduigames/dashboards.toml`, kept
outside the repo; `host/dashboards.example.toml` lists every setting.

Needs `pyserial` and `Pillow`. `host/hostlink.py` is the client library
(`fill_rect`, `text`, `image`, `wait_tap`, ...). Run it directly for a link
test. `python3 host/adventure.py --preview DIR` saves every scene as PNGs and
checks that all texts fit the screen.

## Layout

| Path | What |
|---|---|
| `ardui` | Build / flash script for every sketch |
| `libraries/ArduiHW/` | Shared layer: screen setup, pins, calibrated and debounced touch (`pollTouch()`), `inRect()` |
| `games/<name>/<name>.ino` | One folder per game. An optional `prebuild.sh` runs before compiling. |
| `host/` | PC side of hostlink games: client library and games |
| `tools/diag/` | Diagnostic sketch: finds touch pins, shows calibration targets |
| `tools/snap.sh`, `tools/camexp.py` | Webcam snapshot. The script sets a short exposure so the backlit screen doesn't blow out, then restores auto exposure. |
| `docs/CALIBRATION.md` | How to recalibrate the touch panel |
| `docs/IDEAS.md` | Directions not built yet: SD content, USB co-processor, a VM with programs on SD, bigger boards |

`ardui` compiles every sketch with `--library libraries/ArduiHW`, so a game
only needs `#include <ArduiHW.h>`. Pins and calibration live only in
`ArduiHW.h`.

## Adding a game

1. Create `games/<name>/<name>.ino` (the folder and file names must match).
2. `#include <ArduiHW.h>`, call `screenBegin()` in `setup()`, and read taps
   with `pollTouch(x, y, down, up)` in `loop()`.
3. `./ardui flash <name>`.

## History

Each game started as its own repository and was imported here with
`git subtree`. Every original commit is kept: each import is a merge commit
whose second parent is the old repo's history. Per-file history stops at the
reorganisation, because files had different paths in the old repos (for
example `game/game.ino`). To see a game's earlier commits:

```sh
git log --oneline --grep "Import arduisnake"   # find the import merge
git log --oneline <that-commit>^2             # the old repo's history
```

The original repos were `arduipicross`, `arduigame` (now `xmassums`),
`arduicarrots`, `arduihex`, `arduimemory`, `arduiecho`, `arduilanterns` and
`arduisnake`.
