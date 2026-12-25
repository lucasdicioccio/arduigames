# Picross

Nonograms on the 2.4" touch shield: four drawn puzzles plus random 5x5,
10x10 and 15x15 puzzles generated on the board.

## Playing

- The menu has four fixed puzzles (from `puzzles.txt`) and three random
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

Add a block to `puzzles.txt`: a `= Name` line (11 characters at most),
then 5 or 10 rows of `#` (filled) and `.` (empty). Then run `./ardui flash picross`;
the pre-build step (`prebuild.sh`) runs `gen.py`, which rebuilds `puzzles.h`. If a
puzzle has more than one solution or needs guessing, `gen.py` prints
`NOT LINE-SOLVABLE` and the flash stops.

