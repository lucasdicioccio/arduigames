// Memory: flip two cards at a time and find all the matching pairs.
#include <EEPROM.h>
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Colours ----
#define C_BG      0x1926   // table
#define C_HUD     0x10C4
#define C_TEXT    0xFFFF
#define C_DIM     0x9CD3
#define C_BACK    0x2B5A   // card back
#define C_BACK2   0x5D1F   // card back pattern
#define C_FACE    0xFFDE   // card face (cream)
#define C_MATCH   0x2E86   // border of found pairs
#define C_BTN     0x3A73

// ---- Levels ----
struct Level { const char *name; uint8_t cols, rows; uint16_t color; };
const char N_EASY[] PROGMEM = "EASY", N_MED[] PROGMEM = "MEDIUM", N_HARD[] PROGMEM = "HARD";
const Level LEVELS[3] = {
  {N_EASY, 3, 4, 0x2DC5},   // 6 pairs
  {N_MED, 4, 5, 0xFC60},    // 10 pairs
  {N_HARD, 6, 6, 0xE8E4},   // 18 pairs: also uses the colour variants
};
// 10 shapes; ids 10-19 are the same shapes in other colours (HARD only)
const uint8_t MAX_CARDS = 36, NUM_SHAPES = 10, NUM_ICONS = 20;
const unsigned long PEEK_MS = 900;   // how long a mismatched pair stays visible

// ---- Layout ----
const int HUD_H = 28, GAP = 6, AREA_X = 4, AREA_Y = 32, AREA_W = 232, AREA_H = 284;
const int MENUB_X = 184, MENUB_Y = 4, MENUB_W = 52, MENUB_H = 20;
const int BTN_X = 30, BTN_W = 180, BTN_H = 36, BTN_Y0 = 190, BTN_STEP = 44;

// ---- State ----
enum Screen : uint8_t { MENU, PLAY, OVER };
enum CardState : uint8_t { DOWN, UP, FOUND };
Screen screen = MENU;
uint8_t level, nCards, cols, rows, cardW, cardH;
uint8_t icon[MAX_CARDS];
CardState cs[MAX_CARDS];
int8_t first = -1, second = -1;     // face-up cards of the current try
unsigned long hideAt;               // when a mismatched pair flips back (0 = none)
uint8_t pairsFound;
uint16_t tries;
unsigned long startMs, overSince;

// ---------- Best scores (fewest tries) in EEPROM ----------
const uint8_t EE_MAGIC = 0xD9;
uint16_t best(uint8_t l) {
  if (EEPROM.read(0) != EE_MAGIC) return 0xFFFF;
  uint16_t v; EEPROM.get(1 + 2 * l, v); return v;
}
void saveBest(uint8_t l, uint16_t v) {
  if (EEPROM.read(0) != EE_MAGIC) {
    EEPROM.write(0, EE_MAGIC);
    for (uint8_t i = 0; i < 3; i++) EEPROM.put(1 + 2 * i, (uint16_t)0xFFFF);
  }
  EEPROM.put(1 + 2 * l, v);
}

// ---------- Pictures ----------
// Each icon is drawn centred on (cx, cy) inside a box of half-size s.
void star(int cx, int cy, float r, uint16_t col) {
  int px[10], py[10];
  for (uint8_t i = 0; i < 10; i++) {
    float a = -PI / 2 + i * PI / 5, rr = (i % 2) ? r * 0.42 : r;
    px[i] = cx + rr * cos(a); py[i] = cy + rr * sin(a);
  }
  for (uint8_t i = 0; i < 10; i++) tft.fillTriangle(cx, cy, px[i], py[i], px[(i + 1) % 10], py[(i + 1) % 10], col);
}

