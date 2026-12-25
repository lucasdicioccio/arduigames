// Hardware diagnostic: touch pin detection, LCD ID, test pattern, raw touch stream.
#include <MCUFRIEND_kbv.h>
#include <TouchScreen.h>

MCUFRIEND_kbv tft;
int XP, XM, YP, YM;
TouchScreen *ts;
// tap order: top-left, top-right, bottom-right, bottom-left, centre
const int TARGETS[5][2] = {{20, 60}, {220, 60}, {220, 300}, {20, 300}, {120, 180}};

bool findTouchPins() {
  int Apins[2], Dpins[2], Values[2], found = 0;
  for (int i = A0; i < A5; i++) pinMode(i, INPUT_PULLUP);
  for (int i = 2; i < 10; i++) pinMode(i, INPUT_PULLUP);
  for (int i = A0; i < A4; i++) {
    for (int j = 5; j < 10; j++) {
      pinMode(j, OUTPUT);
      digitalWrite(j, LOW);
      analogRead(i);
      int v = analogRead(i);
      if (v < 100 && found < 2) { Apins[found] = i; Dpins[found] = j; Values[found] = v; found++; }
      pinMode(j, INPUT_PULLUP);
    }
  }
  if (found != 2) return false;
  int x = (Values[0] < Values[1]) ? 0 : 1;  // lower resistance = X
  XM = Apins[x]; XP = Dpins[x];
  YP = Apins[!x]; YM = Dpins[!x];
  return true;
}

void setup() {
  Serial.begin(115200);
  bool ok = findTouchPins();
  Serial.print(F("TOUCHPINS ok=")); Serial.print(ok);
  Serial.print(F(" XP=")); Serial.print(XP); Serial.print(F(" XM=A")); Serial.print(XM - A0);
  Serial.print(F(" YP=A")); Serial.print(YP - A0); Serial.print(F(" YM=")); Serial.println(YM);
  ts = new TouchScreen(XP, YP, XM, YM, 300);

  uint16_t id = tft.readID();
  Serial.print(F("LCD ID=0x")); Serial.println(id, HEX);
  if (id == 0xD3D3) id = 0x9486;
  tft.begin(id);
  tft.setRotation(0);  // portrait
  Serial.print(F("SIZE ")); Serial.print(tft.width()); Serial.print('x'); Serial.println(tft.height());

  tft.fillScreen(TFT_BLACK);
  int w = tft.width(), h = tft.height();
  tft.fillRect(0, 0, w / 3, 40, TFT_RED);
  tft.fillRect(w / 3, 0, w / 3, 40, TFT_GREEN);
  tft.fillRect(2 * w / 3, 0, w - 2 * w / 3, 40, TFT_BLUE);
  tft.drawRect(0, 0, w, h, TFT_WHITE);
  tft.fillCircle(10, h - 10, 8, TFT_YELLOW);  // bottom-left marker
  tft.setTextColor(TFT_WHITE);
  tft.setTextSize(2);
  tft.setCursor(10, 60);
  tft.print(F("ID 0x")); tft.print(id, HEX);
  tft.setCursor(10, 90);
  tft.print(w); tft.print('x'); tft.print(h);
  tft.setCursor(10, 120);
  tft.print(F("Tap each +"));
  // calibration targets at known pixel positions, numbered in tap order
  for (uint8_t i = 0; i < 5; i++) {
    int x = TARGETS[i][0], y = TARGETS[i][1];
    tft.drawFastHLine(x - 8, y, 17, TFT_CYAN);
    tft.drawFastVLine(x, y - 8, 17, TFT_CYAN);
    tft.setTextSize(1);
    tft.setCursor(x + (x < 120 ? 6 : -12), y + (y < 160 ? 6 : -14));
    tft.print(i + 1);
    Serial.print(F("TARGET ")); Serial.print(i + 1); Serial.print(' ');
    Serial.print(x); Serial.print(' '); Serial.println(y);
  }
}

void loop() {
  TSPoint p = ts->getPoint();
  pinMode(YP, OUTPUT); pinMode(XM, OUTPUT);  // restore shared pins for the LCD
  digitalWrite(YP, HIGH); digitalWrite(XM, HIGH);
  if (p.z > 200 && p.z < 1000) {
    Serial.print(F("T ")); Serial.print(p.x); Serial.print(' ');
    Serial.print(p.y); Serial.print(' '); Serial.println(p.z);
    tft.fillCircle(map(p.x, 100, 950, 0, tft.width()), map(p.y, 100, 950, 0, tft.height()), 3, TFT_MAGENTA);
    delay(50);
  }
}
