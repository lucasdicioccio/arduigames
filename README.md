# arduisnake

**Snake** for the Arduino Uno clone with the 2.4" MCUFRIEND ILI9341 touch
shield (240x320, resistive touch).

Steer with the arrow pad under the field. Eat apples to grow, and don't run
into yourself. The game waits for your first arrow press. Quick double turns
are buffered, and a turn straight back into the body is ignored. Best scores
per level are kept in EEPROM.

| Level | One step every | Edges |
|---|---|---|
| EASY | 0.22 s | wrap around (dashed border) |
| MEDIUM | 0.16 s | solid walls |
| HARD | 0.11 s | solid walls |

The field is 19x17 cells of 12 px. The body is a ring buffer of up to 255
cells plus an occupancy bitmap. That RAM use (about half the Uno's 2 KB) is
the main limit if the field grows. Tune speeds in the `LEVELS` table in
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
