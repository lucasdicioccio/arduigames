// Skeleton: screen and touch working, nothing else yet.
// Shows a test screen; taps draw dots and print coordinates over serial.
#include "hw.h"

void setup() {
  Serial.begin(115200);
  screenBegin();
  tft.fillScreen(TFT_BLACK);
  tft.drawRect(0, 0, SCREEN_W, SCREEN_H, TFT_DARKGREY);
  tft.setTextColor(TFT_WHITE);
  tft.setTextSize(2);
  tft.setCursor(48, 140);
  tft.print(F("New game here"));
  tft.setTextSize(1);
  tft.setCursor(66, 166);
  tft.print(F("tap to test the touch"));
}

void loop() {
  int x, y;
  bool down, up;
  if (pollTouch(x, y, down, up)) {
    tft.fillCircle(x, y, 3, down ? TFT_YELLOW : TFT_CYAN);
    if (down) { Serial.print(F("tap ")); Serial.print(x); Serial.print(' '); Serial.println(y); }
  }
  delay(5);
}
