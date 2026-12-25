// Carrot Catch: a reflex game. Carrots pop up and vanish; tap them in time.
// Difficulty sets how long carrots stay, how often they appear, and how many
// can be out at once.
#include <EEPROM.h>
#include <ArduiHW.h>   // screen, pins and calibrated touch (libraries/ArduiHW)

// ---- Look ----
#define C_FIELD   0x4E07   // grass
#define C_HUD     0x2B83
#define C_HUDTXT  0xFFFF
#define C_CARROT  0xFC00
#define C_CARROT2 0xC300   // carrot ridges
#define C_LEAF    0x1C42
#define C_SKY     0x867F
#define C_FUR     0xFFFF
#define C_FUR2    0xC618
#define C_PINK    0xFB56
#define C_BLACK   0x0000
#define C_BTNTXT  0xFFFF

// ---- Rules ----
struct Level { const char *name; uint16_t stayMs, spawnMs; uint8_t maxOut; uint16_t color; };
const char N_EASY[] PROGMEM = "EASY", N_MED[] PROGMEM = "MEDIUM", N_HARD[] PROGMEM = "HARD",
           N_CONT[] PROGMEM = "CONTINUOUS";
const Level LEVELS[] = {
  {N_EASY, 2600, 1300, 2, 0x2D40},
  {N_MED, 1800, 900, 3, 0xD4A0},
  {N_HARD, 1100, 600, 4, 0xC000},
  {N_CONT, 2600, 1300, 2, 0x3B9F},  // EASY settings, no time limit
};
const uint8_t NUM_MODES = 4, CONTINUOUS = 3;
const unsigned long ROUND_MS = 30000;
const uint8_t MAX_CARROTS = 5;

// ---- Layout ----
const int HUD_H = 26;
const int CW = 24, CH = 40;     // carrot size (leaves on top, root at bottom)
const int HIT_PAD = 8;          // generous hitbox for a resistive panel
const int BTN_X = 30, BTN_W = 180, BTN_H = 28, BTN_Y0 = 190, BTN_STEP = 32;
const int MENUB_X = 184, MENUB_Y = 3, MENUB_W = 52, MENUB_H = 20;

// ---- State ----
enum Screen : uint8_t { MENU, PLAY, OVER };
enum CState : uint8_t { OFF, ALIVE, POP };
struct Carrot { int16_t x, y; unsigned long until; CState st; uint8_t frame; };  // POP: until = burst start
Carrot carrots[MAX_CARROTS];
Screen screen = MENU;
uint8_t level;
uint16_t hits, misses;
unsigned long roundStart, nextSpawn, overSince;
int lastSecs = -1;

// ---------- Best scores (EEPROM) ----------
const uint8_t EE_MAGIC = 0xC7;
uint16_t best(uint8_t l) {
  if (EEPROM.read(0) != EE_MAGIC) return 0;
  uint16_t v; EEPROM.get(1 + 2 * l, v); return v;
}
void saveBest(uint8_t l, uint16_t v) {
  if (EEPROM.read(0) != EE_MAGIC) {
    EEPROM.write(0, EE_MAGIC);
    for (uint8_t i = 0; i < 3; i++) EEPROM.put(1 + 2 * i, (uint16_t)0);
  }
  EEPROM.put(1 + 2 * l, v);
}

// ---------- Drawing ----------
void centerText(const __FlashStringHelper *s, int y, uint8_t size, uint16_t col) {
  tft.setTextSize(size);
  tft.setTextColor(col);
  tft.setCursor((SCREEN_W - strlen_P((const char *)s) * 6 * size) / 2, y);
  tft.print(s);
}

void drawCarrot(int x, int y) {
  // leaves
  tft.fillTriangle(x + 12, y + 12, x + 4, y, x + 10, y, C_LEAF);
  tft.fillTriangle(x + 12, y + 12, x + 9, y - 2, x + 15, y - 2, C_LEAF);
  tft.fillTriangle(x + 12, y + 12, x + 14, y, x + 20, y, C_LEAF);
  // root
  tft.fillTriangle(x + 2, y + 10, x + 22, y + 10, x + 12, y + CH, C_CARROT);
  tft.drawLine(x + 6, y + 17, x + 11, y + 17, C_CARROT2);
  tft.drawLine(x + 13, y + 23, x + 17, y + 23, C_CARROT2);
  tft.drawLine(x + 8, y + 29, x + 12, y + 29, C_CARROT2);
}

void eraseCarrot(int x, int y) { tft.fillRect(x, y - 3, CW, CH + 4, C_FIELD); }

