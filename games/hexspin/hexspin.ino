// Hex Spin: recreate the small reference picture. Tapping an inner tile turns
// its 6 neighbours one step clockwise. The outer ring is a margin: it can't be
// tapped (it lacks a full ring of neighbours) but its tiles move with taps
// next to it, so every tile on the board can be moved.
// Puzzles are made by turning random rings counter-clockwise from the
// solution, so the same number of clockwise taps always solves them.
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Colours ----
#define C_BG     0x10A2
#define C_PANEL  0x2124
#define C_TEXT   0xFFFF
#define C_DIM    0x9CD3
#define C_BTN    0x3A73
#define C_GOOD   0xFFE0
const uint16_t TILE[9] = {
  0x4A69,  // 0 slate
  0xE8E4,  // 1 red
  0xFC60,  // 2 orange
  0xFFE0,  // 3 yellow
  0x2DC5,  // 4 green
  0x2B7F,  // 5 blue
  0x891F,  // 6 purple
  0xFFFF,  // 7 white
  0xFB56,  // 8 pink
};

// ---- Board geometry (axial hex coordinates, pointy-top) ----
const uint8_t MAXR = 3, MAXCELLS = 37;
// neighbour directions in clockwise screen order: E, SE, SW, W, NW, NE
const int8_t DQ[6] = {1, 0, -1, -1, 0, 1}, DR[6] = {0, 1, 1, 0, -1, -1};
uint8_t R, nCells;
int8_t cq[MAXCELLS], cr[MAXCELLS];
int8_t idxTab[2 * MAXR + 1][2 * MAXR + 1];
float S;                 // tile radius in pixels
const int BX = 120, BY = 212;           // board centre
const int REFX = 42, REFY = 40;         // reference picture centre
float refS;

uint8_t dist(int q, int r) { return max(max(abs(q), abs(r)), abs(q + r)); }

int8_t cellAt(int q, int r) {
  if (abs(q) > MAXR || abs(r) > MAXR || dist(q, r) > R) return -1;
  return idxTab[q + MAXR][r + MAXR];
}

bool isPivot(uint8_t i) { return dist(cq[i], cr[i]) <= R - 1; }

void buildBoard(uint8_t radius) {
  R = radius;
  nCells = 0;
  memset(idxTab, -1, sizeof(idxTab));
  for (int q = -R; q <= R; q++)
    for (int r = max(-R, -q - R); r <= min((int)R, -q + R); r++) {
      idxTab[q + MAXR][r + MAXR] = nCells;
      cq[nCells] = q; cr[nCells] = r;
      nCells++;
    }
  S = R == 3 ? 19 : 26;
  refS = R == 3 ? 5.8 : 7.5;
}

int px(uint8_t i, float s, int ox) { return ox + s * 1.7320508 * (cq[i] + cr[i] / 2.0); }
int py(uint8_t i, float s, int oy) { return oy + s * 1.5 * cr[i]; }

// ---- Pictures ----
enum Design : uint8_t { TARGET, STRIPES, PINWHEEL, FLOWER, SNOW, DIAG, NUM_DESIGNS };

uint8_t designColor(uint8_t d, int q, int r) {
  uint8_t k = dist(q, r);
  bool axis = q == 0 || r == 0 || q + r == 0;
  switch (d) {
    case TARGET:  { const uint8_t c[] = {3, 1, 5, 4}; return c[k]; }
    case STRIPES: { const uint8_t c[] = {1, 2, 3, 4, 5, 6, 1}; return c[r + 3]; }
    case PINWHEEL: {
      if (k == 0) return 7;
      float a = atan2(r * 0.866, q + r / 2.0);
      const uint8_t c[] = {1, 3, 5};
      return c[(int)((a + PI) / (PI / 3)) % 6 % 3];
    }
    case FLOWER:  return k == 0 ? 3 : k == 1 ? 2 : (k == 2 && axis) ? 8 : 4;
    case SNOW:    return axis ? 7 : 5;
    case DIAG:    { const uint8_t c[] = {1, 3, 5}; return c[(q + 30) % 3]; }
  }
  return 0;
}