void drawIcon(uint8_t id, int cx, int cy, float s) {
  bool alt = id >= NUM_SHAPES;  // colour variant of the same shape
  switch (id % NUM_SHAPES) {
    case 0: {  // heart
      uint16_t c = alt ? 0x901F : 0xE8E4;          // red / purple
      tft.fillCircle(cx - s * 0.46, cy - s * 0.3, s * 0.5, c);
      tft.fillCircle(cx + s * 0.46, cy - s * 0.3, s * 0.5, c);
      tft.fillTriangle(cx - s * 0.94, cy - s * 0.15, cx + s * 0.94, cy - s * 0.15, cx, cy + s * 0.9, c);
      break;
    }
    case 1: star(cx, cy + s * 0.08, s, alt ? 0x07FF : 0xFE60); break;  // yellow / cyan
    case 2: {  // sun
      uint16_t c = alt ? 0xF800 : 0xFC60;          // orange / red rays
      for (uint8_t i = 0; i < 8; i++) {
        float a = i * PI / 4;
        int x0 = cx + s * 0.62 * cos(a), y0 = cy + s * 0.62 * sin(a);
        int x1 = cx + s * cos(a), y1 = cy + s * sin(a);
        tft.drawLine(x0, y0, x1, y1, c);
        tft.drawLine(x0 + 1, y0, x1 + 1, y1, c);
        tft.drawLine(x0, y0 + 1, x1, y1 + 1, c);
      }
      tft.fillCircle(cx, cy, s * 0.52, alt ? 0xFC60 : 0xFE60);
      break;
    }
    case 3:  // moon
      tft.fillCircle(cx - s * 0.1, cy, s * 0.82, alt ? 0x9E7F : 0xFF0C);  // pale yellow / pale blue
      tft.fillCircle(cx + s * 0.32, cy - s * 0.22, s * 0.7, C_FACE);
      break;
    case 4:  // tree
      tft.fillRect(cx - s * 0.14, cy + s * 0.5, s * 0.28 + 1, s * 0.45, 0x8A22);
      tft.fillTriangle(cx, cy - s * 0.45, cx - s * 0.85, cy + s * 0.55, cx + s * 0.85, cy + s * 0.55, alt ? 0x0A69 : 0x1C82);  // green / teal
      tft.fillTriangle(cx, cy - s, cx - s * 0.62, cy - s * 0.05, cx + s * 0.62, cy - s * 0.05, alt ? 0x13B0 : 0x2D45);
      break;
    case 5:  // house
      tft.fillRect(cx - s * 0.7, cy - s * 0.1, s * 1.4, s, 0xEDCD);
      tft.fillTriangle(cx - s * 0.92, cy - s * 0.08, cx + s * 0.92, cy - s * 0.08, cx, cy - s, alt ? 0x2B7F : 0xC104);  // red / blue roof
      tft.fillRect(cx - s * 0.15, cy + s * 0.4, s * 0.3 + 1, s * 0.5, 0x8A22);
      tft.fillRect(cx + s * 0.3, cy + s * 0.1, s * 0.25 + 1, s * 0.25 + 1, 0x5D1F);
      break;
    case 6:  // fish
      tft.fillTriangle(cx + s * 0.3, cy, cx + s, cy - s * 0.5, cx + s, cy + s * 0.5, alt ? 0xC300 : 0x033F);  // blue fish / goldfish
      tft.fillCircle(cx - s * 0.12, cy, s * 0.58, alt ? 0xFC60 : 0x2B9F);
      tft.fillCircle(cx - s * 0.38, cy - s * 0.15, s * 0.14 + 1, 0xFFFF);
      tft.fillCircle(cx - s * 0.38, cy - s * 0.15, s * 0.06 + 1, 0x0000);
      break;
    case 7:  // flower
      for (uint8_t i = 0; i < 5; i++) {
        float a = -PI / 2 + i * 2 * PI / 5;
        tft.fillCircle(cx + s * 0.52 * cos(a), cy + s * 0.52 * sin(a), s * 0.38, alt ? 0x5D1F : 0xF8F9);  // pink / blue petals
      }
      tft.fillCircle(cx, cy, s * 0.3, 0xFE60);
      break;
    case 8: {  // mushroom
      int capY = cy - s * 0.05;
      tft.fillCircle(cx, capY, s * 0.88, alt ? 0xCBE0 : 0xE8E4);  // red / golden cap
      tft.fillRect(cx - s - 1, capY, 2 * s + 3, s + 2, C_FACE);   // keep the top half
      tft.fillRoundRect(cx - s * 0.3, capY, s * 0.6 + 1, s * 0.9, 3, 0xDEB6);
      tft.fillCircle(cx - s * 0.4, capY - s * 0.38, s * 0.14 + 1, 0xFFFF);
      tft.fillCircle(cx + s * 0.25, capY - s * 0.55, s * 0.12 + 1, 0xFFFF);
      tft.fillCircle(cx + s * 0.52, capY - s * 0.2, s * 0.1 + 1, 0xFFFF);
      break;
    }
    case 9: {  // cherries
      int tx = cx + s * 0.15, ty = cy - s * 0.85;
      int ax = cx - s * 0.42, ay = cy + s * 0.42, bx = cx + s * 0.45, by = cy + s * 0.5;
      for (int8_t d = 0; d <= 1; d++) {
        tft.drawLine(ax + d, ay, tx + d, ty, 0x2D45);
        tft.drawLine(bx + d, by, tx + d, ty, 0x2D45);
      }
      tft.fillTriangle(tx, ty, tx + s * 0.6, ty - s * 0.1, tx + s * 0.25, ty + s * 0.3, 0x2D45);
      uint16_t fruit = alt ? 0x780F : 0xD8A3;  // cherries / plums
      tft.fillCircle(ax, ay, s * 0.36, fruit);
      tft.fillCircle(bx, by, s * 0.36, fruit);
      break;
    }
  }
}

