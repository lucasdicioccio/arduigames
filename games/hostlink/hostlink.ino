// HostLink: turns the board into a touch terminal for a program on the PC.
// The PC sends small drawing packets over USB serial; the board draws them
// and reports taps. The board knows nothing about the game, so the PC side
// has no flash or RAM limits. Python client: host/hostlink.py.
//
// PC -> board packet:  0xA5, len, payload[len], xor(payload)
//   payload[0] is the command, the rest its little-endian arguments.
//   Every packet is answered with ACK (0x06) once drawn, or NAK (0x15) if it
//   arrived damaged; the PC waits for the answer before sending the next one,
//   which keeps the Uno's 64-byte receive buffer from overflowing.
// Board -> PC event:   0x5A, type, x lo, x hi, y lo, y hi
//   type 'H' = hello after boot (x, y = screen size), 'D' = touch down,
//   'U' = touch up.
#include <ArduiHW.h>

const unsigned long BAUD = 500000;   // exact on a 16 MHz Uno (U2X), fine for the CH340
const uint8_t MAX_PAYLOAD = 60;
const uint8_t START = 0xA5, ACK = 0x06, NAK = 0x15, EVENT = 0x5A;

enum Cmd : uint8_t {
  CLEAR = 0x01, FILL_RECT, DRAW_RECT, FILL_RRECT, DRAW_RRECT, FILL_CIRCLE, LINE,
  FILL_TRI, TEXT, PALETTE, IMG_BEGIN, IMG_DATA, PING,
};

uint8_t buf[MAX_PAYLOAD];
uint16_t palette[16];
// image raster state: IMG_DATA continues where the previous packet stopped
int16_t imgX, imgY, imgW, imgH, imgCol, imgRow;
uint8_t imgScale;

uint16_t argU(uint8_t i) { return buf[i] | (buf[i + 1] << 8); }
int16_t argS(uint8_t i) { return (int16_t)argU(i); }

void sendEvent(char type, int x, int y) {
  uint8_t e[6] = {EVENT, (uint8_t)type, (uint8_t)x, (uint8_t)(x >> 8), (uint8_t)y, (uint8_t)(y >> 8)};
  Serial.write(e, 6);
}

// Byte with a short timeout, so a damaged packet can't hang the board.
int readByte() {
  unsigned long t0 = millis();
  while (!Serial.available()) if (millis() - t0 > 30) return -1;
  return Serial.read();
}

// One run of `count` pixels of palette colour `idx`, wrapping across rows.
void imgRun(uint8_t count, uint8_t idx) {
  while (count && imgRow < imgH) {
    uint8_t n = min((int)count, imgW - imgCol);
    tft.fillRect(imgX + imgCol * imgScale, imgY + imgRow * imgScale, n * imgScale, imgScale, palette[idx]);
    imgCol += n;
    count -= n;
    if (imgCol >= imgW) { imgCol = 0; imgRow++; }
  }
}

void execute(uint8_t len) {
  switch (buf[0]) {
    case CLEAR:       tft.fillScreen(argU(1)); break;
    case FILL_RECT:   tft.fillRect(argS(1), argS(3), argS(5), argS(7), argU(9)); break;
    case DRAW_RECT:   tft.drawRect(argS(1), argS(3), argS(5), argS(7), argU(9)); break;
    case FILL_RRECT:  tft.fillRoundRect(argS(1), argS(3), argS(5), argS(7), buf[9], argU(10)); break;
    case DRAW_RRECT:  tft.drawRoundRect(argS(1), argS(3), argS(5), argS(7), buf[9], argU(10)); break;
    case FILL_CIRCLE: tft.fillCircle(argS(1), argS(3), argS(5), argU(7)); break;
    case LINE:        tft.drawLine(argS(1), argS(3), argS(5), argS(7), argU(9)); break;
    case FILL_TRI:    tft.fillTriangle(argS(1), argS(3), argS(5), argS(7), argS(9), argS(11), argU(13)); break;
    case TEXT: {      // x, y, size, fg, bg, opaque, chars...
      tft.setTextWrap(false);
      tft.setTextSize(buf[5]);
      if (buf[10]) tft.setTextColor(argU(6), argU(8)); else tft.setTextColor(argU(6));
      tft.setCursor(argS(1), argS(3));
      for (uint8_t i = 11; i < len; i++) tft.write(buf[i]);
      break;
    }
    case PALETTE:     // start, count, colours...
      for (uint8_t i = 0; i < buf[2] && buf[1] + i < 16; i++) palette[buf[1] + i] = argU(3 + 2 * i);
      break;
    case IMG_BEGIN:   // x, y, w, h, scale
      imgX = argS(1); imgY = argS(3); imgW = argS(5); imgH = argS(7); imgScale = buf[9];
      imgCol = imgRow = 0;
      break;
    case IMG_DATA:    // runs: high nibble = length - 1, low nibble = palette index
      for (uint8_t i = 1; i < len; i++) imgRun((buf[i] >> 4) + 1, buf[i] & 0x0F);
      break;
    case PING: break;
  }
}

void pollPacket() {
  if (!Serial.available()) return;
  if (Serial.read() != START) return;  // skip noise until a packet starts
  int len = readByte();
  if (len < 1 || len > MAX_PAYLOAD) { Serial.write(NAK); return; }
  uint8_t x = 0;
  for (uint8_t i = 0; i < len; i++) {
    int b = readByte();
    if (b < 0) { Serial.write(NAK); return; }
    buf[i] = b;
    x ^= b;
  }
  int sum = readByte();
  if (sum < 0 || sum != x) { Serial.write(NAK); return; }
  execute(len);
  Serial.write(ACK);
}

void setup() {
  Serial.begin(BAUD);
  screenBegin();
  tft.fillScreen(0x0000);
  tft.setTextColor(0x9CD3);
  tft.setTextSize(1);
  tft.setCursor(40, 150);
  tft.print(F("HostLink: waiting for the PC"));
  for (uint8_t i = 0; i < 16; i++) palette[i] = i * 0x1084;  // grey ramp until set
  sendEvent('H', SCREEN_W, SCREEN_H);
}

void loop() {
  pollPacket();
  int x, y;
  bool down, up;
  static int lastX, lastY;
  if (pollTouch(x, y, down, up)) { lastX = x; lastY = y; if (down) sendEvent('D', x, y); }
  if (up) sendEvent('U', lastX, lastY);
}
