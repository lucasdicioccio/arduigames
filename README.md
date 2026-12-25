# arduipicross

Picross (nonogram) for an Arduino Uno clone with a 2.4" MCUFRIEND ILI9341
touch shield (240x320, resistive touch).

## Layout

| Path | What |
|---|---|
| `picross/picross.ino` | The game |
| `picross/puzzles.h` | Generated puzzle data, do not edit |
| `tools/puzzles.txt` | Puzzles as ASCII art: edit this |
| `tools/gen.py` | Builds `puzzles.h` and checks each puzzle is solvable by logic alone |
| `diag/diag.ino` | Hardware diagnostic: touch pins, LCD ID, raw touch readings |
| `showcase/showcase.ino` | Holiday scene: pixel tree and falling snow (`./flash.sh showcase`) |
| `tools/snap.sh` | Takes a webcam photo of the screen |
| `flash.sh` | Builds and uploads to the board |

## Flashing

```sh
./flash.sh          # regenerate puzzles, compile and upload the game
./flash.sh diag     # upload the diagnostic sketch instead
PORT=/dev/ttyUSB0 ./flash.sh   # force a port
```

The script uses `arduino-cli` from `PATH`, or `$ARDUINO_CLI`, or the copy in
`~/extras/installs`. It needs the `MCUFRIEND_kbv` and `Adafruit TouchScreen`
libraries:

```sh
arduino-cli lib install "Adafruit TouchScreen"
```

The CH340 port moves between `/dev/ttyUSB0` and `/dev/ttyUSB1` when the
board reconnects, so the script uses whichever one is present.

## Playing

- The menu has four fixed puzzles (from `tools/puzzles.txt`) and three random
  sizes. Only the first four puzzles in the file are shown.
- Tap a tile or button to start.
- **FILL / MARK** (bottom left) switches between filling cells and marking
  them with an X.
- Drag along a row or column to paint several cells at once.
- A clue turns grey when its line matches.
- Solved puzzles show as thumbnails in the menu. They are saved in EEPROM.
- **RANDOM 15x15 / 10x10 / 5x5** generates a new puzzle on the board in under a second. The
  generator makes a random blobby picture, then runs a line solver over it.
  Wherever the solver gets stuck, it flips an undecided cell and tries again,
  so every random puzzle has exactly one solution that needs no guessing.
  Random puzzles aren't saved. The 15x15 cells are 11 px, so a stylus helps.

## Adding puzzles

Add a block to `tools/puzzles.txt`: a `= Name` line (11 characters at most),
then 5 or 10 rows of `#` (filled) and `.` (empty). Then run `./flash.sh`. If a
puzzle has more than one solution or needs guessing, `gen.py` prints
`NOT LINE-SOLVABLE` and the flash stops.

## Touch calibration

Resistive panels differ from board to board. Calibrate if taps land on the
wrong cell, or if touches are missed or appear where you didn't touch.

### 1. Find the touch pins

```sh
./flash.sh diag
```

Open the serial monitor at 115200 baud:

```sh
arduino-cli monitor -p /dev/ttyUSB0 -c baudrate=115200
```

The first lines look like this:

```
TOUCHPINS ok=1 XP=8 XM=A2 YP=A3 YM=9
LCD ID=0x9341
SIZE 240x320
```

Copy the pins into `picross/picross.ino`:

```cpp
const int XP = 8, XM = A2, YP = A3, YM = 9;
```

If `ok=0`, detection failed. Check that the shield is seated properly.

### 2. Measure the raw range

With `diag` running, the screen shows five cyan **+** targets at known pixel
positions. Their coordinates are also printed on serial as `TARGET n x y`. Use a
stylus, or anything firm and blunt, and tap the centre of each target in
order: 1 top-left, 2 top-right, 3 bottom-right, 4 bottom-left, 5 centre. Each
press prints one or more lines:

```
T <rawX> <rawY> <pressure>
```

Average the raw values for each target. Raw values are linear in pixels, so
extend the line through the targets out to the screen edges:

```
slopeX  = (rawX@220 - rawX@20) / 200          # raw units per pixel
TS_LEFT = rawX@20  - 20  * slopeX
TS_RT   = rawX@220 + 20  * slopeX             # px 240
slopeY  = (rawY@300 - rawY@60) / 240
TS_TOP  = rawY@60  - 60  * slopeY
TS_BOT  = rawY@300 + 20  * slopeY             # px 320
```

Use target 5 as a check: its raw values should map to about (120, 180). Put
the results in `picross/picross.ino`:

```cpp
const int TS_LEFT = 98, TS_RT = 911, TS_TOP = 68, TS_BOT = 910;
```

Stylus readings from this board, 2026-12-10:

| Target | px | raw X | raw Y |
|---|---|---|---|
| 1 | 20, 60 | 166 | 224 |
| 2 | 220, 60 | 842 | 229 |
| 3 | 220, 300 | 845 | 858 |
| 4 | 20, 300 | 168 | 853 |
| 5 | 120, 180 | 511 | 534 (fit predicts 504, 541) |

Don't calibrate by tapping the glass corners with a finger. The first
calibration was done that way and came out about 20 px narrow on each side,
which made the edge columns of a 15x15 grid miss.

Raw X increases left to right and raw Y increases top to bottom. If your panel
is mirrored, the slope comes out negative; the formulas still work. If X and
Y are swapped (raw X changes when you move up and down), swap `p.x` and `p.y`
in `readTouch()`.

### 3. Pressure threshold

`MINPRESSURE` (default 200) filters out noise. If touches appear when you
aren't touching, raise it. If light taps are missed, lower it. Use the third
number in the `T` lines to see what your presses read.

### 4. Check

Run `./flash.sh` and open a 10x10 puzzle. Tap the four corner cells and the
centre cell. If one edge is consistently off by a cell, move the matching
`TS_*` value by about 30 raw units.

## Webcam check

`tools/snap.sh out.jpg [exposure]` captures one frame from `/dev/video0`. The
camera's auto exposure turns the backlit screen into a white rectangle, so the
script uses a manual exposure (default 60) and restores auto exposure
afterwards.
