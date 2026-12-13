"""Pendulum Wave: the picture.

MIT License. Copyright (c) 2026 Rari-One.

Twelve pendulums hang side by side. In one 32-second loop the longest swings
exactly 24 times and each one to its right swings once more, up to 35. Every
count is a whole number, so after one loop all twelve are back at the left
together, and the loop joins up with no seam.

Standard library only. Run `python pendulums.py 0 256` to print those frames
in a UTF-8 terminal with 24-bit colour (at least 120 x 44).
"""
import math
import struct
import sys

W, H = 120, 44                 # cells; each cell is 2 dots wide and 4 dots tall
FPS, FRAMES = 16, 512          # 512 frames at 16 fps = one 32-second loop

# The setup: twelve pendulums, and how many times each swings in one loop.
N = 12                         # pendulums
BASE = 24                      # swings per loop for the longest pendulum
SWINGS = [BASE + i for i in range(N)]            # 24, 25, ... 35
SWING = math.radians(12)       # half-angle of the swing; small, so L ~ 1/n^2 holds

# Layout, measured in dots.
SPACING = 16                                     # dots between neighbouring pivots
LEFT = 34                                        # first pivot: leaves room for the long pendulum's swing
PIVOT_Y = 12                                     # where every string is tied
LONGEST = 98                                     # string length of the 24-swing pendulum
TRACE_Y, TRACE_AMP = 146, 13                     # the strip of dots under the row

BG = (10, 14, 22)
BEAM = (150, 118, 72)
STRING = (84, 94, 120)          # dim on purpose: the bobs are the subject
GUIDE = (46, 58, 80)
TRACE = (104, 128, 166)
TEXT = (96, 108, 130)

# Braille: the bit each dot sets inside a cell (dot column 0/1, dot row 0-3).
BIT = {(0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (0, 3): 0x40,
       (1, 0): 0x08, (1, 1): 0x10, (1, 2): 0x20, (1, 3): 0x80}


def length(i):
    """A pendulum's period goes as the square root of its length (T = 2 pi sqrt(L/g)).
    The period is LOOP / swings, so the length goes as 1 / swings squared."""
    return LONGEST * (BASE / SWINGS[i]) ** 2


def pivot(i):
    return LEFT + SPACING * i


def phase(i, f):
    """Turns completed by pendulum i at frame f. One loop = SWINGS[i] whole turns."""
    return SWINGS[i] * f / FRAMES


def angle(i, f):
    """The whole motion in one line: a cosine that starts at the left-hand end.
    Every pendulum begins at -SWING (left) at f = 0 and again at f = FRAMES."""
    return -SWING * math.cos(2 * math.pi * phase(i, f))


def since_tick(i, f):
    """Frames since pendulum i last touched the left-hand end of its swing.
    That moment is when it plays its note (see ticks.py), so the picture flashes then."""
    return (phase(i, f) % 1.0) * FRAMES / SWINGS[i]


def color(i):
    """Warm brass for the long, slow, low pendulums, cool silver for the short, fast ones."""
    t = i / (N - 1)
    a, b = (236, 178, 88), (160, 204, 236)
    return tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))


def waves(f):
    """How many wavelengths of the pattern fit across the row. Neighbours drift one turn
    per loop, so this is 12 * t / 32, and it folds back after the halfway point."""
    w = (N * f / FRAMES) % N
    return min(w, N - w)


class Canvas:
    """A dot canvas. Dots of the highest priority win a cell; equal ones average their colour."""

    def __init__(self):
        self.cells = {}          # (col, row) -> [priority, r, g, b, count, dot bits]
        self.text = {}           # (col, row) -> (character, rgb)

    def dot(self, x, y, rgb, priority=1):
        x, y = int(round(x)), int(round(y))
        if not (0 <= x < W * 2 and 0 <= y < H * 4):
            return
        c = self.cells.setdefault((x // 2, y // 4), [0, 0, 0, 0, 0, 0])
        if priority > c[0]:
            c[:] = [priority, 0, 0, 0, 0, c[5]]
        if priority == c[0]:
            c[1] += rgb[0]; c[2] += rgb[1]; c[3] += rgb[2]; c[4] += 1
        c[5] |= BIT[(x % 2, y % 4)]

    def line(self, x0, y0, x1, y1, rgb, priority=1):
        steps = max(int(max(abs(x1 - x0), abs(y1 - y0))), 1)
        for s in range(steps + 1):
            t = s / steps
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rgb, priority)

    def disc(self, cx, cy, radius, rgb, priority=1, shade=None):
        r = int(math.ceil(radius))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= radius * radius:
                    self.dot(cx + dx, cy + dy, shade(dx, dy) if shade else rgb, priority)

    def ring(self, cx, cy, radius, rgb, priority=1):
        for k in range(int(radius * 6.3) + 1):
            a = k / radius
            self.dot(cx + radius * math.cos(a), cy + radius * math.sin(a), rgb, priority)

    def write(self, col, row, string, rgb):
        for k, ch in enumerate(string):
            if 0 <= col + k < W:
                self.text[(col + k, row)] = (ch, rgb)

    def cell(self, col, row):
        if (col, row) in self.text:
            return self.text[(col, row)]
        c = self.cells.get((col, row))
        if c is None:
            return " ", BG
        return chr(0x2800 + c[5]), (c[1] // c[4], c[2] // c[4], c[3] // c[4])


def mix(a, b, t):
    return tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))


