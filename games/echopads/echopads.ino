// Echo Pads: watch the pads light up in sequence, then tap the same sequence
// back. Each round adds one step. Difficulty sets the playback speed.
#include <EEPROM.h>
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Colours ----
#define C_BG    0x10A2
#define C_HUD   0x2124
#define C_TEXT  0xFFFF
#define C_DIM   0x9CD3
#define C_BTN   0x3A73
#define C_GOOD  0x37E6
#define C_BAD   0xF800

// each pad: resting colour, lit colour, symbol colour (on the resting pad)
const uint16_t PAD_DIM[4] = {0x7800, 0x0360, 0x0013, 0x7BC0};
const uint16_t PAD_LIT[4] = {0xFAAA, 0x5FEB, 0x5D3F, 0xFFE8};
const uint16_t PAD_SYM[4] = {0xB000, 0x0500, 0x001C, 0xB580};

// ---- Levels ----
struct Level { const char *name; uint16_t onMs, gapMs; uint16_t color; };
const char N_EASY[] PROGMEM = "EASY", N_MED[] PROGMEM = "MEDIUM", N_HARD[] PROGMEM = "HARD";
const Level LEVELS[3] = {
  {N_EASY, 700, 300, 0x2DC5},
  {N_MED, 500, 220, 0xFC60},
  {N_HARD, 350, 150, 0xE8E4},
};
const uint8_t MAX_SEQ = 99;
const uint16_t TAP_FLASH_MS = 180;

// ---- Layout ----
const int HUD_H = 28, STATUS_Y = 36;
const int PAD_W = 112, PAD_H = 124, PAD_GAP = 8, PAD_X0 = 4, PAD_Y0 = 62;
const int MENUB_X = 184, MENUB_Y = 4, MENUB_W = 52, MENUB_H = 20;
const int BTN_X = 30, BTN_W = 180, BTN_H = 36, BTN_Y0 = 190, BTN_STEP = 44;

// ---- State ----
enum Screen : uint8_t { MENU, WATCH, INPUT_, OVER };
Screen screen = MENU;
uint8_t level;
uint8_t seq[MAX_SEQ], len, pos;   // sequence, its length, next step to tap
unsigned long overSince;

// ---------- Best scores in EEPROM ----------
const uint8_t EE_MAGIC = 0xE3;
uint8_t best(uint8_t l) { return EEPROM.read(0) == EE_MAGIC ? EEPROM.read(1 + l) : 0; }
void saveBest(uint8_t l, uint8_t v) {
  if (EEPROM.read(0) != EE_MAGIC) { EEPROM.write(0, EE_MAGIC); for (uint8_t i = 0; i < 3; i++) EEPROM.write(1 + i, 0); }
  EEPROM.write(1 + l, v);
}

// ---------- Drawing ----------
int padX(uint8_t p) { return PAD_X0 + (p % 2) * (PAD_W + PAD_GAP); }
int padY(uint8_t p) { return PAD_Y0 + (p / 2) * (PAD_H + PAD_GAP); }

void drawSymbol(uint8_t p, int cx, int cy, int s, uint16_t col) {
  switch (p) {
    case 0: tft.fillCircle(cx, cy, s, col); break;                                        // circle
    case 1: tft.fillTriangle(cx, cy - s, cx - s, cy + s * 4 / 5, cx + s, cy + s * 4 / 5, col); break;  // triangle
    case 2: tft.fillRect(cx - s * 4 / 5, cy - s * 4 / 5, s * 8 / 5, s * 8 / 5, col); break;  // square
    case 3:                                                                                  // diamond
      tft.fillTriangle(cx - s, cy, cx, cy - s, cx + s, cy, col);
      tft.fillTriangle(cx - s, cy, cx, cy + s, cx + s, cy, col);
      break;
  }
}

void drawPad(uint8_t p, bool lit) {
  int x = padX(p), y = padY(p);
  tft.fillRoundRect(x, y, PAD_W, PAD_H, 16, lit ? PAD_LIT[p] : PAD_DIM[p]);
  if (lit) {
    tft.drawRoundRect(x, y, PAD_W, PAD_H, 16, C_TEXT);
    tft.drawRoundRect(x + 1, y + 1, PAD_W - 2, PAD_H - 2, 15, C_TEXT);
  }
  drawSymbol(p, x + PAD_W / 2, y + PAD_H / 2, 26, lit ? C_TEXT : PAD_SYM[p]);
}

void status(const __FlashStringHelper *s, uint16_t col) {
  tft.fillRect(0, STATUS_Y - 2, SCREEN_W, 22, C_BG);
  tft.setTextColor(col);
  tft.setTextSize(2);
  tft.setCursor((SCREEN_W - strlen_P((const char *)s) * 12) / 2, STATUS_Y);
  tft.print(s);
}

