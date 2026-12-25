# arduilanterns

**Lanterns**: a switching puzzle for the Arduino Uno clone with the 2.4"
MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

Tapping a lantern switches it and its up, down, left and right neighbours
between lit and dark. Light every lantern.

- **Generation:** puzzles start fully lit and get random taps.
- **Goal:** an on-board solver (Gaussian elimination over GF(2), then a search
  over the free variables) finds the true minimum number of taps, shown as
  "Goal". The generator retries until that minimum equals the level's target.
- **HINT** highlights a lantern that belongs to a shortest solution from the
  current position. Hints used are counted.

| Mode | Grid | Minimum taps |
|---|---|---|
| Tutorial 1 | 3x3 | 1 (centre) |
| Tutorial 2 | 3x3 | 1 (corner: fewer neighbours) |
| Tutorial 3 | 3x3 | 2 (overlapping: switched twice = back) |
| Easy | 3x3 | 3 |
| Medium | 4x4 | 4 |
| Hard | 5x5 | 6 |

The solver was checked against brute force on 3x3 and 4x4 boards. Tune the
levels in the `LEVELS` table and the tutorials in `TUTORIALS` in
`game/game.ino`.

| Path | What |
|---|---|
| `game/game.ino` | The game |
| `game/hw.h` | Screen setup, calibrated touch, debounced `pollTouch()` |
| `flash.sh` | Builds and uploads: `./flash.sh` |
| `tools/snap.sh` | Takes a webcam photo of the screen |

Needs `arduino-cli` (found on `PATH`, `$ARDUINO_CLI`, or `~/extras/installs`)
and the `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries. Pins and touch
calibration in `game/hw.h` come from the arduipicross project.