// ---- Puzzles ----
// Tutorials: a plain board with one or two coloured tiles to move around.
struct Tutorial {
  uint8_t nTiles; int8_t tiles[2][3];   // q, r, colour
  uint8_t nMoves; int8_t moves[3][2];   // scramble pivots, turned counter-clockwise
  const char *hint1, *hint2;
};
const char H1a[] PROGMEM = "Tap the middle tile:", H1b[] PROGMEM = "its ring turns clockwise";
const char H2a[] PROGMEM = "Edge tiles move too:", H2b[] PROGMEM = "tap a tile next to them";
const char H3a[] PROGMEM = "Two colours: move both", H3b[] PROGMEM = "Stuck? UNDO a move";
const char HRa[] PROGMEM = "Match the small picture", HRb[] PROGMEM = "Outer ring: not tappable";
// Each needs exactly nMoves taps (checked by brute force): tap the pivots in reverse.
const Tutorial TUTORIALS[3] = {
  {1, {{1, 0, 1}}, 1, {{0, 0}}, H1a, H1b},
  {1, {{2, 0, 1}}, 2, {{1, 0}, {1, -1}}, H2a, H2b},
  {2, {{-1, 0, 1}, {1, 0, 3}}, 3, {{-1, 1}, {-1, 0}, {0, 0}}, H3a, H3b},
};
const uint8_t RANDOM_MOVES[3] = {2, 3, 5};    // EASY, MEDIUM, HARD
const uint8_t RANDOM_RADIUS[3] = {2, 3, 3};   // EASY uses the small board
const char N_EASY[] PROGMEM = "Easy", N_MED[] PROGMEM = "Medium", N_HARD[] PROGMEM = "Hard";
const char *const LEVEL_NAMES[3] = {N_EASY, N_MED, N_HARD};

// ---- State ----
enum Screen : uint8_t { MENU, PLAY, WON };
Screen screen = MENU;
int8_t tutorial;          // 0..2, or -1 for a random puzzle
uint8_t level;            // random puzzle difficulty
uint8_t design, par;
uint8_t state[MAXCELLS], goal[MAXCELLS];
uint8_t hist[64], nHist;
uint16_t moves;

// Turn the 6 neighbours of pivot one step (cw: the tile in direction i moves to i+1).
void turn(uint8_t pivot, bool cw, uint8_t *st) {
  int8_t nb[6];
  for (uint8_t i = 0; i < 6; i++) nb[i] = cellAt(cq[pivot] + DQ[i], cr[pivot] + DR[i]);
  if (cw) {
    uint8_t t = st[nb[5]];
    for (uint8_t i = 5; i > 0; i--) st[nb[i]] = st[nb[i - 1]];
    st[nb[0]] = t;
  } else {
    uint8_t t = st[nb[0]];
    for (uint8_t i = 0; i < 5; i++) st[nb[i]] = st[nb[i + 1]];
    st[nb[5]] = t;
  }
}

uint8_t differing() {
  uint8_t n = 0;
  for (uint8_t i = 0; i < nCells; i++) n += state[i] != goal[i];
  return n;
}

// ---------- Drawing ----------
void fillHex(int x, int y, float s, uint16_t col) {
  int h = s * 0.8660254, v = s / 2, t = s;
  tft.fillRect(x - h, y - v, 2 * h + 1, 2 * v + 1, col);
  tft.fillTriangle(x - h, y - v, x + h, y - v, x, y - t, col);
  tft.fillTriangle(x - h, y + v, x + h, y + v, x, y + t, col);
}

void outlineHex(int x, int y, float s, uint16_t col) {
  int h = s * 0.8660254, v = s / 2, t = s;
  int vx[6] = {x, x + h, x + h, x, x - h, x - h}, vy[6] = {y - t, y - v, y + v, y + t, y + v, y - v};
  for (uint8_t i = 0; i < 6; i++) tft.drawLine(vx[i], vy[i], vx[(i + 1) % 6], vy[(i + 1) % 6], col);
}

void drawTile(uint8_t i) { fillHex(px(i, S, BX), py(i, S, BY), S - 1.5, TILE[state[i]]); }

