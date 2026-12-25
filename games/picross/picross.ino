// Picross for Arduino Uno + MCUFRIEND 2.4" ILI9341 touch shield (240x320).
// Puzzles live in puzzles.h, generated from puzzles.txt by gen.py (run by
// ./ardui as a pre-build step).
#include <EEPROM.h>
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)
#include "puzzles.h"

// ---- Look ----
#define C_BG      0xF79B  // warm paper
#define C_CELL    0xFFFF
#define C_FILL    0x2948  // dark navy
#define C_MARK    0xC9E7  // muted red
#define C_LINE    0xBDF7
#define C_LINE5   0x4208
#define C_TEXT    0x0000
#define C_DONE    0xA514
#define C_BTN     0x3A73
#define C_BTNTXT  0xFFFF
#define C_WIN     0xFC60  // orange

// ---- Layout ----
const int W = 240;
uint8_t GX, GY;                   // grid origin; clues live left/above (per size)
const int BTN_Y = 250, BTN_H = 56;
const int MODE_X = 8, MODE_W = 140;
const int MENU_X = 156, MENU_W = 76;
const uint8_t MAX_TILES = 4;     // one row of 4 fixed puzzles on the menu
const int RND_X = 7, RND_Y0 = 125, RND_W = 226, RND_H = 48, RND_STEP = 56;
const uint8_t RND_SIZES[3] = {15, 10, 5};  // random buttons, top to bottom

enum Cell : uint8_t { EMPTY, FILLED, MARKED };
enum Screen : uint8_t { MENU, PLAY, WON };

const uint8_t MAXN = 15;
const uint8_t RANDOM_PUZZLE = 255;
uint8_t grid[MAXN][MAXN];
uint16_t solRows[MAXN];           // current solution, bit (N-1-c) of row r
uint8_t N, cellPx, txt;           // size, cell pixels, clue text size
uint8_t clueGap, clueLineH;       // clue spacing (tighter for 15x15)
uint8_t cur;                      // puzzle index, or RANDOM_PUZZLE
bool markMode = false;
Screen screen = MENU;
uint16_t rowDone, colDone;        // clue lines currently satisfied
uint16_t solvedMask;              // persisted in EEPROM
unsigned long playStart;          // millis() when the current puzzle started

// ---------- Persistence ----------
const uint8_t EE_MAGIC = 0xA7;
void loadProgress() {
  if (EEPROM.read(0) != EE_MAGIC) { EEPROM.write(0, EE_MAGIC); EEPROM.put(1, (uint16_t)0); }
  EEPROM.get(1, solvedMask);
}
void saveSolved(uint8_t i) { solvedMask |= (1u << i); EEPROM.put(1, solvedMask); }

// ---------- Puzzle access ----------
uint8_t puzzleSize(uint8_t i) { return pgm_read_byte(&PUZZLES[i].size); }
bool sol(uint8_t r, uint8_t c) { return (solRows[r] >> (N - 1 - c)) & 1; }

// Run lengths of a line. src: 0 = solution, 1 = player's grid. Returns count.
uint8_t lineRuns(bool isRow, uint8_t idx, bool player, uint8_t *out) {
  uint8_t k = 0, run = 0;
  for (uint8_t j = 0; j <= N; j++) {
    bool on = false;
    if (j < N) {
      uint8_t r = isRow ? idx : j, c = isRow ? j : idx;
      on = player ? grid[r][c] == FILLED : sol(r, c);
    }
    if (on) run++;
    else if (run) { out[k++] = run; run = 0; }
  }
  return k;
}

bool lineComplete(bool isRow, uint8_t idx) {
  uint8_t a[8], b[8];
  uint8_t na = lineRuns(isRow, idx, false, a), nb = lineRuns(isRow, idx, true, b);
  if (na != nb) return false;
  for (uint8_t i = 0; i < na; i++) if (a[i] != b[i]) return false;
  return true;
}

// ---------- Drawing ----------
void button(int x, int y, int w, int h, const __FlashStringHelper *label, uint16_t col) {
  tft.fillRoundRect(x, y, w, h, 8, col);
  tft.setTextColor(C_BTNTXT);
  tft.setTextSize(2);
  int len = strlen_P((const char *)label);
  tft.setCursor(x + (w - len * 12) / 2 + 1, y + (h - 16) / 2 + 1);
  tft.print(label);
}