// ---------- Firework burst when a carrot is caught ----------
// 8 frames, 50 ms apart: coloured sparks fly outward and shrink, white and
// yellow twinkles flicker between them, "+1" sits in the middle. Each frame
// erases the previous one, so only the burst's own pixels are touched;
// carrots underneath are redrawn afterwards.
const uint8_t BURST_FRAMES = 8, BURST_MS = 50, BURST_R = 30, PLUS_FRAMES = 6;
const int8_t COS16[16] = {64, 59, 45, 24, 0, -24, -45, -59, -64, -59, -45, -24, 0, 24, 45, 59};
const uint16_t SPARK_COLORS[5] = {0xFFE0, 0xF81F, 0x07FF, 0xFFFF, 0xFD20};

int burstCX(const Carrot &c) { return c.x + CW / 2; }
int burstCY(const Carrot &c) { return c.y + CH / 2 - 2; }
int8_t sin16(uint8_t i) { return COS16[(i + 12) % 16]; }

void drawBurstFrame(const Carrot &c, uint8_t f, bool erase) {
  int cx = burstCX(c), cy = burstCY(c), r = 6 + f * 3;
  uint8_t s = f < 3 ? 3 : f < 6 ? 2 : 1;
  for (uint8_t k = 0; k < 8; k++) {  // sparks on the 8 main directions
    int px = cx + COS16[2 * k] * r / 64, py = cy + sin16(2 * k) * r / 64;
    if (py - s <= HUD_H) continue;
    tft.fillCircle(px, py, s, erase ? C_FIELD : SPARK_COLORS[(k + f) % 5]);
  }
  if (f < 2 || f > 6) return;
  int r2 = r * 2 / 3;
  for (uint8_t k = 0; k < 8; k++) {  // twinkles in between
    int px = cx + COS16[2 * k + 1] * r2 / 64, py = cy + sin16(2 * k + 1) * r2 / 64;
    if (py - 3 <= HUD_H) continue;
    uint16_t col = erase ? C_FIELD : (k + f) % 2 ? 0xFFFF : 0xFFE0;
    tft.drawFastHLine(px - 3, py, 7, col);
    tft.drawFastVLine(px, py - 3, 7, col);
  }
}

void plusOne(const Carrot &c, bool erase) {
  int cx = burstCX(c), cy = burstCY(c);
  if (erase) { tft.fillRect(cx - 12, cy - 8, 24, 16, C_FIELD); return; }
  tft.setTextColor(0xFFE0);
  tft.setTextSize(2);
  tft.setCursor(cx - 11, cy - 7);
  tft.print(F("+1"));
}

// clipped square around the burst
void burstBox(const Carrot &c, int &x, int &y, int &w, int &h) {
  x = burstCX(c) - BURST_R; y = burstCY(c) - BURST_R; w = h = 2 * BURST_R + 1;
  if (y < HUD_H) { h -= HUD_H - y; y = HUD_H; }
}

bool boxesOverlap(int ax, int ay, int aw, int ah, int bx, int by, int bw, int bh) {
  return ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
}

void eraseBurst(const Carrot &c) {
  int x, y, w, h;
  burstBox(c, x, y, w, h);
  tft.fillRect(x, y, w, h, C_FIELD);
}

void drawRabbit(int cx, int cy) {
  // ears
  tft.fillRoundRect(cx - 34, cy - 92, 24, 66, 12, C_FUR);
  tft.fillRoundRect(cx + 10, cy - 92, 24, 66, 12, C_FUR);
  tft.fillRoundRect(cx - 28, cy - 84, 12, 50, 6, C_PINK);
  tft.fillRoundRect(cx + 16, cy - 84, 12, 50, 6, C_PINK);
  // head and cheeks
  tft.fillCircle(cx, cy, 40, C_FUR);
  tft.fillCircle(cx - 22, cy + 14, 16, C_FUR);
  tft.fillCircle(cx + 22, cy + 14, 16, C_FUR);
  tft.fillCircle(cx - 26, cy + 10, 6, C_PINK);  // blush
  tft.fillCircle(cx + 26, cy + 10, 6, C_PINK);
  // eyes
  tft.fillCircle(cx - 15, cy - 8, 7, C_BLACK);
  tft.fillCircle(cx + 15, cy - 8, 7, C_BLACK);
  tft.fillCircle(cx - 13, cy - 11, 2, C_FUR);
  tft.fillCircle(cx + 17, cy - 11, 2, C_FUR);
  // nose, mouth, teeth
  tft.fillTriangle(cx - 6, cy + 4, cx + 6, cy + 4, cx, cy + 10, C_PINK);
  tft.drawLine(cx, cy + 10, cx, cy + 15, C_BLACK);
  tft.drawLine(cx, cy + 15, cx - 6, cy + 19, C_BLACK);
  tft.drawLine(cx, cy + 15, cx + 6, cy + 19, C_BLACK);
  tft.fillRect(cx - 5, cy + 18, 10, 9, C_FUR);
  tft.drawRect(cx - 5, cy + 18, 10, 9, C_FUR2);
  tft.drawFastVLine(cx, cy + 18, 9, C_FUR2);
  // whiskers
  for (int8_t s = -1; s <= 1; s += 2) {
    tft.drawLine(cx + s * 12, cy + 12, cx + s * 44, cy + 6, C_FUR2);
    tft.drawLine(cx + s * 12, cy + 15, cx + s * 44, cy + 17, C_FUR2);
  }
}