// ---------- Cards ----------
int cardX(uint8_t i) { return AREA_X + (i % cols) * (cardW + GAP); }
int cardY(uint8_t i) { return AREA_Y + (i / cols) * (cardH + GAP); }

void drawBack(int x, int y, int w, int h) {
  tft.fillRoundRect(x, y, w, h, 6, C_BACK);
  tft.drawRoundRect(x + 3, y + 3, w - 6, h - 6, 4, C_BACK2);
  int cx = x + w / 2, cy = y + h / 2, d = min(w, h) / 5;
  tft.fillTriangle(cx - d, cy, cx, cy - d, cx + d, cy, C_BACK2);
  tft.fillTriangle(cx - d, cy, cx, cy + d, cx + d, cy, C_BACK2);
}

void drawFace(uint8_t i) {
  int x = cardX(i), y = cardY(i);
  tft.fillRoundRect(x, y, cardW, cardH, 6, C_FACE);
  if (cs[i] == FOUND) {
    tft.drawRoundRect(x, y, cardW, cardH, 6, C_MATCH);
    tft.drawRoundRect(x + 1, y + 1, cardW - 2, cardH - 2, 5, C_MATCH);
  }
  uint8_t m = min(cardW, cardH);
  drawIcon(icon[i], x + cardW / 2, y + cardH / 2, m / 2 - (m < 40 ? 3 : 7));
}

void drawCard(uint8_t i) {
  if (cs[i] == DOWN) drawBack(cardX(i), cardY(i), cardW, cardH);
  else drawFace(i);
}

// Flip animation: the card narrows to a sliver showing its old side, then
// widens showing its new side. cs[i] already holds the new state. Only the
// strips beside the shrinking card are cleared, to keep flicker down.
void flipFrame(int x, int y, int w, uint16_t col) {
  int side = (cardW - w) / 2;
  tft.fillRect(x, y, side, cardH, C_BG);
  tft.fillRect(x + side + w, y, cardW - side - w, cardH, C_BG);
  tft.fillRoundRect(x + side, y, w, cardH, 4, col);
  delay(18);
}