void drawCell(uint8_t r, uint8_t c) {
  int x = GX + c * cellPx + 1, y = GY + r * cellPx + 1, s = cellPx - 1;
  uint8_t v = grid[r][c];
  if (screen == WON) {
    tft.fillRect(x, y, s, s, sol(r, c) ? C_WIN : C_CELL);
    return;
  }
  tft.fillRect(x, y, s, s, v == FILLED ? C_FILL : C_CELL);
  if (v == MARKED) {
    int m = s / 4;
    tft.drawLine(x + m, y + m, x + s - 1 - m, y + s - 1 - m, C_MARK);
    tft.drawLine(x + s - 1 - m, y + m, x + m, y + s - 1 - m, C_MARK);
  }
}

void drawGridLines() {
  int len = N * cellPx;
  for (uint8_t i = 0; i <= N; i++) {
    uint16_t col = (i % 5 == 0) ? C_LINE5 : C_LINE;
    tft.drawFastVLine(GX + i * cellPx, GY, len + 1, col);
    tft.drawFastHLine(GX, GY + i * cellPx, len + 1, col);
  }
}

uint8_t digits(uint8_t v) { return v >= 10 ? 2 : 1; }

void drawRowClue(uint8_t r) {
  uint8_t runs[8];
  uint8_t k = lineRuns(true, r, false, runs);
  if (k == 0) runs[k++] = 0;
  int y = GY + r * cellPx;
  tft.fillRect(0, y + 1, GX - 1, cellPx - 1, C_BG);
  tft.setTextSize(txt);
  tft.setTextColor((rowDone >> r) & 1 ? C_DONE : C_TEXT);
  int cw = 6 * txt, gap = clueGap, x = GX - 3;
  for (int i = k - 1; i >= 0; i--) {
    x -= digits(runs[i]) * cw;
    tft.setCursor(x, y + (cellPx - 8 * txt) / 2 + 1);
    tft.print(runs[i]);
    x -= gap;
  }
}

void drawColClue(uint8_t c) {
  uint8_t runs[8];
  uint8_t k = lineRuns(false, c, false, runs);
  if (k == 0) runs[k++] = 0;
  int x = GX + c * cellPx;
  tft.fillRect(x + 1, 0, cellPx - 1, GY - 1, C_BG);
  tft.setTextSize(txt);
  tft.setTextColor((colDone >> c) & 1 ? C_DONE : C_TEXT);
  int lineH = clueLineH, y = GY - 2;
  for (int i = k - 1; i >= 0; i--) {
    y -= lineH;
    tft.setCursor(x + (cellPx - digits(runs[i]) * 6 * txt) / 2 + 1, y + txt);
    tft.print(runs[i]);
  }
}

void drawModeButton() {
  tft.fillRoundRect(MODE_X, BTN_Y, MODE_W, BTN_H, 8, C_BTN);
  // icon
  int ix = MODE_X + 14, iy = BTN_Y + 16;
  tft.fillRect(ix, iy, 24, 24, C_CELL);
  if (markMode) {
    tft.drawLine(ix + 4, iy + 4, ix + 19, iy + 19, C_MARK);
    tft.drawLine(ix + 5, iy + 4, ix + 20, iy + 19, C_MARK);
    tft.drawLine(ix + 19, iy + 4, ix + 4, iy + 19, C_MARK);
    tft.drawLine(ix + 20, iy + 4, ix + 5, iy + 19, C_MARK);
  } else {
    tft.fillRect(ix + 3, iy + 3, 18, 18, C_FILL);
  }
  tft.setTextColor(C_BTNTXT);
  tft.setTextSize(2);
  tft.setCursor(ix + 36, BTN_Y + 21);
  tft.print(markMode ? F("MARK") : F("FILL"));
}

void drawBottomPlay() {
  tft.fillRect(0, BTN_Y - 6, W, 320 - BTN_Y + 6, C_BG);
  drawModeButton();
  button(MENU_X, BTN_Y, MENU_W, BTN_H, F("MENU"), C_BTN);
}

