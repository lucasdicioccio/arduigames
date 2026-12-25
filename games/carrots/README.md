**Carrot Catch**: a reflex game for the Arduino Uno clone with the 2.4"
MCUFRIEND ILI9341 touch shield (240x320, resistive touch).

The start screen shows a rabbit and four modes. In a 30-second round,
carrots pop up at random spots and vanish again. Tap them before they go:
each catch sets off a small firework burst. The
end screen shows carrots caught and missed, plus the best score for that
difficulty, which is kept in EEPROM.

| | Carrot stays | New carrot every | Max on screen |
|---|---|---|---|
| EASY | 2.6 s | 1.3 s | 2 |
| MEDIUM | 1.8 s | 0.9 s | 3 |
| HARD | 1.1 s | 0.6 s | 4 |
| CONTINUOUS | 2.6 s | 1.3 s | 2 |

CONTINUOUS uses the EASY settings with no time limit. The timer counts up,
and STOP (top right) ends the run and shows carrots caught and missed and the
time played. It has no best score.

Each timing gets ±25% randomness. Tune them in the `LEVELS` table in
`carrots.ino`.
