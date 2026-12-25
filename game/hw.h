// Hardware layer for the Uno clone + MCUFRIEND 2.4" ILI9341 touch shield.
// Values come from the arduipicross project (diag sketch + stylus calibration,
// 2026-12-10). Recalibrate there if taps drift: see its README.
#pragma once
#include <MCUFRIEND_kbv.h>
#include <TouchScreen.h>

// Touch panel wiring (shared with LCD pins A2/A3, see readTouch()).
const int XP = 8, XM = A2, YP = A3, YM = 9;
// Raw touch values at the screen edges, portrait rotation 0.
const int TS_LEFT = 98, TS_RT = 911, TS_TOP = 68, TS_BOT = 910;
const int MINPRESSURE = 200, MAXPRESSURE = 1000;

const int SCREEN_W = 240, SCREEN_H = 320;

MCUFRIEND_kbv tft;
TouchScreen ts(XP, YP, XM, YM, 300);

void screenBegin() {
  uint16_t id = tft.readID();
  if (id == 0xD3D3) id = 0x9486;
  tft.begin(id);
  tft.setRotation(0);  // portrait; the calibration above assumes this
}

// One raw sample, mapped to screen pixels. False if nothing is pressed.
bool readTouch(int &x, int &y) {
  TSPoint p = ts.getPoint();
  pinMode(YP, OUTPUT); pinMode(XM, OUTPUT);  // give shared pins back to the LCD
  digitalWrite(YP, HIGH); digitalWrite(XM, HIGH);
  if (p.z < MINPRESSURE || p.z > MAXPRESSURE) return false;
  x = constrain(map(p.x, TS_LEFT, TS_RT, 0, SCREEN_W), 0, SCREEN_W - 1);
  y = constrain(map(p.y, TS_TOP, TS_BOT, 0, SCREEN_H), 0, SCREEN_H - 1);
  return true;
}

// Debounced touch. Returns true while held; 'down' is true on the first frame
// of a press and 'up' on the frame it ends. Call it every loop, ~5 ms apart.
bool pollTouch(int &x, int &y, bool &down, bool &up) {
  static bool held = false;
  static uint8_t upCount = 0, downCount = 0;
  int tx, ty;
  down = up = false;
  if (readTouch(tx, ty)) {
    upCount = 0;
    if (!held && ++downCount < 2) return false;  // 2 samples to start
    if (!held) down = true;
    held = true;
    x = tx; y = ty;
    return true;
  }
  downCount = 0;
  if (held && ++upCount >= 4) { held = false; up = true; }  // 4 empty samples to end
  return false;
}

bool inRect(int x, int y, int rx, int ry, int rw, int rh) {
  return x >= rx && x < rx + rw && y >= ry && y < ry + rh;
}