void drawPlay() {
  tft.fillScreen(C_BG);
  // puzzle number in the top-left corner
  tft.setTextSize(2);
  tft.setTextColor(C_DONE);
  tft.setCursor(6, 6);
  if (cur == RANDOM_PUZZLE) tft.print('?');
  else { tft.print('#'); tft.print(cur + 1); }
  drawGridLines();
  for (uint8_t r = 0; r < N; r++)
    for (uint8_t c = 0; c < N; c++) drawCell(r, c);
  for (uint8_t i = 0; i < N; i++) { drawRowClue(i); drawColClue(i); }
  drawBottomPlay();
}

void drawMenu() {
  tft.fillScreen(C_BG);
  tft.setTextColor(C_FILL);
  tft.setTextSize(3);
  tft.setCursor((W - 7 * 18) / 2, 12);
  tft.print(F("PICROSS"));
  const int T = 52, G = 6, X0 = (W - 4 * T - 3 * G) / 2, Y0 = 50;
  for (uint8_t i = 0; i < NUM_PUZZLES && i < MAX_TILES; i++) {
    int x = X0 + (i % 4) * (T + G), y = Y0 + (i / 4) * (T + G);
    bool done = (solvedMask >> i) & 1;
    tft.fillRoundRect(x, y, T, T, 6, done ? C_CELL : C_BTN);
    uint8_t n = puzzleSize(i);
    if (done) {
      uint8_t px = 40 / n;
      int ox = x + (T - n * px) / 2, oy = y + (T - n * px) / 2;
      for (uint8_t r = 0; r < n; r++)
        for (uint8_t c = 0; c < n; c++)
          if ((pgm_read_word(&PUZZLES[i].rows[r]) >> (n - 1 - c)) & 1)
            tft.fillRect(ox + c * px, oy + r * px, px, px, C_WIN);
    } else {
      tft.setTextColor(C_BTNTXT);
      tft.setTextSize(2);
      tft.setCursor(x + (T - digits(i + 1) * 12) / 2 + 1, y + 10);
      tft.print(i + 1);
      tft.setTextSize(1);
      const char *sz = n == 5 ? "5x5" : "10x10";
      tft.setCursor(x + (T - strlen(sz) * 6) / 2 + 1, y + 34);
      tft.print(sz);
    }
  }
  button(RND_X, RND_Y0, RND_W, RND_H, F("RANDOM 15x15"), C_FILL);
  button(RND_X, RND_Y0 + RND_STEP, RND_W, RND_H, F("RANDOM 10x10"), C_FILL);
  button(RND_X, RND_Y0 + 2 * RND_STEP, RND_W, RND_H, F("RANDOM 5x5"), C_FILL);
  tft.setTextColor(C_DONE);
  tft.setTextSize(1);
  tft.setCursor(66, 300);
  tft.print(F("Tap a puzzle to play"));
}

// ---------- Game logic ----------
void setSize(uint8_t n) {
  N = n;
  if (n == 5)       { cellPx = 34; txt = 2; GX = 60; GY = 64; clueGap = 8; clueLineH = 20; }
  else if (n == 10) { cellPx = 17; txt = 1; GX = 60; GY = 64; clueGap = 4; clueLineH = 10; }
  else              { cellPx = 11; txt = 1; GX = 66; GY = 75; clueGap = 2; clueLineH = 9; }
}

void startPuzzle(uint8_t i) {
  cur = i;
  setSize(puzzleSize(i));
  for (uint8_t r = 0; r < N; r++) solRows[r] = pgm_read_word(&PUZZLES[i].rows[r]);
  beginPlay();
}

void beginPlay() {
  playStart = millis();
  memset(grid, EMPTY, sizeof(grid));
  rowDone = colDone = 0;
  for (uint8_t k = 0; k < N; k++) {           // empty lines are complete from the start
    if (lineComplete(true, k)) rowDone |= 1u << k;
    if (lineComplete(false, k)) colDone |= 1u << k;
  }
  markMode = false;
  screen = PLAY;
  drawPlay();
}

bool isSolved() {
  for (uint8_t r = 0; r < N; r++)
    for (uint8_t c = 0; c < N; c++)
      if ((grid[r][c] == FILLED) != sol(r, c)) return false;
  return true;
}

