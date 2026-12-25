**Memory**: a pairs game for the Arduino Uno clone with the 2.4" MCUFRIEND
ILI9341 touch shield (240x320, resistive touch).

Tap two cards to turn them over. A matching pair stays face up with a green
border. A pair that doesn't match turns back after 0.9 s, or right away if you
tap another card. The end screen shows your tries, the time, and your best
(fewest tries) for that level, which is kept in EEPROM.

| Level | Grid | Pairs |
|---|---|---|
| EASY | 3x4 | 6 |
| MEDIUM | 4x5 | 10 |
| HARD | 6x6 | 18 |

There are 10 pictures (heart, star, sun, moon, tree, house, fish, flower,
mushroom, cherries), drawn with shapes in `drawIcon()` in `memory.ino`.
HARD also uses a colour variant of each picture (purple heart, goldfish,
blue-roofed house, plums, ...), so some pairs differ only by colour.

The sketch uses about 95% of the Uno's flash, mostly for floating-point maths
in the drawings. Trim there first before adding features.