def draw_strings(c, f):
    """Thin and dim, so that when they cross (around 10 to 20 seconds) the eye stays on the bobs."""
    positions = []
    for i in range(N):
        th = angle(i, f)
        bx, by = pivot(i) + length(i) * math.sin(th), PIVOT_Y + length(i) * math.cos(th)
        c.line(pivot(i), PIVOT_Y, bx, by, STRING, priority=2)
        positions.append((bx, by))
    return positions


def draw_bobs(c, f):
    """Each bob is a shaded disc with a short fading trail. It flashes white-hot for a
    moment when it reaches the left end and plays its note."""
    for i in range(N):
        base = color(i)
        for k in range(10):                                     # trail: a streak over the last 3 frames
            tf = f - 3 + 3 * k / 10
            tx, ty = pivot(i) + length(i) * math.sin(angle(i, tf)), PIVOT_Y + length(i) * math.cos(angle(i, tf))
            c.disc(tx, ty, 1.6, mix(BG, base, 0.10 + 0.04 * k), priority=3)
        th = angle(i, f)
        bx, by = pivot(i) + length(i) * math.sin(th), PIVOT_Y + length(i) * math.cos(th)
        flash = math.exp(-since_tick(i, f) / 3.0)               # 1 at the tick, gone in ~10 frames
        hot = mix(base, (255, 250, 236), 0.5 * flash)
        c.disc(bx, by, 4.6, hot, priority=5,
               shade=lambda dx, dy, hot=hot: mix(hot, (255, 255, 255), max(0.0, 0.34 - 0.07 * (dx * dx + dy * dy) ** 0.5 - 0.05 * (dx + dy))))
        if flash > 0.18:                                        # a halo that opens as it rings
            c.ring(bx, by, 6.5 + 2.0 * (1 - flash), mix(BG, base, 0.55 * flash), priority=4)


def draw_beam(c):
    for x in range(LEFT - 14, LEFT + SPACING * (N - 1) + 15):
        for y in (8, 9, 10):
            c.dot(x, y, BEAM, priority=1)
    for x in (LEFT - 14, LEFT + SPACING * (N - 1) + 14):       # two posts
        c.line(x, 0, x, 8, BEAM, priority=1)


def draw_trace(c, f):
    """Each pendulum's sideways offset, joined up: the row seen as one wave."""
    for x in range(LEFT - 6, LEFT + SPACING * (N - 1) + 7, 3):
        c.dot(x, TRACE_Y, GUIDE, priority=1)
    pts = [(pivot(i), TRACE_Y + TRACE_AMP * math.sin(angle(i, f)) / math.sin(SWING)) for i in range(N)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        c.line(x0, y0, x1, y1, TRACE, priority=2)
    for i, (x, y) in enumerate(pts):
        c.disc(x, y, 1.5, color(i), priority=3)


def draw_labels(c, f):
    c.write(0, 41, "swings/loop", TEXT)
    for i in range(N):
        c.write(pivot(i) // 2 - 1, 41, str(SWINGS[i]), mix(BG, color(i), 0.8))
    t = f / FPS
    note = "all together" if f % FRAMES < 3 else "neighbours opposite" if abs(waves(f) - 6) < 0.12 else ""
    line = f"{t:4.1f} s   {waves(f):3.1f} waves across the row" + (f"   {note}" if note else "")
    c.write((W - len(line)) // 2, 43, line, TEXT)


def frame(f):
    f = f % FRAMES
    c = Canvas()
    draw_beam(c)
    draw_strings(c, f)
    draw_trace(c, f)
    draw_bobs(c, f)
    draw_labels(c, f)
    return [[c.cell(col, row) for col in range(W)] for row in range(H)]


def image(f):
    """One frame in the player's five-byte cells: UTF-16 code unit, then R, G, B."""
    out = bytearray()
    for row in frame(f):
        for ch, (r, g, b) in row:
            out += struct.pack("<HBBB", ord(ch), r, g, b)
    return bytes(out)


if __name__ == "__main__":
    for arg in sys.argv[1:] or ["0"]:
        for row in frame(int(arg)):
            print("".join("\x1b[38;2;%d;%d;%dm%s" % (*rgb, ch) for ch, rgb in row) + "\x1b[0m")
