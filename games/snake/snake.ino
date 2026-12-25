// Snake: steer with the arrow pad, eat apples, grow, don't bite yourself.
// EASY is slow and the edges wrap around; MEDIUM and HARD have solid walls.
#include <EEPROM.h>
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Colours ----
#define C_BG      0x10A2
#define C_HUD     0x2124
#define C_TEXT    0xFFFF
#define C_DIM     0x9CD3
#define C_BTN     0x3A73
#define C_FIELD   0x2B05
#define C_FIELD2  0x2AC4   // checker tone
#define C_SNAKE   0x9F26
#define C_HEAD    0x4E05
#define C_APPLE   0xE8E4
#define C_LEAF    0x2DC5
#define C_WALL    0xC618
#define C_WRAP    0x5AEB

// ---- Levels ----
struct Level { const char *name; uint16_t stepMs; bool walls; uint16_t color; };
const char N_EASY[] PROGMEM = "EASY", N_MED[] PROGMEM = "MEDIUM", N_HARD[] PROGMEM = "HARD";
const Level LEVELS[3] = {
  {N_EASY, 220, false, 0x2DC5},
  {N_MED, 160, true, 0xFC60},
  {N_HARD, 110, true, 0xE8E4},
};

// ---- Field ----
const uint8_t COLS = 19, ROWS = 17, CELL = 12;
const int FX = 6, FY = 30;                 // field origin
const uint16_t NCELLS = COLS * ROWS;
const uint16_t MAXLEN = 256;               // ring buffer of body cells
const int8_t DX[4] = {0, 1, 0, -1}, DY[4] = {-1, 0, 1, 0};  // up, right, down, left

// ---- Controls (arrow pad under the field) ----
const int PAD_Y = 242;
struct Btn { int x, y, w, h; };
const Btn BTN_UP = {80, PAD_Y, 80, 36}, BTN_DOWN = {80, PAD_Y + 40, 80, 36};
const Btn BTN_LEFT = {4, PAD_Y, 72, 76}, BTN_RIGHT = {164, PAD_Y, 72, 76};
const int MENUB_X = 184, MENUB_Y = 3, MENUB_W = 52, MENUB_H = 20;
const int LVL_X = 30, LVL_W = 180, LVL_H = 36, LVL_Y0 = 190, LVL_STEP = 44;

// ---- State ----
enum Screen : uint8_t { MENU, READY, PLAY, OVER };
Screen screen = MENU;
uint8_t level;
uint16_t body[MAXLEN];
uint16_t head, len;          // ring index of the head, current length
uint8_t occ[(NCELLS + 7) / 8];
uint8_t dir;
uint8_t queue[2], queued;    // buffered turns, so quick double turns work
uint16_t apple, score;
unsigned long nextStep, overSince;

bool occupied(uint16_t i) { return (occ[i >> 3] >> (i & 7)) & 1; }
void setOcc(uint16_t i, bool v) { if (v) occ[i >> 3] |= 1 << (i & 7); else occ[i >> 3] &= ~(1 << (i & 7)); }

// ---------- Best scores in EEPROM ----------
const uint8_t EE_MAGIC = 0x5A;
uint8_t best(uint8_t l) { return EEPROM.read(0) == EE_MAGIC ? EEPROM.read(1 + l) : 0; }
void saveBest(uint8_t l, uint8_t v) {
  if (EEPROM.read(0) != EE_MAGIC) { EEPROM.write(0, EE_MAGIC); for (uint8_t i = 0; i < 3; i++) EEPROM.write(1 + i, 0); }
  EEPROM.write(1 + l, v);
}

// ---------- Drawing ----------
int cellX(uint16_t i) { return FX + (i % COLS) * CELL; }
int cellY(uint16_t i) { return FY + (i / COLS) * CELL; }

void drawGround(uint16_t i) {
  tft.fillRect(cellX(i), cellY(i), CELL, CELL, ((i % COLS + i / COLS) & 1) ? C_FIELD2 : C_FIELD);
}

void drawBody(uint16_t i) {
  drawGround(i);
  tft.fillRoundRect(cellX(i) + 1, cellY(i) + 1, CELL - 2, CELL - 2, 3, C_SNAKE);
}

void drawHead(uint16_t i) {
  int x = cellX(i), y = cellY(i);
  drawGround(i);
  tft.fillRoundRect(x, y, CELL, CELL, 4, C_HEAD);
  // two eyes, looking where the snake goes
  int cx = x + CELL / 2 + DX[dir] * 2, cy = y + CELL / 2 + DY[dir] * 2;
  int ox = DY[dir] != 0 ? 3 : 0, oy = DX[dir] != 0 ? 3 : 0;
  tft.fillRect(cx - ox - 1, cy - oy - 1, 2, 2, C_TEXT);
  tft.fillRect(cx + ox - 1, cy + oy - 1, 2, 2, C_TEXT);
}