void showWin() {
  screen = WON;
  if (cur != RANDOM_PUZZLE) saveSolved(cur);
  for (uint8_t r = 0; r < N; r++)
    for (uint8_t c = 0; c < N; c++) drawCell(r, c);
  tft.fillRect(0, BTN_Y - 6, W, 320 - BTN_Y + 6, C_BG);
  // headline: the picture's name, or the board size for a random puzzle
  // (printed piecewise: snprintf would pull ~1.5 KB of printf into flash)
  char name[12];
  uint8_t len;
  if (cur == RANDOM_PUZZLE) len = (N >= 10 ? 5 : 3) + 8;  // "15x15 solved!"
  else { strncpy_P(name, PUZZLES[cur].name, sizeof(name)); name[11] = 0; len = strlen(name) + 1; }
  tft.setTextColor(C_FILL);
  tft.setTextSize(2);
  tft.setCursor((W - len * 12) / 2, BTN_Y);
  if (cur == RANDOM_PUZZLE) { tft.print(N); tft.print('x'); tft.print(N); tft.print(F(" solved!")); }
  else { tft.print(name); tft.print('!'); }
  // solve time, then how to leave: "Time m:ss - tap for menu"
  unsigned long secs = (millis() - playStart) / 1000;
  unsigned long mins = secs / 60;
  uint8_t s = secs % 60;
  len = 5 + (mins >= 100 ? 3 : mins >= 10 ? 2 : 1) + 3 + 15;
  tft.setTextColor(C_DONE);
  tft.setTextSize(1);
  tft.setCursor((W - len * 6) / 2, BTN_Y + 30);
  tft.print(F("Time "));
  tft.print(mins);
  tft.print(':');
  if (s < 10) tft.print('0');
  tft.print(s);
  tft.print(F(" - tap for menu"));
}

// Set one cell, refreshing its clues if their completion changed.
void setCell(uint8_t r, uint8_t c, uint8_t v) {
  if (grid[r][c] == v) return;
  grid[r][c] = v;
  drawCell(r, c);
  bool rd = lineComplete(true, r), cd = lineComplete(false, c);
  if (rd != ((rowDone >> r) & 1)) { rowDone ^= 1u << r; drawRowClue(r); }
  if (cd != ((colDone >> c) & 1)) { colDone ^= 1u << c; drawColClue(c); }
}

// ---------- Random puzzle generator ----------
// Makes a random picture, then checks it with a line solver (the same logic a
// player uses). Wherever the solver gets stuck, one undecided cell of the
// picture is flipped and the check reruns, until the puzzle has exactly one
// solution reachable without guessing. grid[][] is used as the solver's scratch.
const uint8_t K_UNK = 0, K_FILL = 1, K_EMPTY = 2;

// Deduce what one line forces. cells[i * stride] holds K_* values; returns
// true if anything new was learned. F[i] bit j: the first i cells can hold
// exactly the first j blocks. B[i] bit j: cells i.. can hold blocks j...
bool solveLine(const uint8_t *clue, uint8_t k, uint8_t *cells, uint8_t stride) {
  uint8_t n = N;
  uint16_t F[MAXN + 1], B[MAXN + 1], canFill = 0, canEmpty = 0;
  auto at = [&](uint8_t i) { return cells[i * stride]; };
  auto fits = [&](uint8_t s, uint8_t L) {
    if (s + L > n) return false;
    for (uint8_t x = s; x < s + L; x++) if (at(x) == K_EMPTY) return false;
    return s + L == n || at(s + L) != K_FILL;
  };
  auto after = [&](uint8_t s, uint8_t L) { return (uint8_t)min(n, s + L + 1); };

  memset(F, 0, sizeof(F));
  F[0] = 1;
  for (uint8_t i = 0; i < n; i++)
    for (uint8_t j = 0; j <= k; j++) {
      if (!((F[i] >> j) & 1)) continue;
      if (at(i) != K_FILL) F[i + 1] |= 1u << j;
      if (j < k && fits(i, clue[j])) F[after(i, clue[j])] |= 1u << (j + 1);
    }
  memset(B, 0, sizeof(B));
  B[n] = 1u << k;
  for (int i = n - 1; i >= 0; i--)
    for (int j = k; j >= 0; j--) {
      if (at(i) != K_FILL && ((B[i + 1] >> j) & 1)) B[i] |= 1u << j;
      if (j < k && fits(i, clue[j]) && ((B[after(i, clue[j])] >> (j + 1)) & 1)) B[i] |= 1u << j;
    }
  for (uint8_t c = 0; c < n; c++)       // empty between blocks
    if (at(c) != K_FILL && (F[c] & B[c + 1])) canEmpty |= 1u << c;
  for (uint8_t j = 0; j < k; j++)       // every valid placement of block j
    for (uint8_t s = 0; s + clue[j] <= n; s++)
      if (((F[s] >> j) & 1) && fits(s, clue[j]) && ((B[after(s, clue[j])] >> (j + 1)) & 1)) {
        for (uint8_t x = s; x < s + clue[j]; x++) canFill |= 1u << x;
        if (s + clue[j] < n) canEmpty |= 1u << (s + clue[j]);  // the gap after it
      }
  bool changed = false;
  for (uint8_t c = 0; c < n; c++) {
    if (at(c) != K_UNK) continue;
    bool f = (canFill >> c) & 1, e = (canEmpty >> c) & 1;
    if (f != e) { cells[c * stride] = f ? K_FILL : K_EMPTY; changed = true; }
  }
  return changed;
}

