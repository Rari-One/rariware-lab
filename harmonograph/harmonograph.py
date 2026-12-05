"""Harmonograph — the picture. A pen draws each interval while the pendulums swing beside it.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Left: the card. The pen's path is the sum of two damped pendulums at right
angles (intervals.pen), traced from the start of the card up to now, so you
watch the figure being drawn. The ink of each card has its own colour.

Right: the machine and the arithmetic. The two pendulums are drawn at their
true relative lengths: a pendulum's swing rate goes as one over the square
root of its length, so one that swings twice as fast is a quarter as long.
Below them, the harmonics of both notes are laid out on a frequency line; the
ones the two notes share are lit. The simpler the ratio, the more they share.

Preview a still in a 24-bit color terminal:  python harmonograph.py [frame]
"""
import math
import sys

import numpy as np

from intervals import CARD, DAMPING, FPS, FRAMES, INTERVALS, LOW, SWING, card, pen, ratio, upper_hz

W, H = 120, 44
DW, DH = 2 * W, 4 * H
BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)
BG = np.array([10, 10, 16], float)
PAPER = np.array([34, 32, 40.])
GOLD = np.array([255, 214, 120.])
INK_TEXT = np.array([200, 206, 222.])
DIM = np.array([100, 104, 128.])
INKS = [np.array(c, float) for c in ((120, 170, 255), (255, 120, 140), (120, 230, 190), (255, 200, 110),
                                       (200, 150, 255), (110, 210, 240), (255, 160, 90), (170, 230, 120),
                                       (255, 110, 110))]
CARD_BOX = (8, 8, 156, 164)              # the card, in dots: left, top, right, bottom
CENTRE = ((CARD_BOX[0] + CARD_BOX[2]) / 2, (CARD_BOX[1] + CARD_BOX[3]) / 2)
REACH = 66                                # the pen's largest swing, in dots
PANEL = 162                               # where the right-hand panel starts, in dots


class Canvas:
    def __init__(self):
        self.lit = np.zeros((DH, DW), bool)
        self.ink = np.zeros((DH, DW, 3))

    def dots(self, xs, ys, colors):
        r, c = np.round(ys).astype(int), np.round(xs).astype(int)
        keep = (r >= 0) & (r < DH) & (c >= 0) & (c < DW)
        self.lit[r[keep], c[keep]] = True
        self.ink[r[keep], c[keep]] = colors[keep] if np.ndim(colors) == 2 else colors

    def line(self, x0, y0, x1, y1, color):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        f = np.linspace(0, 1, steps)
        self.dots(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, np.clip(color, 0, 255))


def draw_card(c, i, t, fade):
    """The card and the figure, drawn from the start of the card up to time t."""
    x0, y0, x1, y1 = CARD_BOX
    for x in range(x0, x1 + 1, 3):               # a faint dotted edge
        c.dots(np.array([x, x]), np.array([y0, y1]), PAPER * 1.6 * fade)
    for y in range(y0, y1 + 1, 3):
        c.dots(np.array([x0, x1]), np.array([y, y]), PAPER * 1.6 * fade)
    steps = max(2, int(t * 700))
    ts = np.linspace(0, t, steps)
    xs, ys = np.vectorize(lambda s: pen(i, s))(ts)
    age = (t - ts) / max(t, 1e-6)                 # older ink settles a little darker
    colors = INKS[i][None, :] * (1 - 0.45 * age[:, None]) * fade
    c.dots(CENTRE[0] + REACH * xs, CENTRE[1] - REACH * ys, colors)
    px, py = CENTRE[0] + REACH * xs[-1], CENTRE[1] - REACH * ys[-1]
    for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):          # the pen's nib
        c.dots(np.array([px + dx]), np.array([py + dy]), np.array([255, 255, 240.]) * fade)


def draw_pendulums(c, i, t, fade):
    """The two pendulums at their true relative lengths, swinging as they draw."""
    top = 44
    c.line(PANEL + 8, top, PANEL + 70, top, np.array([150, 120, 80.]) * fade)
    rates = (SWING, SWING * ratio(i))
    longest = 52
    damp = math.exp(-DAMPING * t)
    for k, (rate, x) in enumerate(zip(rates, (PANEL + 24, PANEL + 54))):
        # A pendulum's rate goes as 1/sqrt(length): twice as fast, a quarter as long.
        length = longest * (rates[0] / rate) ** 2
        swing = 0.35 * damp * math.sin(2 * math.pi * rate * t + (1.25 if i == 0 else 0.35) * k)
        bx, by = x + length * math.sin(swing), top + length * math.cos(swing)
        c.line(x, top, bx, by, DIM * fade)
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx * dx + dy * dy <= 5:
                    c.dots(np.array([bx + dx]), np.array([by + dy]), (GOLD if k else INKS[i]) * fade)


