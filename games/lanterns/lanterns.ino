// Lanterns: tapping a lantern switches it and its up/down/left/right
// neighbours between lit and dark. Light every lantern.
// Puzzles start fully lit and get random taps; an on-board GF(2) solver finds
// the true minimum number of taps (the goal) and powers the HINT button.
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Colours ----
#define C_NIGHT  0x0849
#define C_PANEL  0x10C4
#define C_TEXT   0xFFFF
#define C_DIM    0x9CD3
#define C_BTN    0x3A73
#define C_GLOW   0x4A20   // halo around a lit lantern
#define C_LIT    0xFD20
#define C_CORE   0xFFE6
#define C_RIB    0xC2E0
#define C_DARK   0x3186
#define C_DRIB   0x4228
#define C_CAP    0x2945
#define C_HINT   0x07FF

// ---- Board ----
const uint8_t MAXN = 25;
uint8_t W, H, N, cellPx;
int boardX, boardY;
uint32_t lit;           // bit per lantern: 1 = lit
uint32_t allMask;

uint32_t pattern(uint8_t j) {  // lanterns switched by tapping j
  uint8_t r = j / W, c = j % W;
  uint32_t b = 1UL << j;
  if (r > 0) b |= 1UL << (j - W);
  if (r < H - 1) b |= 1UL << (j + W);
  if (c > 0) b |= 1UL << (j - 1);
  if (c < W - 1) b |= 1UL << (j + 1);
  return b;
}

uint8_t popcount32(uint32_t v) { uint8_t n = 0; while (v) { v &= v - 1; n++; } return n; }
uint8_t parity32(uint32_t v) { return popcount32(v) & 1; }

// Smallest set of taps that lights everything from the current state, as a
// bitmask (0 if already solved). Gaussian elimination over GF(2), then try
// every combination of the free variables (at most 2^4 on these boards).
uint32_t solveMin() {
  const uint32_t RHS = 1UL << 31;
  uint32_t need = ~lit & allMask, rows[MAXN];
  for (uint8_t i = 0; i < N; i++) rows[i] = pattern(i) | (((need >> i) & 1) ? RHS : 0);
  int8_t pivCol[MAXN];
  uint8_t freeCols[MAXN], nFree = 0, rank = 0;
  for (uint8_t col = 0; col < N; col++) {
    int8_t r = -1;
    for (uint8_t k = rank; k < N; k++) if ((rows[k] >> col) & 1) { r = k; break; }
    if (r < 0) { freeCols[nFree++] = col; continue; }
    uint32_t t = rows[r]; rows[r] = rows[rank]; rows[rank] = t;
    for (uint8_t k = 0; k < N; k++) if (k != rank && ((rows[k] >> col) & 1)) rows[k] ^= rows[rank];
    pivCol[rank++] = col;
  }
  uint32_t best = 0;
  uint8_t bestCnt = 255;
  for (uint16_t m = 0; m < (1u << nFree); m++) {
    uint32_t xf = 0;
    for (uint8_t k = 0; k < nFree; k++) if ((m >> k) & 1) xf |= 1UL << freeCols[k];
    uint32_t x = xf;
    for (uint8_t r = 0; r < rank; r++)
      if (((rows[r] >> 31) & 1) ^ parity32(rows[r] & xf & allMask)) x |= 1UL << pivCol[r];
    uint8_t cnt = popcount32(x);
    if (cnt < bestCnt) { bestCnt = cnt; best = x; }
  }
  return best;
}

// ---- Puzzles ----
struct Tutorial { uint8_t nTaps; uint8_t taps[2]; const char *hint1, *hint2; };
const char H1a[] PROGMEM = "Tap a lantern: it and", H1b[] PROGMEM = "its neighbours switch";
const char H2a[] PROGMEM = "Corners and edges have", H2b[] PROGMEM = "fewer neighbours";
const char H3a[] PROGMEM = "Switched twice = back", H3b[] PROGMEM = "to how it was";
const char HRa[] PROGMEM = "Light every lantern", HRb[] PROGMEM = "Stuck? Ask for a HINT";
// 3x3 tutorials; the scramble taps are also the (unique) solution
const Tutorial TUTORIALS[3] = {
  {1, {4}, H1a, H1b},
  {1, {0}, H2a, H2b},
  {2, {1, 4}, H3a, H3b},
};
struct Level { const char *name; uint8_t size, taps; uint16_t color; };
const char N_EASY[] PROGMEM = "Easy", N_MED[] PROGMEM = "Medium", N_HARD[] PROGMEM = "Hard";
const Level LEVELS[3] = {
  {N_EASY, 3, 3, 0x2DC5},
  {N_MED, 4, 4, 0xFC60},
  {N_HARD, 5, 6, 0xE8E4},
};

// ---- State ----
enum Screen : uint8_t { MENU, PLAY, WON };
Screen screen = MENU;
int8_t tutorial;     // 0..2, or -1 for a level
uint8_t level, goal;
uint16_t taps, hints;

// ---------- Drawing ----------
int cellX(uint8_t j) { return boardX + (j % W) * cellPx; }
int cellY(uint8_t j) { return boardY + (j / W) * cellPx; }

