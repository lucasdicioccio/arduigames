"""Python client for the HostLink board sketch (games/hostlink).

The board is a 240x320 touch screen: this module sends it drawing commands
and reads back taps. See games/hostlink/hostlink.ino for the wire protocol.

    from hostlink import Board, rgb
    with Board() as b:
        b.clear(rgb(0, 0, 40))
        b.text(10, 10, "Hello", size=2)
        x, y = b.wait_tap()
"""
import glob
import queue
import struct
import threading
import time

import serial

START, ACK, NAK, EVENT = 0xA5, 0x06, 0x15, 0x5A
MAX_PAYLOAD = 60
CLEAR, FILL_RECT, DRAW_RECT, FILL_RRECT, DRAW_RRECT, FILL_CIRCLE, LINE, \
    FILL_TRI, TEXT, PALETTE, IMG_BEGIN, IMG_DATA, PING, HELLO, KEEPALIVE = range(1, 16)

W, H = 240, 320
CHAR_W, CHAR_H = 6, 8   # built-in font at size 1


def rgb(r, g, b):
    """24-bit colour to the screen's 16-bit RGB565."""
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


# The board's built-in font follows code page 437, which has most French
# accents (é è ê ë à â ç î ï ô ù û É « »). Replace the few that it lacks.
_FONT_FIXES = str.maketrans({"œ": "oe", "Œ": "OE", "À": "A", "Â": "A", "È": "E", "Ê": "E",
                             "Î": "I", "Ô": "O", "Û": "U", "Ù": "U", "’": "'", "‘": "'",
                             "“": '"', "”": '"', "…": "...", "\u00a0": " ", "–": "-", "—": "-"})


def to_font(s):
    """Text as the bytes the board's font draws."""
    return s.translate(_FONT_FIXES).encode("cp437", "replace")


def wrap(text, width_px, size=1):
    """Split text into lines that fit width_px with the built-in font."""
    per_line = max(1, width_px // (CHAR_W * size))
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            if line and len(line) + 1 + len(word) > per_line:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}" if line else word
        lines.append(line)
    return lines


class LinkError(Exception):
    pass