void drawBoard() {
  for (uint8_t i = 0; i < nCells; i++) drawTile(i);
}

void drawReference() {
  tft.fillRoundRect(2, 2, 80, 76, 6, C_PANEL);
  for (uint8_t i = 0; i < nCells; i++)
    fillHex(px(i, refS, REFX), py(i, refS, REFY), refS - 0.6, TILE[goal[i]]);
}

void smallButton(int x, int y, int w, const __FlashStringHelper *label) {
  tft.fillRoundRect(x, y, w, 24, 5, C_BTN);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(x + (w - strlen_P((const char *)label) * 12) / 2, y + 5);
  tft.print(label);
}

const int UNDO_X = 88, MENU_X = 164, BTN_Y = 52, BTN_W = 72;

void drawMoves() {
  tft.fillRect(88, 24, 152, 9, C_BG);
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(88, 24);
  tft.print(F("Moves "));
  tft.print(moves);
  tft.print(F("   Goal "));
  tft.print(par);
}

void drawTopPanel() {
  tft.fillRect(84, 0, 156, 80, C_BG);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(88, 4);
  if (tutorial >= 0) { tft.print(F("Tutorial ")); tft.print(tutorial + 1); }
  else tft.print((const __FlashStringHelper *)LEVEL_NAMES[level]);
  drawMoves();
  const char *h1 = tutorial >= 0 ? TUTORIALS[tutorial].hint1 : HRa;
  const char *h2 = tutorial >= 0 ? TUTORIALS[tutorial].hint2 : HRb;
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(88, 34); tft.print((const __FlashStringHelper *)h1);
  tft.setCursor(88, 43); tft.print((const __FlashStringHelper *)h2);
  smallButton(UNDO_X, BTN_Y, BTN_W, F("UNDO"));
  smallButton(MENU_X, BTN_Y, BTN_W, F("MENU"));
}

// ---------- Menu ----------
const int TUT_Y = 140, TUT_W = 64, TUT_H = 40, LVL_X = 30, LVL_W = 180, LVL_H = 32, LVL_Y0 = 198, LVL_STEP = 40;
int tutX(uint8_t t) { return 18 + t * (TUT_W + 10); }

void showMenu() {
  screen = MENU;
  tft.fillScreen(C_BG);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(3);
  tft.setCursor((SCREEN_W - 8 * 18) / 2, 8);
  tft.print(F("Hex Spin"));
  // decorative flower of 7 hexes
  buildBoard(1);
  for (uint8_t i = 0; i < nCells; i++) {
    uint8_t k = dist(cq[i], cr[i]) == 0 ? 7 : 1 + i % 6;
    fillHex(px(i, 15, 120), py(i, 15, 76), 13.5, TILE[k]);
  }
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
  const uint16_t lc[3] = {0x2DC5, 0xFC60, 0xE8E4};
  for (uint8_t l = 0; l < 3; l++) {
    int y = LVL_Y0 + l * LVL_STEP;
    tft.fillRoundRect(LVL_X, y, LVL_W, LVL_H, 8, lc[l]);
    tft.setTextColor(l == 0 ? 0x0000 : C_TEXT);
    tft.setTextSize(2);
    const char *n = LEVEL_NAMES[l];
    tft.setCursor(LVL_X + (LVL_W - strlen_P(n) * 12) / 2, y + 9);
    tft.print((const __FlashStringHelper *)n);
  }
}

// ---------- Game ----------
void beginPuzzle() {
  moves = 0;
  nHist = 0;
  screen = PLAY;
  tft.fillScreen(C_BG);
  drawReference();
  drawTopPanel();
  drawBoard();
}

void startTutorial(uint8_t t) {
  tutorial = t;
  buildBoard(2);
  par = TUTORIALS[t].nMoves;
  memset(goal, 0, sizeof(goal));  // plain slate board
  for (uint8_t k = 0; k < TUTORIALS[t].nTiles; k++)
    goal[cellAt(TUTORIALS[t].tiles[k][0], TUTORIALS[t].tiles[k][1])] = TUTORIALS[t].tiles[k][2];
  memcpy(state, goal, sizeof(state));
  for (uint8_t m = 0; m < par; m++)
    turn(cellAt(TUTORIALS[t].moves[m][0], TUTORIALS[t].moves[m][1]), false, state);
  beginPuzzle();
}