void flip(uint8_t i) {
  int x = cardX(i), y = cardY(i);
  uint16_t oldCol = cs[i] == DOWN ? C_FACE : C_BACK, newCol = cs[i] == DOWN ? C_BACK : C_FACE;
  for (uint8_t k = 1; k <= 3; k++) flipFrame(x, y, cardW * (4 - k) / 4, oldCol);
  tft.fillRect(x, y, cardW, cardH, C_BG);
  for (uint8_t k = 1; k <= 2; k++) flipFrame(x, y, cardW * k / 3, newCol);
  tft.fillRect(x, y, cardW, cardH, C_BG);
  drawCard(i);
}

// ---------- Screens ----------
void centerText(const __FlashStringHelper *s, int y, uint8_t size, uint16_t col) {
  tft.setTextSize(size);
  tft.setTextColor(col);
  tft.setCursor((SCREEN_W - strlen_P((const char *)s) * 6 * size) / 2, y);
  tft.print(s);
}

void printMinSec(unsigned long secs) {
  tft.print(secs / 60);
  tft.print(':');
  if (secs % 60 < 10) tft.print('0');
  tft.print(secs % 60);
}

void showMenu() {
  screen = MENU;
  tft.fillScreen(C_BG);
  centerText(F("Memory"), 14, 4, C_TEXT);
  // a fanned hand of cards: two backs and two faces that match
  cardW = 44; cardH = 60; cols = 4;
  const int xs[4] = {30, 76, 122, 168};
  for (uint8_t k = 0; k < 4; k++) {
    if (k == 0 || k == 3) drawBack(xs[k], 70, cardW, cardH);
    else {
      tft.fillRoundRect(xs[k], 70, cardW, cardH, 6, C_FACE);
      tft.drawRoundRect(xs[k], 70, cardW, cardH, 6, C_MATCH);
      drawIcon(0, xs[k] + cardW / 2, 100, 15);
    }
  }
  centerText(F("find the pairs"), 146, 2, C_DIM);
  for (uint8_t l = 0; l < 3; l++) {
    int y = BTN_Y0 + l * BTN_STEP;
    tft.fillRoundRect(BTN_X, y, BTN_W, BTN_H, 8, LEVELS[l].color);
    tft.setTextColor(l == 0 ? 0x0000 : C_TEXT);
    tft.setTextSize(2);
    tft.setCursor(BTN_X + 12, y + 11);
    tft.print((const __FlashStringHelper *)LEVELS[l].name);
    tft.setTextSize(1);
    tft.setCursor(BTN_X + BTN_W - 60, y + 15);
    tft.print(LEVELS[l].cols * LEVELS[l].rows / 2);
    tft.print(F(" pairs"));
  }
}

void drawHud() {
  tft.fillRect(0, 0, 180, HUD_H, C_HUD);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(6, 7);
  tft.print(pairsFound);
  tft.print('/');
  tft.print(nCards / 2);
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(80, 11);
  tft.print(F("tries "));
  tft.print(tries);
}

