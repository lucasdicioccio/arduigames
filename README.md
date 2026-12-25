# arduihex

**Hex Spin**: a rotation puzzle for the Arduino Uno clone with the 2.4"
MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

Recreate the small reference picture (top left) on the hex board. Tapping a
tile turns its 6 neighbours one step clockwise; the tapped tile stays put.

- **Margin:** only inner tiles, which have a full ring of neighbours, can be
  tapped. The outer ring is a margin. Its tiles still move when you tap next to
  them, so every tile on the board can be moved.
- **Puzzles** start from the solution and apply random counter-clockwise turns,
  so the same number of clockwise taps always solves them ("Goal"). There may
  be shorter solutions.
- **UNDO** takes back the last move (up to 64). **MENU** returns to the start
  screen.

| Mode | Board | Scramble |
|---|---|---|
| Tutorial 1–3 | radius 2 (19 tiles) | 1, 2 and 3 fixed moves, with hints |
| Easy / Medium / Hard | radius 3 (37 tiles) | 3, 6 and 10 random moves |

Random puzzles pick one of six pictures: target, stripes, pinwheel, flower,
snowflake, diagonals. Pictures are coloured by formulas in `designColor()`
in `game/game.ino`; tutorials are listed in `TUTORIALS`.

| Path | What |
|---|---|
| `game/game.ino` | The game |
| `game/hw.h` | Screen setup, calibrated touch, debounced `pollTouch()` |
| `flash.sh` | Builds and uploads: `./flash.sh` |
| `tools/snap.sh` | Takes a webcam photo of the screen |

Needs `arduino-cli` (found on `PATH`, `$ARDUINO_CLI`, or `~/extras/installs`)
and the `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries. Pins and touch
calibration in `game/hw.h` come from the arduipicross project.