void drawHud() {
  tft.fillRect(0, 0, 180, HUD_H, C_HUD);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(6, 7);
  tft.print(F("Round "));
  tft.print(len);
  tft.setTextColor(C_DIM);
  tft.setTextSize(1);
  tft.setCursor(118, 11);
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
  centerText(F("Echo Pads"), 14, 3, C_TEXT);
  // small 2x2 pads, one of them lit
  for (uint8_t p = 0; p < 4; p++) {
    int x = 76 + (p % 2) * 46, y = 52 + (p / 2) * 46;
    tft.fillRoundRect(x, y, 42, 42, 8, p == 1 ? PAD_LIT[p] : PAD_DIM[p]);
    drawSymbol(p, x + 21, y + 21, 10, p == 1 ? C_TEXT : PAD_SYM[p]);
  }
  centerText(F("watch, then repeat"), 152, 2, C_DIM);
  for (uint8_t l = 0; l < 3; l++) {
    int y = BTN_Y0 + l * BTN_STEP;
    tft.fillRoundRect(BTN_X, y, BTN_W, BTN_H, 8, LEVELS[l].color);
    tft.setTextColor(l == 0 ? 0x0000 : C_TEXT);
    tft.setTextSize(2);
    tft.setCursor(BTN_X + 12, y + 11);
    tft.print((const __FlashStringHelper *)LEVELS[l].name);
    tft.setTextSize(1);
    tft.setCursor(BTN_X + BTN_W - 50, y + 15);
    tft.print(F("best "));
    tft.print(best(l));
  }
}

// ---------- Game ----------
void playback() {
  screen = WATCH;
  drawHud();
  status(F("Watch..."), C_DIM);
  delay(700);
  for (uint8_t i = 0; i < len; i++) {
    drawPad(seq[i], true);
    delay(LEVELS[level].onMs);
    drawPad(seq[i], false);
    delay(LEVELS[level].gapMs);
  }
  pos = 0;
  screen = INPUT_;
  status(F("Your turn"), C_TEXT);
}

void nextRound() {
  if (len < MAX_SEQ) seq[len++] = random(4);
  playback();
}

void startGame(uint8_t l) {
  level = l;
  randomSeed(micros());  // the moment of the tap is random enough
  len = 0;
  tft.fillScreen(C_BG);
  tft.fillRect(0, 0, SCREEN_W, HUD_H, C_HUD);
  tft.fillRoundRect(MENUB_X, MENUB_Y, MENUB_W, MENUB_H, 4, C_BTN);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(1);
  tft.setCursor(MENUB_X + 14, MENUB_Y + 7);
  tft.print(F("MENU"));
  for (uint8_t p = 0; p < 4; p++) drawPad(p, false);
  nextRound();
}

void gameOver() {
  screen = OVER;
  uint8_t score = len - 1;  // rounds completed
  // show which pad was expected
  status(F("Oops!"), C_BAD);
  uint8_t want = seq[pos];
  for (uint8_t k = 0; k < 3; k++) {
    drawPad(want, true); delay(250);
    drawPad(want, false); delay(150);
  }
  uint8_t prev = best(level);
  bool record = score > prev;
  if (record) saveBest(level, score);
  tft.fillRoundRect(20, 90, 200, 150, 12, C_HUD);
  tft.drawRoundRect(20, 90, 200, 150, 12, LEVELS[level].color);
  centerText(F("Game over"), 104, 3, C_TEXT);
  tft.setTextColor(C_TEXT);
  tft.setTextSize(2);
  tft.setCursor(48, 144); tft.print(F("Rounds: ")); tft.print(score);
  tft.setCursor(48, 168); tft.print(F("Best:   ")); tft.print(record ? score : prev);
  if (record) centerText(F("New best!"), 196, 2, 0xFFE0);
  centerText(F("tap to continue"), 224, 1, C_DIM);
  overSince = millis();
}

void tapInput(int x, int y) {
  if (inRect(x, y, MENUB_X, MENUB_Y, MENUB_W, MENUB_H)) { showMenu(); return; }
  for (uint8_t p = 0; p < 4; p++) {
    if (!inRect(x, y, padX(p), padY(p), PAD_W, PAD_H)) continue;
    drawPad(p, true);
    delay(TAP_FLASH_MS);
    drawPad(p, false);
    if (p != seq[pos]) { gameOver(); return; }
    if (++pos == len) {  // whole sequence repeated
      status(F("Well done!"), C_GOOD);
      delay(600);
      nextRound();
    }
    return;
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
  if (pollTouch(x, y, down, up) && down) {
    if (screen == INPUT_) tapInput(x, y);
    else if (screen == OVER) { if (millis() - overSince > 1000) showMenu(); }
    else if (screen == MENU)
      for (uint8_t l = 0; l < 3; l++)
        if (inRect(x, y, BTN_X, BTN_Y0 + l * BTN_STEP, BTN_W, BTN_H)) { startGame(l); break; }
  }
  delay(5);
}
