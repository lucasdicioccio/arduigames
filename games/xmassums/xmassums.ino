// Xmas tree sums: add the numbers on the ornaments, type the total,
// and a correct answer lights the star on top of the tree.
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Look ----
#define C_SKY     0x0868   // night blue
#define C_TREE    0x1C84   // pine green
#define C_TREE2   0x2D26   // lighter edge
#define C_TRUNK   0x7A20
#define C_STAR    0xFFE0
#define C_STAROFF 0x4A69   // unlit star outline
#define C_BOX     0xFFFF
#define C_KEY     0x2A8D
#define C_KEYTXT  0xFFFF
#define C_OK      0x1D40
#define C_DEL     0x9A60
#define C_BAD     0xF800

const uint16_t ORN_COLORS[] = {0xD8A3, 0xFD20, 0x3B9F, 0xF81F, 0xFFFF, 0xC618};

// ---- Layout (portrait 240x320) ----
const int STAR_X = 120, STAR_Y = 24, STAR_R = 17;
const int ORN_R = 15;
// ornament slots on the tree, picked at random each round
const int SLOTS[][2] = {{120, 68}, {94, 106}, {148, 102}, {76, 146}, {122, 140}, {166, 148}};
const uint8_t NUM_SLOTS = 6;
const int BOX_X = 40, BOX_Y = 180, BOX_W = 160, BOX_H = 30;
const int KEY_W = 56, KEY_H = 32, KEY_G = 4, KEY_X0 = 2, KEY_Y0 = 216;
// keypad, 3 rows of 4: digits, then DEL and OK
const char KEYS[12] = {'1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '<', '='};

// ---- State ----
uint8_t nums[4], slotOf[4], count;
uint16_t answer;
uint8_t typed[3], nTyped;   // digits entered so far
uint16_t stars;              // correct answers since the mode was chosen
bool seeded = false;
bool hard = false;           // EASY: totals under 25. HARD: any total.
bool inMenu = true;
const uint8_t EASY_MAX_TOTAL = 24;

// start screen buttons, and the small MENU button shown while playing
const int MODE_X = 30, MODE_W = 180, MODE_H = 60, EASY_Y = 130, HARD_Y = 210;
const int MENUB_X = 184, MENUB_Y = 3, MENUB_W = 52, MENUB_H = 20;

// ---------- Drawing ----------
void drawStar(int cx, int cy, int r, uint16_t col, bool filled) {
  int px[10], py[10];
  for (uint8_t i = 0; i < 10; i++) {
    float a = -PI / 2 + i * PI / 5;
    int rr = (i % 2) ? r * 2 / 5 : r;
    px[i] = cx + rr * cos(a);
    py[i] = cy + rr * sin(a);
  }
  for (uint8_t i = 0; i < 10; i++) {
    uint8_t j = (i + 1) % 10;
    if (filled) tft.fillTriangle(cx, cy, px[i], py[i], px[j], py[j], col);
    else tft.drawLine(px[i], py[i], px[j], py[j], col);
  }
}

void drawTree() {
  tft.fillRect(0, 0, SCREEN_W, 176, C_SKY);
  tft.fillTriangle(120, 34, 74, 84, 166, 84, C_TREE2);
  tft.fillTriangle(120, 37, 78, 82, 162, 82, C_TREE);
  tft.fillTriangle(120, 58, 54, 124, 186, 124, C_TREE2);
  tft.fillTriangle(120, 61, 58, 122, 182, 122, C_TREE);
  tft.fillTriangle(120, 92, 34, 164, 206, 164, C_TREE2);
  tft.fillTriangle(120, 95, 38, 162, 202, 162, C_TREE);
  tft.fillRect(108, 164, 24, 12, C_TRUNK);
}

void drawMenuButton() {
  tft.fillRoundRect(MENUB_X, MENUB_Y, MENUB_W, MENUB_H, 4, C_KEY);
  tft.setTextColor(C_KEYTXT);
  tft.setTextSize(1);
  tft.setCursor(MENUB_X + 14, MENUB_Y + 7);
  tft.print(F("MENU"));
}

void drawModeButton(int y, const __FlashStringHelper *label, const __FlashStringHelper *sub, uint16_t col) {
  tft.fillRoundRect(MODE_X, y, MODE_W, MODE_H, 10, col);
  tft.setTextColor(C_KEYTXT);
  tft.setTextSize(3);
  int len = strlen_P((const char *)label);
  tft.setCursor(MODE_X + (MODE_W - len * 18) / 2, y + 10);
  tft.print(label);
  tft.setTextSize(1);
  len = strlen_P((const char *)sub);
  tft.setCursor(MODE_X + (MODE_W - len * 6) / 2, y + 42);
  tft.print(sub);
}

void showMenu() {
  inMenu = true;
  tft.fillScreen(C_SKY);
  drawStar(120, 50, 26, C_STAR, true);
  tft.setTextColor(C_STAR);
  tft.setTextSize(3);
  tft.setCursor((SCREEN_W - 9 * 18) / 2, 88);
  tft.print(F("Xmas sums"));
  drawModeButton(EASY_Y, F("EASY"), F("totals under 25"), C_OK);
  drawModeButton(HARD_Y, F("HARD"), F("numbers up to 19"), C_DEL);
}

void startGame(bool h) {
  hard = h;
  stars = 0;
  inMenu = false;
  tft.fillScreen(C_SKY);
  for (uint8_t k = 0; k < 12; k++) drawKey(k, false);
  newRound();
}

void drawStarCounter() {
  tft.fillRect(0, 0, 60, 22, C_SKY);
  drawStar(12, 11, 8, C_STAR, true);
  tft.setTextColor(C_STAR);
  tft.setTextSize(2);
  tft.setCursor(24, 4);
  tft.print(stars);
}

void drawOrnaments() {
  for (uint8_t i = 0; i < count; i++) {
    int x = SLOTS[slotOf[i]][0], y = SLOTS[slotOf[i]][1];
    uint16_t col = ORN_COLORS[(slotOf[i] + stars) % 6];
    tft.drawFastVLine(x, y - ORN_R - 5, 5, C_STAROFF);        // hook
    tft.fillCircle(x, y, ORN_R, col);
    tft.drawCircle(x, y, ORN_R, 0x0000);
    bool light = col == 0xFFFF || col == 0xC618 || col == 0xFD20;
    tft.setTextColor(light ? 0x0000 : 0xFFFF);
    tft.setTextSize(2);
    uint8_t w = nums[i] >= 10 ? 24 : 12;
    tft.setCursor(x - w / 2 + 1, y - 7);
    tft.print(nums[i]);
  }
}

void drawBox(uint16_t border) {
  tft.fillRect(BOX_X, BOX_Y, BOX_W, BOX_H, C_BOX);
  tft.drawRect(BOX_X - 1, BOX_Y - 1, BOX_W + 2, BOX_H + 2, border);
  tft.drawRect(BOX_X - 2, BOX_Y - 2, BOX_W + 4, BOX_H + 4, border);
  tft.setTextColor(0x0000);
  tft.setTextSize(3);
  tft.setCursor(BOX_X + 8, BOX_Y + 4);
  tft.print('=');
  tft.setCursor(BOX_X + 40, BOX_Y + 4);
  for (uint8_t i = 0; i < nTyped; i++) tft.print(typed[i]);
  if (nTyped < 3) tft.print('_');
}

void boxMessage(const __FlashStringHelper *msg, uint16_t col) {
  tft.fillRect(BOX_X, BOX_Y, BOX_W, BOX_H, C_BOX);
  tft.setTextColor(col);
  tft.setTextSize(3);
  int len = strlen_P((const char *)msg);
  tft.setCursor(BOX_X + (BOX_W - len * 18) / 2, BOX_Y + 4);
  tft.print(msg);
}

void keyRect(uint8_t k, int &x, int &y) {
  x = KEY_X0 + (k % 4) * (KEY_W + KEY_G);
  y = KEY_Y0 + (k / 4) * (KEY_H + KEY_G);
}

void drawKey(uint8_t k, bool pressed) {
  int x, y;
  keyRect(k, x, y);
  uint16_t col = KEYS[k] == '=' ? C_OK : KEYS[k] == '<' ? C_DEL : C_KEY;
  tft.fillRoundRect(x, y, KEY_W, KEY_H, 6, pressed ? C_STAR : col);
  tft.setTextColor(pressed ? 0x0000 : C_KEYTXT);
  tft.setTextSize(2);
  if (KEYS[k] == '=') { tft.setCursor(x + 17, y + 9); tft.print(F("OK")); }
  else if (KEYS[k] == '<') { tft.setCursor(x + 11, y + 9); tft.print(F("DEL")); }
  else { tft.setCursor(x + 23, y + 9); tft.print(KEYS[k]); }
}

// ---------- Game ----------
void newRound() {
  if (!seeded) { randomSeed(micros() ^ ((uint32_t)analogRead(A5) << 8)); seeded = true; }
  count = stars < 3 ? 2 : stars < 6 ? 3 : 4;
  // pick distinct slots
  uint8_t order[NUM_SLOTS];
  for (uint8_t i = 0; i < NUM_SLOTS; i++) order[i] = i;
  for (uint8_t i = NUM_SLOTS - 1; i > 0; i--) { uint8_t j = random(i + 1); uint8_t t = order[i]; order[i] = order[j]; order[j] = t; }
  do {  // EASY redraws until the total is small enough (fast: a few tries)
    answer = 0;
    for (uint8_t i = 0; i < count; i++) {
      slotOf[i] = order[i];
      nums[i] = 1 + random(19);  // 1..19
      answer += nums[i];
    }
  } while (!hard && answer > EASY_MAX_TOTAL);
  nTyped = 0;
  drawTree();
  drawStar(STAR_X, STAR_Y, STAR_R, C_STAROFF, false);
  drawStarCounter();
  drawMenuButton();
  drawOrnaments();
  drawBox(C_KEY);
  Serial.print(F("round: sum = ")); Serial.println(answer);
}

void submit() {
  if (nTyped == 0) return;
  uint16_t v = 0;
  for (uint8_t i = 0; i < nTyped; i++) v = v * 10 + typed[i];
  if (v == answer) {
    stars++;
    drawStar(STAR_X, STAR_Y, STAR_R, C_STAR, true);
    for (uint8_t i = 0; i < 6; i++) {  // a few sparkles around the star
      float a = i * PI / 3;
      tft.fillCircle(STAR_X + 26 * cos(a), STAR_Y + 4 + 20 * sin(a), 2, 0xFFFF);
    }
    drawStarCounter();
    boxMessage(F("Bravo!"), C_OK);
    delay(1600);
    newRound();
  } else {
    boxMessage(F("Try again"), C_BAD);
    delay(900);
    nTyped = 0;
    drawBox(C_BAD);
  }
}

void pressKey(uint8_t k) {
  drawKey(k, true);
  char c = KEYS[k];
  if (c == '=') submit();
  else if (c == '<') { if (nTyped) nTyped--; drawBox(C_KEY); }
  else if (nTyped < 3) { typed[nTyped++] = c - '0'; drawBox(C_KEY); }
  drawKey(k, false);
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
    if (inMenu) {
      if (inRect(x, y, MODE_X, EASY_Y, MODE_W, MODE_H)) startGame(false);
      else if (inRect(x, y, MODE_X, HARD_Y, MODE_W, MODE_H)) startGame(true);
      return;
    }
    if (inRect(x, y, MENUB_X, MENUB_Y, MENUB_W, MENUB_H)) { showMenu(); return; }
    for (uint8_t k = 0; k < 12; k++) {
      int kx, ky;
      keyRect(k, kx, ky);
      if (inRect(x, y, kx, ky, KEY_W, KEY_H)) { pressKey(k); break; }
    }
  }
  delay(5);
}
