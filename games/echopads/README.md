# arduiecho

**Echo Pads**: a sequence-memory game for the Arduino Uno clone with the 2.4"
MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

Four pads (red circle, green triangle, blue square, yellow diamond) light up in
a sequence. When the screen says "Your turn", tap the same sequence back.
Every round adds one step. There's no time limit for tapping. A wrong tap
flashes the pad you should have pressed and ends the game. The score is the
number of rounds completed; the best per difficulty is kept in EEPROM.

| Level | Pad lit | Pause between pads |
|---|---|---|
| EASY | 0.7 s | 0.3 s |
| MEDIUM | 0.5 s | 0.22 s |
| HARD | 0.35 s | 0.15 s |

The board has no speaker, so the game is visual only. Tune speeds in the
`LEVELS` table in `game/game.ino`.

| Path | What |
|---|---|
| `game/game.ino` | The game |
| `game/hw.h` | Screen setup, calibrated touch, debounced `pollTouch()` |
| `flash.sh` | Builds and uploads: `./flash.sh` |
| `tools/snap.sh` | Takes a webcam photo of the screen |

Needs `arduino-cli` (found on `PATH`, `$ARDUINO_CLI`, or `~/extras/installs`)
and the `MCUFRIEND_kbv` and `Adafruit TouchScreen` libraries. Pins and touch
calibration in `game/hw.h` come from the arduipicross project.