void drawApple(uint16_t i) {
  int x = cellX(i), y = cellY(i);
  drawGround(i);
  tft.fillCircle(x + CELL / 2, y + CELL / 2 + 1, 4, C_APPLE);
  tft.drawLine(x + CELL / 2, y + 3, x + CELL / 2 + 2, y + 1, C_LEAF);
}

void drawField() {
  for (uint16_t i = 0; i < NCELLS; i++) drawGround(i);
  int x = FX - 2, y = FY - 2, w = COLS * CELL + 4, h = ROWS * CELL + 4;
  if (LEVELS[level].walls) {
    tft.drawRect(x, y, w, h, C_WALL);
    tft.drawRect(x + 1, y + 1, w - 2, h - 2, C_WALL);
  } else {  // dashed edge: the snake passes through
    for (int k = 0; k < w; k += 8) { tft.drawFastHLine(x + k, y, 4, C_WRAP); tft.drawFastHLine(x + k, y + h - 1, 4, C_WRAP); }
    for (int k = 0; k < h; k += 8) { tft.drawFastVLine(x, y + k, 4, C_WRAP); tft.drawFastVLine(x + w - 1, y + k, 4, C_WRAP); }
  }
}

void drawArrowButton(const Btn &b, uint8_t d) {
  tft.fillRoundRect(b.x, b.y, b.w, b.h, 8, C_BTN);
  int cx = b.x + b.w / 2, cy = b.y + b.h / 2, s = 11;
  switch (d) {
    case 0: tft.fillTriangle(cx, cy - s, cx - s, cy + s / 2, cx + s, cy + s / 2, C_TEXT); break;
    case 1: tft.fillTriangle(cx + s, cy, cx - s / 2, cy - s, cx - s / 2, cy + s, C_TEXT); break;
    case 2: tft.fillTriangle(cx, cy + s, cx - s, cy - s / 2, cx + s, cy - s / 2, C_TEXT); break;
    case 3: tft.fillTriangle(cx - s, cy, cx + s / 2, cy - s, cx + s / 2, cy + s, C_TEXT); break;
  }
}

void drawScore() {
  tft.fillRect(0, 0, 180, 26, C_HUD);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(6, 6);
  tft.print(score);
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(70, 10);
  tft.print(F("best "));
  tft.print(best(level));
}

void centerText(const __FlashStringHelper *s, int y, uint8_t size, uint16_t col) {
  tft.setTextSize(size);
  tft.setTextColor(col);
  tft.setCursor((SCREEN_W - strlen_P((const char *)s) * 6 * size) / 2, y);
  tft.print(s);
}

void showMenu() {
  screen = MENU;
  tft.fillScreen(C_BG);
  centerText(F("Snake"), 14, 4, C_SNAKE);
  // a little snake heading for an apple
  for (uint8_t k = 0; k < 7; k++)
    tft.fillRoundRect(40 + k * 18, 84 + (k % 2) * 6, 17, 17, 5, k == 6 ? C_HEAD : C_SNAKE);
  tft.fillRect(40 + 6 * 18 + 11, 84 + 3, 3, 3, C_TEXT);
  tft.fillRect(40 + 6 * 18 + 11, 84 + 10, 3, 3, C_TEXT);
  tft.fillCircle(186, 92, 8, C_APPLE);
  tft.drawLine(186, 84, 190, 80, C_LEAF);
  centerText(F("eat, grow, don't bite"), 130, 1, C_DIM);
  centerText(F("EASY: edges wrap around"), 146, 1, C_DIM);
  for (uint8_t l = 0; l < 3; l++) {
    int y = LVL_Y0 + l * LVL_STEP;
    tft.fillRoundRect(LVL_X, y, LVL_W, LVL_H, 8, LEVELS[l].color);
    tft.setTextColor(l == 0 ? 0x0000 : C_TEXT);
    tft.setTextSize(2);
    tft.setCursor(LVL_X + 12, y + 11);
    tft.print((const __FlashStringHelper *)LEVELS[l].name);
    tft.setTextSize(1);
    tft.setCursor(LVL_X + LVL_W - 50, y + 15);
    tft.print(F("best "));
    tft.print(best(l));
  }
}

// ---------- Game ----------
void placeApple() {
  if (len >= NCELLS) return;
  do apple = random(NCELLS); while (occupied(apple));
  drawApple(apple);
}

