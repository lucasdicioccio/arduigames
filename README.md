# arduigame

**Xmas sums**: a little arithmetic game for the Arduino Uno clone with the
2.4" MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

Ornaments on a Christmas tree show numbers from 1 to 19. Add them up, type the
total on the keypad (DEL erases, OK submits), and a right answer lights the
star on top of the tree. Rounds start with 2 ornaments, go to 3 after 3 stars
and to 4 after 6.

- **EASY**: the total is always under 25.
- **HARD**: any total (up to 76).

MENU (top right) goes back to the mode choice and resets the star counter.

| Path | What |
|---|---|
| `game/game.ino` | The game |
| `game/hw.h` | Screen setup, calibrated touch, debounced `pollTouch()` |
| `flash.sh` | Builds and uploads: `./flash.sh` |
| `tools/snap.sh` | Takes a webcam photo of the screen |

Needs `arduino-cli` (found on `PATH`, `$ARDUINO_CLI`, or `~/extras/installs`)
and the `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries.

Pins and touch calibration in `game/hw.h` come from the arduipicross project.
To recalibrate, use its `diag` sketch and README.