void button(int y, const char *labelP, uint16_t col) {
  tft.fillRoundRect(BTN_X, y, BTN_W, BTN_H, 8, col);
  tft.setTextColor(C_BTNTXT);
  tft.setTextSize(2);
  tft.setCursor(BTN_X + (BTN_W - strlen_P(labelP) * 12) / 2, y + 7);
  tft.print((const __FlashStringHelper *)labelP);
}

void showMenu() {
  screen = MENU;
  tft.fillScreen(C_SKY);
  tft.fillRect(0, 150, SCREEN_W, SCREEN_H - 150, C_FIELD);
  drawRabbit(120, 104);
  drawCarrot(176, 112);
  centerText(F("Carrot Catch"), 160, 3, C_HUDTXT);
  for (uint8_t l = 0; l < NUM_MODES; l++) button(BTN_Y0 + l * BTN_STEP, LEVELS[l].name, LEVELS[l].color);
}

void drawHud() {
  tft.fillRect(0, 0, SCREEN_W, HUD_H, C_HUD);
  tft.fillRoundRect(MENUB_X, MENUB_Y, MENUB_W, MENUB_H, 4, LEVELS[level].color);
  tft.setTextColor(C_HUDTXT);
  tft.setTextSize(1);
  tft.setCursor(MENUB_X + 14, MENUB_Y + 7);
  tft.print(level == CONTINUOUS ? F("STOP") : F("MENU"));
}

void drawScore() {
  tft.fillRect(0, 0, 80, HUD_H, C_HUD);
  tft.setTextColor(C_HUDTXT);
  tft.setTextSize(2);
  tft.setCursor(6, 6);
  tft.print(hits);
}

void printMinSec(unsigned long secs) {
  tft.print(secs / 60);
  tft.print(':');
  if (secs % 60 < 10) tft.print('0');
  tft.print(secs % 60);
}

void drawTime(int secs) {
  tft.fillRect(84, 0, 90, HUD_H, C_HUD);
  tft.setTextSize(2);
  if (level == CONTINUOUS) {  // elapsed time, counting up
    tft.setTextColor(C_HUDTXT);
    tft.setCursor(secs >= 600 ? 98 : 104, 6);
    printMinSec(secs);
    return;
  }
  tft.setTextColor(secs <= 5 ? 0xFFE0 : C_HUDTXT);
  tft.setCursor(secs >= 10 ? 102 : 108, 6);
  tft.print(secs);
  tft.print('s');
}

// ---------- Game ----------
unsigned long jitter(uint16_t ms) { return ms * 3 / 4 + random(ms / 2 + 1); }  // +-25%

uint8_t aliveCount() {
  uint8_t n = 0;
  for (auto &c : carrots) n += c.st == ALIVE;
  return n;
}

// carrots drawn in the burst's square, so sparks never hide them
void redrawUnderBurst(const Carrot &b) {
  int x, y, w, h;
  burstBox(b, x, y, w, h);
  for (auto &o : carrots)
    if (o.st == ALIVE && boxesOverlap(x, y, w, h, o.x, o.y - 3, CW, CH + 4)) drawCarrot(o.x, o.y);
}

bool overlaps(int x, int y) {
  for (auto &c : carrots) {
    if (c.st == ALIVE && abs(c.x - x) < CW + 6 && abs(c.y - y) < CH + 6) return true;
    if (c.st == POP) {  // keep new carrots out of a running burst
      int bx, by, bw, bh;
      burstBox(c, bx, by, bw, bh);
      if (boxesOverlap(bx, by, bw, bh, x, y - 3, CW, CH + 4)) return true;
    }
  }
  return false;
}

void spawn(unsigned long now) {
  for (auto &c : carrots) {
    if (c.st != OFF) continue;
    for (uint8_t tries = 0; tries < 20; tries++) {
      int x = 4 + random(SCREEN_W - CW - 8);
      int y = HUD_H + 8 + random(SCREEN_H - HUD_H - CH - 12);
      if (overlaps(x, y)) continue;
      c = {(int16_t)x, (int16_t)y, now + jitter(LEVELS[level].stayMs), ALIVE};
      drawCarrot(x, y);
      return;
    }
    return;  // screen too crowded this time
  }
}