void startGame(uint8_t l) {
  level = l;
  randomSeed(micros());  // the moment of the tap is random enough
  memset(occ, 0, sizeof(occ));
  len = 3;
  head = 2;
  dir = 1;  // right
  uint16_t start = (ROWS / 2) * COLS + 4;
  for (uint8_t k = 0; k < 3; k++) { body[k] = start + k; setOcc(start + k, true); }
  score = 0;
  queued = 0;
  tft.fillScreen(C_BG);
  tft.fillRect(0, 0, SCREEN_W, 26, C_HUD);
  tft.fillRoundRect(MENUB_X, MENUB_Y, MENUB_W, MENUB_H, 4, C_BTN);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(1);
  tft.setCursor(MENUB_X + 14, MENUB_Y + 7);
  tft.print(F("MENU"));
  drawScore();
  drawField();
  drawBody(body[0]); drawBody(body[1]); drawHead(body[2]);
  placeApple();
  drawArrowButton(BTN_UP, 0); drawArrowButton(BTN_RIGHT, 1);
  drawArrowButton(BTN_DOWN, 2); drawArrowButton(BTN_LEFT, 3);
  centerText(F("Tap an arrow to start"), FY + 40, 1, C_TEXT);
  screen = READY;
}

void endGame() {
  screen = OVER;
  overSince = millis();
  uint8_t s = min(score, (uint16_t)255);
  uint8_t prev = best(level);
  bool record = s > prev;
  if (record) saveBest(level, s);
  tft.fillRoundRect(30, 60, 180, 140, 12, C_HUD);
  tft.drawRoundRect(30, 60, 180, 140, 12, LEVELS[level].color);
  centerText(F("Game over"), 74, 3, C_TEXT);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(54, 112); tft.print(F("Apples: ")); tft.print(score);
  tft.setCursor(54, 136); tft.print(F("Best:   ")); tft.print(record ? s : prev);
  if (record) centerText(F("New best!"), 162, 2, 0xFFE0);
  centerText(F("tap to continue"), 186, 1, C_DIM);
}

void step() {
  if (queued) {  // take the next buffered turn, ignoring reversals
    uint8_t d = queue[0];
    queue[0] = queue[1];
    queued--;
    if (d != (dir + 2) % 4) dir = d;
  }
  uint16_t h = body[head];
  int nx = h % COLS + DX[dir], ny = h / COLS + DY[dir];
  if (nx < 0 || nx >= COLS || ny < 0 || ny >= ROWS) {
    if (LEVELS[level].walls) { endGame(); return; }
    nx = (nx + COLS) % COLS;
    ny = (ny + ROWS) % ROWS;
  }
  uint16_t ni = ny * COLS + nx;
  bool eating = ni == apple && len < MAXLEN - 1;
  if (!eating) {  // move the tail first, so following it closely is allowed
    uint16_t tail = body[(head + MAXLEN - len + 1) % MAXLEN];
    setOcc(tail, false);
    drawGround(tail);
  }
  if (occupied(ni)) { endGame(); return; }
  drawBody(h);
  head = (head + 1) % MAXLEN;
  body[head] = ni;
  setOcc(ni, true);
  if (eating) len++;
  drawHead(ni);
  if (eating) { score++; drawScore(); placeApple(); }
}

void pressArrow(int x, int y) {
  uint8_t d = 255;
  if (inRect(x, y, BTN_UP.x, BTN_UP.y, BTN_UP.w, BTN_UP.h)) d = 0;
  else if (inRect(x, y, BTN_RIGHT.x, BTN_RIGHT.y, BTN_RIGHT.w, BTN_RIGHT.h)) d = 1;
  else if (inRect(x, y, BTN_DOWN.x, BTN_DOWN.y, BTN_DOWN.w, BTN_DOWN.h)) d = 2;
  else if (inRect(x, y, BTN_LEFT.x, BTN_LEFT.y, BTN_LEFT.w, BTN_LEFT.h)) d = 3;
  if (d == 255) return;
  if (screen == READY) {
    if (d == 3) return;  // can't start by reversing into the body
    drawField();  // repaint the ground under the start hint
    for (uint8_t k = 0; k < 2; k++) drawBody(body[k]);
    dir = d;
    drawHead(body[head]);
    drawApple(apple);
    screen = PLAY;
    nextStep = millis();
    return;
  }
  if (queued < 2) queue[queued++] = d;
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
    if (screen == MENU) {
      for (uint8_t l = 0; l < 3; l++)
        if (inRect(x, y, LVL_X, LVL_Y0 + l * LVL_STEP, LVL_W, LVL_H)) { startGame(l); break; }
    } else if (screen == OVER) {
      if (millis() - overSince > 1000) showMenu();
    } else if (inRect(x, y, MENUB_X, MENUB_Y, MENUB_W, MENUB_H)) {
      showMenu();
    } else {
      pressArrow(x, y);
    }
  }
  if (screen == PLAY && millis() >= nextStep) {
    nextStep += LEVELS[level].stepMs;
    step();
  }
  delay(2);
}
