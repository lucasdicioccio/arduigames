# arduigame

A second game for the Arduino Uno clone with the 2.4" MCUFRIEND ILI9341
touch shield (240x320, resistive touch). The game isn't chosen yet; this is
the skeleton.

| Path | What |
|---|---|
| `game/game.ino` | The game (currently a touch test screen) |
| `game/hw.h` | Screen setup, calibrated touch, debounced `pollTouch()` |
| `flash.sh` | Builds and uploads: `./flash.sh` |
| `tools/snap.sh` | Takes a webcam photo of the screen |

Needs `arduino-cli` (found on `PATH`, `$ARDUINO_CLI`, or `~/extras/installs`)
and the `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries.

Pins and touch calibration in `game/hw.h` come from the arduipicross project.
To recalibrate, use its `diag` sketch and README.
