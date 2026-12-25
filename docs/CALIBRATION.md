# Touch calibration

Resistive panels differ from board to board. Calibrate if taps land on the
wrong cell, or if touches are missed or appear where you didn't touch.

## 1. Find the touch pins

```sh
./ardui flash diag
```

Open the serial monitor at 115200 baud:

```sh
./ardui monitor
```

The first lines look like this:

```
TOUCHPINS ok=1 XP=8 XM=A2 YP=A3 YM=9
LCD ID=0x9341
SIZE 240x320
```

Copy the pins into `libraries/ArduiHW/src/ArduiHW.h`:

```cpp
const int XP = 8, XM = A2, YP = A3, YM = 9;
```

If `ok=0`, detection failed. Check that the shield is seated properly.

## 2. Measure the raw range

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
the results in `libraries/ArduiHW/src/ArduiHW.h`:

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
in `readTouch()` in `ArduiHW.h`.

## 3. Pressure threshold

`MINPRESSURE` (default 200) filters out noise. If touches appear when you
aren't touching, raise it. If light taps are missed, lower it. Use the third
number in the `T` lines to see what your presses read.

## 4. Check

Run `./ardui flash picross` and open a 10x10 puzzle. Tap the four corner cells and the
centre cell. If one edge is consistently off by a cell, move the matching
`TS_*` value by about 30 raw units.


Every game reads these constants from the shared library, so after changing
them run `./ardui build-all` and reflash the game you're playing.