// Line-solve the current solRows into grid[][]; returns undecided cell count.
uint8_t solveAll() {
  memset(grid, K_UNK, sizeof(grid));
  uint8_t clue[8], k;
  for (bool changed = true; changed;) {
    changed = false;
    for (uint8_t i = 0; i < N; i++) {
      k = lineRuns(true, i, false, clue);
      changed |= solveLine(clue, k, &grid[i][0], 1);
      k = lineRuns(false, i, false, clue);
      changed |= solveLine(clue, k, &grid[0][i], MAXN);
    }
  }
  uint8_t unk = 0;
  for (uint8_t r = 0; r < N; r++)
    for (uint8_t c = 0; c < N; c++) unk += grid[r][c] == K_UNK;
  return unk;
}

void generateRandom() {
  static bool seeded = false;
  if (!seeded) { randomSeed(micros() ^ ((uint32_t)analogRead(A5) << 16)); seeded = true; }
  for (;;) {
    // random picture, ~50% filled, then one majority-smoothing pass for blobs
    uint16_t raw[MAXN];
    for (uint8_t r = 0; r < N; r++) {
      raw[r] = 0;
      for (uint8_t c = 0; c < N; c++) if (random(100) < 50) raw[r] |= 1u << (N - 1 - c);
    }
    for (uint8_t r = 0; r < N; r++) {
      solRows[r] = 0;
      for (uint8_t c = 0; c < N; c++) {
        // majority of the cells that exist around (r, c): edges and corners
        // have fewer neighbours, so compare against the real count
        uint8_t s = 0, cnt = 0;
        for (int8_t dr = -1; dr <= 1; dr++)
          for (int8_t dc = -1; dc <= 1; dc++) {
            int8_t rr = r + dr, cc = c + dc;
            if (rr >= 0 && rr < N && cc >= 0 && cc < N) { s += (raw[rr] >> (N - 1 - cc)) & 1; cnt++; }
          }
        bool on = 2 * s == cnt ? (raw[r] >> (N - 1 - c)) & 1 : 2 * s > cnt;
        if (on) solRows[r] |= 1u << (N - 1 - c);
      }
    }
    // repair until uniquely line-solvable; give up and restart after 60 flips
    for (uint8_t fixes = 0; fixes < 60; fixes++) {
      uint8_t unk = solveAll();
      if (unk == 0) {
        // an empty or near-empty board is trivially "unique": require 25% fill
        uint8_t filled = 0;
        for (uint8_t r = 0; r < N; r++)
          for (uint8_t c = 0; c < N; c++) filled += sol(r, c);
        if (filled * 4 >= N * N) return;
        break;  // too sparse: draw a new picture
      }
      uint8_t pick = random(unk);
      for (uint8_t r = 0; r < N; r++)
        for (uint8_t c = 0; c < N; c++)
          if (grid[r][c] == K_UNK && pick-- == 0) solRows[r] ^= 1u << (N - 1 - c);
    }
  }
}