void startRandom(uint8_t l) {
  tutorial = -1;
  level = l;
  buildBoard(RANDOM_RADIUS[l]);
  par = RANDOM_MOVES[l];
  uint8_t pivots[MAXCELLS], np = 0;
  for (uint8_t i = 0; i < nCells; i++) if (isPivot(i)) pivots[np++] = i;
  do {  // redo the rare scramble that barely changes the picture
    design = random(NUM_DESIGNS);
    for (uint8_t i = 0; i < nCells; i++) state[i] = goal[i] = designColor(design, cq[i], cr[i]);
    for (uint8_t m = 0; m < par; m++) turn(pivots[random(np)], false, state);
  } while (differing() < 4);
  beginPuzzle();
}

void showWin() {
  screen = WON;
  tft.fillRect(84, 0, 156, 80, C_BG);
  tft.setTextColor(C_GOOD);
  tft.setTextSize(2);
  tft.setCursor(88, 6);
  tft.print(F("Solved!"));
  tft.setTextColor(C_TEXT);
  tft.setCursor(88, 28);
  tft.print(moves);
  tft.print(moves == 1 ? F(" move") : F(" moves"));
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(88, 56);
  bool lastTut = tutorial == 2;
  tft.print(lastTut ? F("Tap for the menu") : F("Tap for the next one"));
}

// nearest tile centre to (x, y), or -1 if the tap is off the board
int8_t tileAt(int x, int y) {
  int8_t best = -1;
  long bestD = (long)(S * S);
  for (uint8_t i = 0; i < nCells; i++) {
    long dx = x - px(i, S, BX), dy = y - py(i, S, BY);
    long d = dx * dx + dy * dy;
    if (d < bestD) { bestD = d; best = i; }
  }
  return best;
}

void redrawRing(uint8_t pivot) {
  for (uint8_t i = 0; i < 6; i++) drawTile(cellAt(cq[pivot] + DQ[i], cr[pivot] + DR[i]));
}

void tapPlay(int x, int y) {
  if (inRect(x, y, MENU_X, BTN_Y, BTN_W, 24)) { showMenu(); return; }
  if (inRect(x, y, UNDO_X, BTN_Y, BTN_W, 24)) {
    if (!nHist) return;
    uint8_t p = hist[--nHist];
    turn(p, false, state);
    moves--;
    redrawRing(p);
    drawMoves();
    return;
  }
  int8_t t = tileAt(x, y);
  if (t < 0) return;
  int cx = px(t, S, BX), cy = py(t, S, BY);
  if (!isPivot(t)) {  // margin tile: show it can't turn
    outlineHex(cx, cy, S - 2, C_BG);
    delay(120);
    drawTile(t);
    return;
  }
  outlineHex(cx, cy, S - 2, C_TEXT);  // flash the tapped tile
  turn(t, true, state);
  redrawRing(t);
  if (nHist == sizeof(hist)) { memmove(hist, hist + 1, sizeof(hist) - 1); nHist--; }
  hist[nHist++] = t;
  moves++;
  drawMoves();
  delay(60);
  drawTile(t);
  if (differing() == 0) showWin();
}

void tapMenu(int x, int y) {
  randomSeed(micros());  // the moment of the tap is random enough
  for (uint8_t t = 0; t < 3; t++)
    if (inRect(x, y, tutX(t), TUT_Y, TUT_W, TUT_H)) { startTutorial(t); return; }
  for (uint8_t l = 0; l < 3; l++)
    if (inRect(x, y, LVL_X, LVL_Y0 + l * LVL_STEP, LVL_W, LVL_H)) { startRandom(l); return; }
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
    else {  // WON: next tutorial, or a new puzzle of the same level
      if (tutorial >= 0 && tutorial < 2) startTutorial(tutorial + 1);
      else if (tutorial == 2) showMenu();
      else startRandom(level);
    }
  }
  delay(5);
}