def draw_harmonics(c, i, fade):
    """Both notes' harmonics on one frequency line, the shared ones lit."""
    left, right, y = PANEL + 6, DW - 6, 150
    top_hz = 1800.0
    c.line(left, y, right, y, DIM * 0.6 * fade)
    low = [LOW * k for k in range(1, 9)]
    high = [upper_hz(i) * k for k in range(1, 9)]
    for row, (freqs, others) in enumerate(((low, high), (high, low))):
        for f in freqs:
            if f > top_hz:
                continue
            x = left + (right - left) * f / top_hz
            shared = any(abs(f - g) / f < 0.003 for g in others)
            color = (GOLD if shared else (INKS[i] if row == 0 else DIM * 1.4)) * fade
            if row == 0:
                c.line(x, y - 1, x, y - 9, color)
            else:
                c.line(x, y + 1, x, y + 9, color)


def frame(n):
    c = Canvas()
    i = card(n)
    f = n % CARD
    t = f / FPS
    fade = min(1.0, (f + 1) / 5, (CARD - f) / 8)       # each card fades in, and out before the next
    draw_card(c, i, t, fade)
    draw_pendulums(c, i, t, fade)
    draw_harmonics(c, i, fade)
    return cells(c, n, i, t, fade)


def write(solid, paint, row, col, text, color):
    for k, ch in enumerate(text):
        if 0 <= col + k < W:
            solid[row, col + k] = ord(ch)
            paint[row, col + k] = np.clip(color, 0, 255)


def cells(c, n, i, t, fade):
    l = c.lit.reshape(H, 4, W, 2)
    bits = (l * BITS[None, :, None, :]).sum(axis=(1, 3))
    count = np.maximum(1, l.sum(axis=(1, 3)))
    rgb = (c.ink * c.lit[..., None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3)) / count[..., None]
    ch = np.where(bits > 0, 0x2800 + bits, 32).astype(np.uint16)
    solid = np.zeros((H, W), np.uint16)
    paint = np.zeros((H, W, 3))
    solid[0] = 32
    solid[H - 2:] = 32

    name, (up, low), note, lesson = INTERVALS[i]
    write(solid, paint, 0, 2, "H A R M O N O G R A P H", GOLD * 0.85)
    where = f"card {i + 1} of {len(INTERVALS)}"
    write(solid, paint, 0, W - 2 - len(where), where, DIM)

    col = PANEL // 2 + 2
    write(solid, paint, 2, col, name, GOLD)
    write(solid, paint, 3, col, f"{up} : {low}", INKS[i])
    write(solid, paint, 4, col, f"A3 {LOW:.0f} Hz  ·  {note} {upper_hz(i):.1f} Hz", INK_TEXT)
    swings = (int(SWING * t), int(SWING * ratio(i) * t))
    write(solid, paint, 6, col, f"swings  {swings[0]:3d} : {swings[1]:<3d}", INK_TEXT)
    write(solid, paint, 7, col, "short swings fast", DIM)
    write(solid, paint, 30, col, "harmonics of each note", INK_TEXT)
    shared = sum(any(abs(LOW * k - upper_hz(i) * m) / (LOW * k) < 0.003 for m in range(1, 9))
                 for k in range(1, 9) if LOW * k <= 1800)
    write(solid, paint, 31, col, f"shared below 1800 Hz: {shared}", GOLD if shared else DIM)
    write(solid, paint, 39, col, "0 Hz", DIM)
    write(solid, paint, 39, W - 9, "1800 Hz", DIM)
    write(solid, paint, H - 2, 2, f"{name.title()}  ·  {up} : {low}", GOLD)
    write(solid, paint, H - 1, 2, lesson, INK_TEXT)

    for r in range(1, H - 2):                     # the panel's words fade with the card
        paint[r] *= fade
    ch = np.where(solid > 0, solid, ch)
    rgb = np.where((solid > 0)[..., None], paint, rgb)
    return ch, np.clip(rgb, 0, 255).round().astype(np.uint8)


def image(n):
    """One frame in the player's five-byte cells: UTF-16 code unit, then RGB."""
    ch, rgb = frame(n)
    out = np.zeros((H, W), dtype=[("c", "<u2"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
    out["c"], out["r"], out["g"], out["b"] = ch, rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return out.tobytes()


if __name__ == "__main__":
    ch, rgb = frame(int(sys.argv[1]) % FRAMES if len(sys.argv) > 1 else 290)
    back = "\x1b[48;2;%d;%d;%dm" % tuple(BG.astype(int))
    for r in range(H):
        print(back + "".join("\x1b[38;2;%d;%d;%dm%s" % (*rgb[r, c], chr(ch[r, c])) for c in range(W))
              + "\x1b[0m")