class Board:
    """The board. Connection handling (protocol 2, games/hostlink):

    - on connect, and on every reconnect, a handshake: the board says hello
      with its boot id (by itself after a reset, or when asked with HELLO);
    - a keepalive: the board shows "PC lost" when the PC goes quiet for
      `keepalive` seconds, and a thread pings it while the program is idle;
    - unplugged and plugged back (on any /dev/ttyUSB*): it reconnects.

    After a reconnect, a reboot of the board or a "PC lost" banner, the
    screen no longer shows what the program drew: wait_tap() returns None
    and was_reset() is True once, so the program can redraw (or ask the
    player whether to continue). Older sketches without HELLO still work,
    minus the keepalive.
    """

    def __init__(self, port=None, baud=500000, boot_timeout=5.0, keepalive=5.0):
        self._port, self._baud, self.keepalive = port, baud, keepalive
        port = port or (sorted(glob.glob("/dev/ttyUSB*")) or [None])[0]
        if not port:
            raise LinkError("no /dev/ttyUSB* found - is the board plugged in?")
        # Opening the port resets the Uno; it says hello once booted.
        self.ser = serial.Serial(port, baud, timeout=0.05)
        self._up = threading.Event()    # cleared while the board is unplugged
        self._up.set()
        self._lock = threading.RLock()  # one packet at a time, from any thread
        self._answers = queue.Queue()   # ACK / NAK bytes
        self.events = queue.Queue()     # ('D'|'U', x, y), or ('R', 0, 0): redraw
        self._hello = threading.Event()
        self.boot_id = None             # from the board's 'I' event (protocol 2)
        self.protocol = None
        self.resets = 0                 # times the screen was lost: see was_reset()
        self._resets_seen = 0
        self._syncing = True            # during a handshake, hellos are expected
        self._last_send = time.time()
        self._resync = False            # set by the reader after a reconnect
        self._alive = True
        self.stats = {"packets": 0, "retries": 0, "reconnects": 0}
        threading.Thread(target=self._reader, daemon=True).start()
        self._handshake(boot_timeout)
        threading.Thread(target=self._link, daemon=True).start()

    # ---- connection ----
    def _handshake(self, timeout):
        """Wait for the hello a reset brings, else ask for one; then set the
        keepalive. Returns the boot id (None from an older sketch)."""
        self._syncing = True
        self._hello.clear()
        if not self._hello.wait(min(2.5, timeout)):
            self._send(bytes([HELLO]))
            if not self._hello.wait(timeout):
                raise LinkError("board did not say hello: is games/hostlink flashed?")
        time.sleep(0.05)                # the 'I' event follows 'H'
        if self.keepalive:
            self._send(bytes([KEEPALIVE]) + struct.pack("<H", int(self.keepalive * 10)))
        self._syncing = False
        return self.boot_id

    def _lost_screen(self):
        self.resets += 1
        self.events.put(("R", 0, 0))

    def _link(self):
        """Background: redo the handshake after a reconnect, ping while idle."""
        while self._alive:
            time.sleep(0.5)
            try:
                if self._resync and self._up.is_set():
                    self._resync = False
                    self._handshake(5.0)
                    self.stats["reconnects"] += 1
                    self._lost_screen()       # once per reconnect, whatever the boot id
                elif self.keepalive and time.time() - self._last_send > self.keepalive / 3:
                    self._send(bytes([PING]))
            except LinkError:
                pass                          # unplugged again: the reader handles it

    def _reconnect(self):
        """The port vanished (board unplugged): wait for it to come back, on
        whichever /dev/ttyUSB* it gets."""
        self._up.clear()
        try:
            self.ser.close()
        except Exception:
            pass
        while self._alive:
            time.sleep(1.0)
            ports = ([self._port] if self._port else []) + sorted(glob.glob("/dev/ttyUSB*"))
            for port in ports:
                try:
                    self.ser = serial.Serial(port, self._baud, timeout=0.05)
                except (serial.SerialException, OSError):
                    continue
                self._syncing = True          # the board reboots and says hello
                self._resync = True
                self._up.set()
                return True
        return False

    def _reader(self):
        while self._alive:
            try:
                b = self.ser.read(1)
            except (serial.SerialException, OSError, TypeError):   # port gone
                if not self._alive or not self._reconnect():
                    break
                continue
            if not b:
                continue
            c = b[0]
            if c in (ACK, NAK):
                self._answers.put(c)
            elif c == EVENT:
                try:
                    rest = self.ser.read(5)
                except (serial.SerialException, OSError, TypeError):
                    continue
                if len(rest) < 5:
                    continue
                kind = chr(rest[0])
                x, y = struct.unpack("<hh", rest[1:5])
                if kind == "H":
                    # An older sketch has no boot id: an unasked hello means a reset.
                    if self.protocol is None and self._hello.is_set() and not self._syncing:
                        self._lost_screen()
                    self._hello.set()
                elif kind == "I":
                    boot = x & 0xFFFF
                    if self.boot_id is not None and boot != self.boot_id and not self._syncing:
                        self._lost_screen()   # rebooted (reset button, power glitch)
                    self.boot_id, self.protocol = boot, y
                elif kind == "X":
                    self._lost_screen()       # the board drew its "PC lost" banner
                else:
                    self.events.put((kind, x, y))

    def _send(self, payload):
        if len(payload) > MAX_PAYLOAD:
            raise ValueError("payload too long")
        x = 0
        for c in payload:
            x ^= c
        frame = bytes([START, len(payload)]) + payload + bytes([x])
        with self._lock:
            self._send_frame(frame)
            self._last_send = time.time()

    def _send_frame(self, frame):
        # Keep trying for a few seconds: a board being reset (button, or a
        # glitch) misses packets until it has booted and said hello again.
        deadline = time.time() + 6.0
        while True:
            if not self._up.is_set():          # unplugged: wait for it, however long
                self._up.wait()
                deadline = time.time() + 6.0
            try:
                self.ser.write(frame)
            except (serial.SerialException, OSError, TypeError):
                time.sleep(0.5)                # the reader notices and reconnects
                continue
            try:
                answer = self._answers.get(timeout=1.0)
            except queue.Empty:
                answer = None
            if answer == ACK:
                self.stats["packets"] += 1
                return
            self.stats["retries"] += 1
            if time.time() > deadline:
                raise LinkError("board stopped answering")
            time.sleep(0.05)
            while not self._answers.empty():   # drop late answers before resending
                self._answers.get_nowait()

    def _cmd(self, cmd, fmt="", *args):
        self._send(bytes([cmd]) + struct.pack("<" + fmt, *args))

    # ---- drawing ----
    def clear(self, color=0):
        self._cmd(CLEAR, "H", color)

    def fill_rect(self, x, y, w, h, color):
        self._cmd(FILL_RECT, "hhhhH", x, y, w, h, color)

    def rect(self, x, y, w, h, color):
        self._cmd(DRAW_RECT, "hhhhH", x, y, w, h, color)

    def fill_round_rect(self, x, y, w, h, r, color):
        self._cmd(FILL_RRECT, "hhhhBH", x, y, w, h, r, color)

    def round_rect(self, x, y, w, h, r, color):
        self._cmd(DRAW_RRECT, "hhhhBH", x, y, w, h, r, color)

    def fill_circle(self, x, y, r, color):
        self._cmd(FILL_CIRCLE, "hhhH", x, y, r, color)

    def line(self, x0, y0, x1, y1, color):
        self._cmd(LINE, "hhhhH", x0, y0, x1, y1, color)

    def fill_triangle(self, x0, y0, x1, y1, x2, y2, color):
        self._cmd(FILL_TRI, "hhhhhhH", x0, y0, x1, y1, x2, y2, color)

    def text(self, x, y, s, size=1, fg=0xFFFF, bg=None):
        """Draw text; with bg it is drawn on a solid background."""
        data = to_font(s)
        room = MAX_PAYLOAD - 11
        for i in range(0, len(data), room):   # long strings go in pieces
            chunk = data[i:i + room]
            self._send(bytes([TEXT]) + struct.pack("<hhBHHB", x + i * CHAR_W * size, y, size, fg,
                                                   bg or 0, bg is not None) + chunk)

    def image(self, x, y, img, scale=1):
        """Draw a Pillow image, reduced to 16 colours, at x, y, each pixel
        scale x scale screen pixels. Sent run-length encoded."""
        q = img.convert("RGB").quantize(colors=16)
        pal = (q.getpalette() + [0] * 48)[:48]   # fewer colours give a shorter list
        colors = [rgb(pal[3 * i], pal[3 * i + 1], pal[3 * i + 2]) for i in range(16)]
        self._cmd(PALETTE, "BB" + "H" * 16, 0, 16, *colors)
        w, h = q.size
        self._cmd(IMG_BEGIN, "hhhhB", x, y, w, h, scale)
        px = q.tobytes()
        runs, i = bytearray(), 0
        while i < len(px):
            j = i
            while j < len(px) and j - i < 16 and px[j] == px[i]:
                j += 1
            runs.append(((j - i - 1) << 4) | (px[i] & 0x0F))
            i = j
        room = MAX_PAYLOAD - 1
        for k in range(0, len(runs), room):
            self._send(bytes([IMG_DATA]) + bytes(runs[k:k + room]))

    def ping(self):
        self._cmd(PING)

    # ---- input ----
    def was_reset(self):
        """True once after each reset of the board: the screen was wiped, so
        the caller should redraw everything."""
        if self.resets != self._resets_seen:
            self._resets_seen = self.resets
            return True
        return False

    def wait_tap(self, timeout=None):
        """Block until a touch-down; returns (x, y), or None on timeout or
        when the board was reset (check was_reset() and redraw)."""
        deadline = None if timeout is None else time.time() + timeout
        while True:
            left = None if deadline is None else max(0, deadline - time.time())
            try:
                kind, x, y = self.events.get(timeout=left)
            except queue.Empty:
                return None
            if kind == "D":
                return x, y
            if kind == "R":
                return None

    def flush_taps(self):
        while not self.events.empty():
            self.events.get_nowait()

    def close(self):
        self._alive = False
        self.ser.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    # Link test: timing, a gradient image, and an echo of taps.
    from PIL import Image
    with Board() as b:
        t0 = time.time()
        for _ in range(50):
            b.ping()
        print(f"round trip: {(time.time() - t0) / 50 * 1000:.1f} ms per packet")
        b.clear(rgb(0, 0, 40))
        img = Image.new("RGB", (80, 50))
        for yy in range(50):
            for xx in range(80):
                img.putpixel((xx, yy), (xx * 3, yy * 5, 160))
        t0 = time.time()
        b.image(0, 0, img, scale=3)
        print(f"80x50 image at 3x: {time.time() - t0:.2f} s, {b.stats}")
        b.text(10, 170, "Tap anywhere (10 s)", size=2)
        tap = b.wait_tap(10)
        print("tap:", tap)