void drawLantern(int x, int y, int c, bool on) {
  tft.fillRect(x, y, c, c, C_NIGHT);
  int bw = c * 56 / 100, bh = c * 56 / 100, bx = x + (c - bw) / 2, by = y + c * 24 / 100;
  if (on) tft.fillCircle(x + c / 2, by + bh / 2, c * 46 / 100, C_GLOW);
  tft.drawFastVLine(x + c / 2, y + c / 16, by - y - c / 16, C_DIM);                 // string
  tft.fillRect(bx + bw / 5, by - c / 14, bw * 3 / 5, c / 14 + 1, C_CAP);            // top cap
  tft.fillRect(bx + bw / 5, by + bh, bw * 3 / 5, c / 14 + 1, C_CAP);                // bottom cap
  tft.fillRoundRect(bx, by, bw, bh, bw / 3, on ? C_LIT : C_DARK);
  if (on) tft.fillRoundRect(bx + bw / 4, by + bh / 5, bw / 2, bh * 3 / 5, bw / 5, C_CORE);
  uint16_t rib = on ? C_RIB : C_DRIB;                                               // paper ribs
  tft.drawFastHLine(bx + 2, by + bh / 3, bw - 4, rib);
  tft.drawFastHLine(bx + 2, by + bh * 2 / 3, bw - 4, rib);
}

void drawCell(uint8_t j) { drawLantern(cellX(j), cellY(j), cellPx, (lit >> j) & 1); }

void smallButton(int x, int y, int w, const __FlashStringHelper *label) {
  tft.fillRoundRect(x, y, w, 28, 6, C_BTN);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(x + (w - strlen_P((const char *)label) * 12) / 2, y + 7);
  tft.print(label);
}

const int HINT_X = 156, HINT_Y = 6, MENU_X = 156, MENU_Y = 40, SBTN_W = 78;

void drawCounts() {
  tft.fillRect(8, 26, 146, 10, C_PANEL);
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(8, 27);
  tft.print(F("Taps "));
  tft.print(taps);
  tft.print(F("  Goal "));
  tft.print(goal);
  if (hints) { tft.print(F("  Hints ")); tft.print(hints); }
}

void drawPanel() {
  tft.fillRect(0, 0, SCREEN_W, 74, C_PANEL);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(8, 6);
  if (tutorial >= 0) { tft.print(F("Tutorial ")); tft.print(tutorial + 1); }
  else tft.print((const __FlashStringHelper *)LEVELS[level].name);
  drawCounts();
  const char *h1 = tutorial >= 0 ? TUTORIALS[tutorial].hint1 : HRa;
  const char *h2 = tutorial >= 0 ? TUTORIALS[tutorial].hint2 : HRb;
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(8, 44); tft.print((const __FlashStringHelper *)h1);
  tft.setCursor(8, 55); tft.print((const __FlashStringHelper *)h2);
  smallButton(HINT_X, HINT_Y, SBTN_W, F("HINT"));
  smallButton(MENU_X, MENU_Y, SBTN_W, F("MENU"));
}

// ---------- Menu ----------
const int TUT_Y = 136, TUT_W = 64, TUT_H = 40, LVL_X = 30, LVL_W = 180, LVL_H = 32, LVL_Y0 = 196, LVL_STEP = 40;
int tutX(uint8_t t) { return 18 + t * (TUT_W + 10); }

void centerText(const __FlashStringHelper *s, int y, uint8_t size, uint16_t col) {
  tft.setTextSize(size);
  tft.setTextColor(col);
  tft.setCursor((SCREEN_W - strlen_P((const char *)s) * 6 * size) / 2, y);
  tft.print(s);
}

void showMenu() {
  screen = MENU;
  tft.fillScreen(C_NIGHT);
  centerText(F("Lanterns"), 12, 3, C_CORE);
  for (uint8_t k = 0; k < 3; k++) drawLantern(48 + k * 50, 44, 46, k != 1);
  centerText(F("light them all"), 98, 2, C_DIM);
  tft.setTextSize(1);
  tft.setTextColor(C_DIM);
  tft.setCursor(18, TUT_Y - 12);
  tft.print(F("Tutorial"));
  for (uint8_t t = 0; t < 3; t++) {
    tft.fillRoundRect(tutX(t), TUT_Y, TUT_W, TUT_H, 6, C_PANEL);
    tft.setTextColor(C_TEXT);
    tft.setTextSize(2);
    tft.setCursor(tutX(t) + 26, TUT_Y + 13);
    tft.print(t + 1);
  }
  for (uint8_t l = 0; l < 3; l++) {
    int y = LVL_Y0 + l * LVL_STEP;
    tft.fillRoundRect(LVL_X, y, LVL_W, LVL_H, 8, LEVELS[l].color);
    tft.setTextColor(l == 0 ? 0x0000 : C_TEXT);
    tft.setTextSize(2);
    tft.setCursor(LVL_X + 12, y + 9);
    tft.print((const __FlashStringHelper *)LEVELS[l].name);
    tft.setTextSize(1);
    tft.setCursor(LVL_X + LVL_W - 40, y + 13);
    tft.print(LEVELS[l].size);
    tft.print('x');
    tft.print(LEVELS[l].size);
  }
}

