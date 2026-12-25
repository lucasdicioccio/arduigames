# arduicarrots

**Carrot Catch**: a reflex game for the Arduino Uno clone with the 2.4"
MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

The start screen shows a rabbit and three difficulties. In a 30-second round,
carrots pop up at random spots and vanish again. Tap them before they go. The
end screen shows carrots caught and missed, plus the best score for that
difficulty, which is kept in EEPROM.

| | Carrot stays | New carrot every | Max on screen |
|---|---|---|---|
| EASY | 2.0 s | 1.0 s | 2 |
| MEDIUM | 1.3 s | 0.65 s | 3 |
| HARD | 0.8 s | 0.4 s | 5 |

Each timing gets ±25% randomness. Tune them in the `LEVELS` table in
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