void startGame(uint8_t l) {
  level = l;
  randomSeed(micros());  // the moment of the tap is random enough
  hits = misses = 0;
  for (auto &c : carrots) c.st = OFF;
  tft.fillScreen(C_FIELD);
  drawHud();
  drawScore();
  lastSecs = -1;
  roundStart = millis();
  nextSpawn = roundStart + 500;
  screen = PLAY;
}

void endGame() {
  screen = OVER;
  overSince = millis();
  for (auto &c : carrots) {
    if (c.st == ALIVE) eraseCarrot(c.x, c.y);
    else if (c.st == POP) eraseBurst(c);
    c.st = OFF;
  }
  tft.fillRoundRect(20, 70, 200, 180, 12, C_HUD);
  if (level == CONTINUOUS) {  // no score to beat: show the run instead
    centerText(F("Nice run!"), 86, 3, 0xFFE0);
    tft.setTextColor(C_HUDTXT);
    tft.setTextSize(2);
    tft.setCursor(44, 128); tft.print(F("Caught: ")); tft.print(hits);
    tft.setCursor(44, 152); tft.print(F("Missed: ")); tft.print(misses);
    tft.setCursor(44, 176); tft.print(F("Time:   ")); printMinSec((overSince - roundStart) / 1000);
    centerText(F("tap to continue"), 232, 1, C_FUR2);
    return;
  }
  uint16_t prev = best(level);
  bool record = hits > prev;
  if (record) saveBest(level, hits);
  centerText(F("Time's up!"), 86, 3, 0xFFE0);
  tft.setTextColor(C_HUDTXT);
  tft.setTextSize(2);
  tft.setCursor(44, 128); tft.print(F("Caught: ")); tft.print(hits);
  tft.setCursor(44, 152); tft.print(F("Missed: ")); tft.print(misses);
  tft.setCursor(44, 176); tft.print(F("Best:   ")); tft.print(record ? hits : prev);
  if (record) centerText(F("New best!"), 204, 2, 0xFFE0);
  centerText(F("tap to continue"), 232, 1, C_FUR2);
}

void updatePlay(unsigned long now) {
  int secs;
  if (level == CONTINUOUS) secs = (now - roundStart) / 1000;
  else {
    long left = (long)ROUND_MS - (long)(now - roundStart);
    if (left <= 0) { endGame(); return; }
    secs = (left + 999) / 1000;
  }
  if (secs != lastSecs) { drawTime(secs); lastSecs = secs; }
  for (auto &c : carrots) {
    if (c.st == ALIVE && now >= c.until) {  // vanished before being caught
      misses++;
      eraseCarrot(c.x, c.y);
      c.st = OFF;
    } else if (c.st == POP) {
      uint8_t f = min((now - c.until) / BURST_MS, (unsigned long)BURST_FRAMES);
      if (f == c.frame) continue;
      if (c.frame != 255) drawBurstFrame(c, c.frame, true);
      if (f >= BURST_FRAMES) {
        eraseBurst(c);
        c.st = OFF;
        redrawUnderBurst(c);
        continue;
      }
      if (f >= PLUS_FRAMES) plusOne(c, true);
      drawBurstFrame(c, f, false);
      redrawUnderBurst(c);
      if (f < PLUS_FRAMES) plusOne(c, false);
      c.frame = f;
    }
  }
  if (now >= nextSpawn) {
    if (aliveCount() < LEVELS[level].maxOut) spawn(now);
    nextSpawn = now + jitter(LEVELS[level].spawnMs);
  }
}

void tapPlay(int x, int y, unsigned long now) {
  if (inRect(x, y, MENUB_X, MENUB_Y, MENUB_W, MENUB_H)) {
    if (level == CONTINUOUS) endGame(); else showMenu();
    return;
  }
  for (auto &c : carrots) {
    if (c.st != ALIVE) continue;
    if (inRect(x, y, c.x - HIT_PAD, c.y - HIT_PAD, CW + 2 * HIT_PAD, CH + 2 * HIT_PAD)) {
      hits++;
      drawScore();
      eraseCarrot(c.x, c.y);
      c.st = POP;
      c.until = now;     // burst start
      c.frame = 255;     // nothing drawn yet
      return;
    }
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
  unsigned long now = millis();
  bool touching = pollTouch(x, y, down, up);
  if (screen == PLAY) {
    if (touching && down) tapPlay(x, y, now);
    if (screen == PLAY) updatePlay(now);
  } else if (touching && down) {
    if (screen == OVER) { if (now - overSince > 1000) showMenu(); }  // don't skip results mid-tapping
    else
      for (uint8_t l = 0; l < NUM_MODES; l++)
        if (inRect(x, y, BTN_X, BTN_Y0 + l * BTN_STEP, BTN_W, BTN_H)) { startGame(l); break; }
  }
  delay(5);
}