void startGame(uint8_t l) {
  level = l;
  randomSeed(micros());  // the moment of the tap is random enough
  cols = LEVELS[l].cols; rows = LEVELS[l].rows;
  nCards = cols * rows;
  cardW = (AREA_W - (cols - 1) * GAP) / cols;
  cardH = (AREA_H - (rows - 1) * GAP) / rows;
  // pick nCards/2 different pictures, two of each, then shuffle
  uint8_t pics[NUM_ICONS], pool = l == 2 ? NUM_ICONS : NUM_SHAPES;
  for (uint8_t i = 0; i < pool; i++) pics[i] = i;
  for (uint8_t i = pool - 1; i > 0; i--) { uint8_t j = random(i + 1); uint8_t t = pics[i]; pics[i] = pics[j]; pics[j] = t; }
  for (uint8_t i = 0; i < nCards; i++) { icon[i] = pics[i / 2]; cs[i] = DOWN; }
  for (uint8_t i = nCards - 1; i > 0; i--) { uint8_t j = random(i + 1); uint8_t t = icon[i]; icon[i] = icon[j]; icon[j] = t; }
  first = second = -1;
  hideAt = 0;
  pairsFound = 0;
  tries = 0;
  screen = PLAY;
  tft.fillScreen(C_BG);
  tft.fillRect(0, 0, SCREEN_W, HUD_H, C_HUD);
  tft.fillRoundRect(MENUB_X, MENUB_Y, MENUB_W, MENUB_H, 4, C_BTN);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(1);
  tft.setCursor(MENUB_X + 14, MENUB_Y + 7);
  tft.print(F("MENU"));
  drawHud();
  for (uint8_t i = 0; i < nCards; i++) drawCard(i);
  startMs = millis();
}

void endGame() {
  screen = OVER;
  overSince = millis();
  uint16_t prev = best(level);
  bool record = tries < prev;
  if (record) saveBest(level, tries);
  delay(500);  // let the last pair be seen
  tft.fillRoundRect(20, 80, 200, 170, 12, C_HUD);
  tft.drawRoundRect(20, 80, 200, 170, 12, C_MATCH);
  centerText(F("Well done!"), 96, 3, 0xFE60);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(44, 136); tft.print(F("Tries: ")); tft.print(tries);
  tft.setCursor(44, 160); tft.print(F("Time:  ")); printMinSec((overSince - startMs) / 1000);
  tft.setCursor(44, 184); tft.print(F("Best:  ")); tft.print(record ? tries : prev);
  if (record) centerText(F("New best!"), 210, 2, 0xFE60);
  centerText(F("tap to continue"), 234, 1, C_DIM);
}

// ---------- Play ----------
void hideMismatch() {
  cs[first] = DOWN; cs[second] = DOWN;
  flip(first); flip(second);
  first = second = -1;
  hideAt = 0;
}

void tapPlay(int x, int y) {
  if (inRect(x, y, MENUB_X, MENUB_Y, MENUB_W, MENUB_H)) { showMenu(); return; }
  int8_t hit = -1;
  for (uint8_t i = 0; i < nCards; i++)
    if (inRect(x, y, cardX(i), cardY(i), cardW, cardH)) { hit = i; break; }
  if (hit < 0) return;
  if (hideAt) {  // a mismatched pair is still showing: tapping moves on at once
    bool tappedShown = hit == first || hit == second;
    hideMismatch();
    if (tappedShown) return;
  }
  if (cs[hit] != DOWN) return;
  cs[hit] = UP;
  flip(hit);
  if (first < 0) { first = hit; return; }
  second = hit;
  tries++;
  if (icon[first] == icon[second]) {
    cs[first] = cs[second] = FOUND;
    drawFace(first); drawFace(second);
    pairsFound++;
    first = second = -1;
    drawHud();
    if (pairsFound == nCards / 2) endGame();
  } else {
    hideAt = millis() + PEEK_MS;
    drawHud();
  }
}

void setup() {
  Serial.begin(115200);
  screenBegin();
  showMenu();
}

void loop() {
  int x, y;
  bool down, up;
  bool touching = pollTouch(x, y, down, up);
  if (screen == PLAY) {
    if (touching && down) tapPlay(x, y);
    if (screen == PLAY && hideAt && millis() >= hideAt) hideMismatch();
  } else if (touching && down) {
    if (screen == OVER) { if (millis() - overSince > 1000) showMenu(); }
    else
      for (uint8_t l = 0; l < 3; l++)
        if (inRect(x, y, BTN_X, BTN_Y0 + l * BTN_STEP, BTN_W, BTN_H)) { startGame(l); break; }
  }
  delay(5);
}