// b: index of the pressed random button (0 = 15x15, 1 = 10x10, 2 = 5x5)
void startRandom(uint8_t b) {
  cur = RANDOM_PUZZLE;
  setSize(RND_SIZES[b]);
  int by = RND_Y0 + b * RND_STEP;
  tft.fillRect(RND_X, by, RND_W, RND_H, C_BG);
  tft.setTextColor(C_FILL);
  tft.setTextSize(2);
  tft.setCursor(RND_X + (RND_W - 13 * 12) / 2, by + 17);
  tft.print(F("Generating..."));
  unsigned long t0 = millis();
  generateRandom();
  Serial.print(F("RANDOM ")); Serial.print(millis() - t0); Serial.print(F("ms"));
  for (uint8_t r = 0; r < N; r++) { Serial.print(' '); Serial.print(solRows[r], HEX); }
  Serial.println();
  beginPlay();
}

// Drag state: the first touched cell decides the action, which is then applied
// along a single row or column to cells that had the same starting state.
struct Drag { bool active; uint8_t r0, c0, from, to; int8_t axis; } drag;  // axis: -1 none, 0 row, 1 col

void handlePlayTouch(int x, int y, bool down) {
  int span = N * cellPx;
  bool onGrid = inRect(x, y, GX, GY, span, span);
  if (down) {
    drag.active = false;
    if (inRect(x, y, MODE_X, BTN_Y, MODE_W, BTN_H)) { markMode = !markMode; drawModeButton(); return; }
    if (inRect(x, y, MENU_X, BTN_Y, MENU_W, BTN_H)) { screen = MENU; drawMenu(); return; }
    if (!onGrid) return;
    uint8_t r = (y - GY) / cellPx, c = (x - GX) / cellPx;
    uint8_t want = markMode ? MARKED : FILLED;
    drag = { true, r, c, grid[r][c], (uint8_t)(grid[r][c] == want ? EMPTY : want), -1 };
    setCell(r, c, drag.to);
  } else if (drag.active && onGrid) {
    uint8_t r = (y - GY) / cellPx, c = (x - GX) / cellPx;
    if (drag.axis < 0) {
      if (r == drag.r0 && c == drag.c0) return;
      drag.axis = (r == drag.r0) ? 0 : (c == drag.c0) ? 1 : (abs(c - drag.c0) >= abs(r - drag.r0) ? 0 : 1);
    }
    // fill every cell between the start and the finger along the locked axis
    uint8_t a = drag.axis == 0 ? drag.c0 : drag.r0, b = drag.axis == 0 ? c : r;
    for (uint8_t i = min(a, b); i <= max(a, b); i++) {
      uint8_t rr = drag.axis == 0 ? drag.r0 : i, cc = drag.axis == 0 ? i : drag.c0;
      if (grid[rr][cc] == drag.from) setCell(rr, cc, drag.to);
    }
  } else {
    return;
  }
  if (isSolved()) { drag.active = false; showWin(); }
}

void handleMenuTouch(int x, int y) {
  const int T = 52, G = 6, X0 = (W - 4 * T - 3 * G) / 2, Y0 = 50;
  for (uint8_t b = 0; b < 3; b++)
    if (inRect(x, y, RND_X, RND_Y0 + b * RND_STEP, RND_W, RND_H)) { startRandom(b); return; }
  for (uint8_t i = 0; i < NUM_PUZZLES && i < MAX_TILES; i++) {
    int tx = X0 + (i % 4) * (T + G), ty = Y0 + (i / 4) * (T + G);
    if (inRect(x, y, tx, ty, T, T)) { startPuzzle(i); return; }
  }
}

void setup() {
  Serial.begin(115200);
  loadProgress();
  screenBegin();
  drawMenu();
}

void loop() {
  int x, y;
  bool down, up;
  if (pollTouch(x, y, down, up)) {
    if (screen == MENU && down) handleMenuTouch(x, y);
    else if (screen == WON && down) { screen = MENU; drawMenu(); }
    else if (screen == PLAY) handlePlayTouch(x, y, down);
  }
  delay(5);
}
