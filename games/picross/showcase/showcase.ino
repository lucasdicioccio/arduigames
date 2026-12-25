// Holiday scene for the webcam: pixel tree, falling snow, greeting.
#include <MCUFRIEND_kbv.h>

MCUFRIEND_kbv tft;
const int W = 240, H = 320;

// The "Tree" drawing from the first puzzle set.
const char TREE[10][11] PROGMEM = {
  "....##....", "...####...", "..######..", "...####...", "..######..",
  ".########.", "##########", "....##....", "....##....", "..######..",
};
const int CELL = 14, TX = (W - 10 * CELL) / 2, TY = 92;

uint16_t sky(int y) {  // vertical gradient, deep blue to violet
  return tft.color565(10 + y / 8, 20 + y / 12, 70 + y / 5);
}

bool onTree(int x, int y) {  // keep snow from drawing over the tree
  if (x < TX || x >= TX + 10 * CELL || y < TY || y >= TY + 10 * CELL) return false;
  return pgm_read_byte(&TREE[(y - TY) / CELL][(x - TX) / CELL]) == '#';
}

const uint8_t FLAKES = 28;
int16_t fx[FLAKES], fy[FLAKES];
uint8_t fv[FLAKES];

void setup() {
  uint16_t id = tft.readID();
  if (id == 0xD3D3) id = 0x9486;
  tft.begin(id);
  tft.setRotation(0);
  for (int y = 0; y < H; y += 4) tft.fillRect(0, y, W, 4, sky(y));

  tft.fillRect(0, 262, W, H - 262, 0xEF7D);  // snowy ground
  for (uint8_t r = 0; r < 10; r++)
    for (uint8_t c = 0; c < 10; c++)
      if (pgm_read_byte(&TREE[r][c]) == '#') {
        uint16_t col = r >= 7 ? tft.color565(120, 70, 30)         // trunk and pot
                              : tft.color565(20, 120 + r * 8, 60);  // needles
        tft.fillRect(TX + c * CELL, TY + r * CELL, CELL - 1, CELL - 1, col);
      }
  // a few ornaments and a star
  const uint8_t orn[][2] = {{2, 3}, {4, 6}, {5, 2}, {6, 7}, {6, 1}, {4, 3}};
  for (auto &o : orn)
    tft.fillCircle(TX + o[1] * CELL + CELL / 2, TY + o[0] * CELL + CELL / 2, 3,
                   (o[0] + o[1]) % 2 ? TFT_RED : TFT_YELLOW);
  tft.fillCircle(TX + 5 * CELL, TY - 8, 6, TFT_YELLOW);

  tft.setTextColor(TFT_WHITE);
  tft.setTextSize(3);
  tft.setCursor((W - 5 * 18) / 2, 22);
  tft.print(F("Happy"));
  tft.setCursor((W - 8 * 18) / 2, 52);
  tft.print(F("holidays"));
  tft.setTextSize(1);
  tft.setTextColor(0x4208);
  tft.setCursor((W - 26 * 6) / 2, 290);
  tft.print(F("./flash.sh to play picross"));

  randomSeed(analogRead(A5));
  for (uint8_t i = 0; i < FLAKES; i++) { fx[i] = random(W); fy[i] = random(260); fv[i] = 1 + random(3); }
}

// snow passes behind the tree and the greeting: never draw or erase there
bool open_(int x, int y) {
  bool inText = y > 15 && y < 80 && x > 10 && x < 230;
  return !inText && !onTree(x, y) && !onTree(x + 1, y + 1);
}

void loop() {
  for (uint8_t i = 0; i < FLAKES; i++) {
    if (open_(fx[i], fy[i])) tft.fillRect(fx[i], fy[i], 2, 2, sky(fy[i]));  // erase
    fy[i] += fv[i];
    if (random(4) == 0) fx[i] = constrain(fx[i] + (int)random(3) - 1, 0, W - 2);
    if (fy[i] > 258) { fy[i] = 0; fx[i] = random(W - 2); }
    if (open_(fx[i], fy[i])) tft.fillRect(fx[i], fy[i], 2, 2, TFT_WHITE);
  }
  delay(30);
}
