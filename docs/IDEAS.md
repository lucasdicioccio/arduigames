# Ideas

Directions we discussed but haven't built. Figures are estimates for the Uno
(ATmega328P: 32 KB flash, 2 KB RAM, 16 MHz) with the display and touch
layer, which already takes about 18 KB of flash.

## 0. First step for anything SD-based: test the slot

The shield's microSD slot uses the Uno's SPI pins: CS on pin 10, plus 11, 12
and 13. None of them clash with the LCD (2–9, A0–A4) or touch (8, 9, A2, A3)
pins. Clone shields sometimes have a dead or oddly wired slot, so check
before designing around it. Use a FAT32 microSD card of 32 GB or less. A
small sketch should list the files and draw a BMP. MCUFRIEND_kbv's
`showBMP_kbv_Uno` example is a good starting point.

## 1. SD card for content

- **What:** puzzle packs (picross, Hex Spin pictures, Memory card sets),
  full-colour BMP pictures, saved games and score history.
- **Win:** content isn't limited by flash, and can be edited on the PC without
  reflashing. A PC tool could turn any image into picross puzzles.
- **Cost:** the full SD library is roughly 5–8 KB of flash plus a 512-byte RAM
  buffer, leaving about 6–8 KB for game logic. Petit FatFs (read-only) is
  about 2–3 KB with about 50 bytes of RAM. Drawing-heavy games don't have
  room: Memory is already at 95%.

## 2. USB: the PC as co-processor

**Started:** `games/hostlink` + `host/` (see the README). First game: the
`adventure` script. Next possibilities: sound on the PC, saving progress,
more stories, a webcam game.

- **What:** the PC runs the game (e.g. Python) and sends short draw commands
  over serial. The board draws, and sends taps back.
- **Win:** no flash limit for game logic. PC-side sound, webcam games, score
  tables, two-player games across machines.
- **Limit:** bandwidth. At 115,200 baud a full 240x320 frame takes about 13 s,
  so send commands or small tiles, not frames. The CH340 can probably run at
  1 Mbaud (about 10x). The board only works while connected.
- **Shape:** a shared serial protocol library in `libraries/`, plus a host
  script in `tools/`.

## 3. A small VM, with programs on the SD card

A bytecode interpreter in flash that runs programs stored on the SD card,
loading code as it's needed, so programs can be much larger than 32 KB.

- **Board:** a stack VM (about 2–4 KB) plus Petit FatFs read-only (about 2–3 KB).
  Built-in calls for drawing (rect, circle, text) and touch go through
  ArduiHW, plus random numbers and EEPROM.
- **Code paging:** a few 64-byte cache lines of SD sectors in RAM. Loops stay
  cached. A miss costs about 1 ms (one sector read).
- **PC:** a Python compiler for a small scripting language that writes
  bytecode files to the card. `./ardui` could get a command for it.

Estimated budget:

| | Flash | RAM |
|---|---|---|
| Display + touch | ~18 KB | ~400 B |
| Petit FatFs | ~2.5 KB | ~50 B |
| VM + built-in calls | ~3–4 KB | stack ~128 B, variables ~512 B, code cache ~256 B |
| Total | ~24 KB of 32 KB | ~1.4 KB of 2 KB |

- **Good for:** turn-based and puzzle games with lots of content (adventure,
  puzzle collections, card games). Drawing stays native and fast. The
  interpreter only runs logic, at roughly 50–200k simple ops/s.
- **Not good for:** action games doing heavy per-frame work in script.
- **Real limit:** about 0.5 KB of live variables. Big data (levels,
  pictures) has to stay on the card and be read on demand.
- **Existing options:** Tiny BASIC variants load whole programs into RAM, so
  programs stay tiny. CHIP-8 could use the same paging trick, but runs existing
  programs rather than our own.

## 4. A bigger board

The shield also fits:

- **Arduino Mega:** 256 KB flash, 8 KB RAM. MCUFRIEND_kbv supports it.
- **Uno-shaped ESP32 board**, e.g. "D1 R32": about 520 KB RAM and MBs of
  flash; the `esp32` core is already installed. Enough to run MicroPython or
  Lua directly.

This is the quickest way to big programs, if the goal is the games rather
than the challenge of fitting into an Uno. The pins and calibration in
ArduiHW would need checking on the new board.

## Smaller follow-ups

- **Picross:** while the stylus is held, highlight the row and column clues
  under it. Also possible: a zoom mode for 15x15, saving a half-solved
  puzzle, a way to reset saved progress.
- **Memory:** at 95% flash. Precompute the star and flower points (no float
  trig) before adding anything.
- **Game ideas not built yet:** four in a row (vs. computer), sliding tiles,
  a drawing pad.
- **Repo:** it's public but has no LICENSE file yet. MIT would let others
  reuse it.