// ---------- Game ----------
void setBoard(uint8_t size) {
  W = H = size;
  N = W * H;
  allMask = (N == 32) ? 0xFFFFFFFFUL : ((1UL << N) - 1);
  cellPx = min(232 / W, 72);
  boardX = (SCREEN_W - W * cellPx) / 2;
  boardY = 80 + (236 - H * cellPx) / 2;
}

void beginPuzzle() {
  taps = hints = 0;
  goal = popcount32(solveMin());
  screen = PLAY;
  tft.fillScreen(C_NIGHT);
  drawPanel();
  for (uint8_t j = 0; j < N; j++) drawCell(j);
}

void startTutorial(uint8_t t) {
  tutorial = t;
  setBoard(3);
  lit = allMask;
  for (uint8_t k = 0; k < TUTORIALS[t].nTaps; k++) lit ^= pattern(TUTORIALS[t].taps[k]);
  beginPuzzle();
}

void startLevel(uint8_t l) {
  tutorial = -1;
  level = l;
  setBoard(LEVELS[l].size);
  uint8_t want = LEVELS[l].taps;
  for (uint8_t tries = 0; tries < 50; tries++) {  // keep the minimum exactly at the level's target
    lit = allMask;
    uint32_t used = 0;
    for (uint8_t k = 0; k < want;) {
      uint8_t j = random(N);
      if ((used >> j) & 1) continue;
      used |= 1UL << j;
      lit ^= pattern(j);
      k++;
    }
    if (popcount32(solveMin()) == want) break;
  }
  beginPuzzle();
}

void showWin() {
  screen = WON;
  tft.fillRect(0, 0, SCREEN_W, 74, C_PANEL);
  centerText(F("All lit!"), 8, 3, C_CORE);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(1);
  tft.setCursor(8, 40);
  tft.print(taps);
  tft.print(taps == 1 ? F(" tap") : F(" taps"));
  tft.print(F(" (goal "));
  tft.print(goal);
  tft.print(')');
  if (hints) { tft.print(F(", ")); tft.print(hints); tft.print(F(" hints")); }
  tft.setTextColor(C_DIM);
  tft.setCursor(8, 56);
  tft.print(tutorial == 2 ? F("Tap for the menu") : F("Tap for the next one"));
}

void tapLantern(uint8_t j) {
  uint32_t p = pattern(j);
  lit ^= p;
  for (uint8_t k = 0; k < N; k++) if ((p >> k) & 1) drawCell(k);
  taps++;
  drawCounts();
  if (lit == allMask) showWin();
}

void showHint() {
  uint32_t sol = solveMin();
  if (!sol) return;
  // pick one lantern of a shortest solution, at random among them
  uint8_t n = popcount32(sol), pick = random(n), j = 0;
  for (j = 0; j < N; j++) if (((sol >> j) & 1) && pick-- == 0) break;
  hints++;
  drawCounts();
  int x = cellX(j), y = cellY(j);
  for (uint8_t k = 0; k < 3; k++) {
    tft.drawRoundRect(x + 1, y + 1, cellPx - 2, cellPx - 2, 6, C_HINT);
    tft.drawRoundRect(x + 2, y + 2, cellPx - 4, cellPx - 4, 5, C_HINT);
    delay(250);
    drawCell(j);
    delay(120);
  }
  tft.drawRoundRect(x + 1, y + 1, cellPx - 2, cellPx - 2, 6, C_HINT);  // leave it marked
}

void tapPlay(int x, int y) {
  if (inRect(x, y, MENU_X, MENU_Y, SBTN_W, 28)) { showMenu(); return; }
  if (inRect(x, y, HINT_X, HINT_Y, SBTN_W, 28)) { showHint(); return; }
  if (!inRect(x, y, boardX, boardY, W * cellPx, H * cellPx)) return;
  tapLantern((y - boardY) / cellPx * W + (x - boardX) / cellPx);
}

void tapMenu(int x, int y) {
  randomSeed(micros());  // the moment of the tap is random enough
  for (uint8_t t = 0; t < 3; t++)
    if (inRect(x, y, tutX(t), TUT_Y, TUT_W, TUT_H)) { startTutorial(t); return; }
  for (uint8_t l = 0; l < 3; l++)
    if (inRect(x, y, LVL_X, LVL_Y0 + l * LVL_STEP, LVL_W, LVL_H)) { startLevel(l); return; }
}

void setup() {
  Serial.begin(115200);
  screenBegin();
  showMenu();
}

void loop() {
  int x, y;
  bool down, up;
  if (pollTouch(x, y, down, up) && down) {
    if (screen == MENU) tapMenu(x, y);
    else if (screen == PLAY) tapPlay(x, y);
    else {  // WON: next tutorial, or a new puzzle at the same level
      if (tutorial >= 0 && tutorial < 2) startTutorial(tutorial + 1);
      else if (tutorial == 2) showMenu();
      else startLevel(level);
    }
  }
  delay(5);
}
