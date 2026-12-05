"""Doppler — the picture. A map seen from above: the waves, the road, the vehicle and you.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Every ring is one wave crest, drawn where it has spread to by now: it left the
source at some earlier moment and has been growing at the speed of sound ever
since. A moving source leaves its rings behind it, so they crowd together in
front and spread apart behind. That spacing is the pitch you hear.

Under the map, a graph traces the pitch reaching you, in semitones above or
below the pitch the source actually makes. A passing car draws the classic
falling S. A jet faster than sound draws nothing at all until its shock wave
arrives.

Preview a still in a 24-bit color terminal:  python view.py [frame]
"""
import math
import sys

import numpy as np

from physics import C, CHAPTERS, FPS, FRAMES, boom_time, chapter_at, heard, retarded, source_x

W, H = 120, 44
DW, DH = 2 * W, 4 * H
BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)
BG = np.array([8, 10, 16], float)
MAP_TOP, MAP_BOTTOM = 4, 131               # the map, in dot rows
ROAD_Y = 64                                # the road's dot row
GRAPH_TOP, GRAPH_BOTTOM = 140, 163         # the pitch graph, in dot rows
GOLD = np.array([255, 214, 120.])
INK = np.array([200, 208, 224.])
DIM = np.array([96, 104, 128.])
WAVE = {"horn": (130, 190, 255), "car": (255, 150, 110), "train": (150, 230, 160), "jet": (220, 160, 255)}
TONE = {"horn": 440.0, "car": 494.0, "train": 466.0, "jet": 1150.0}   # the note the readout follows
MASK = {"horn": (0.3, 9.6), "car": (0.0, 99.0), "train": (0.0, 99.0), "jet": (0.0, 99.0)}


class Canvas:
    def __init__(self):
        self.lit = np.zeros((DH, DW), bool)
        self.ink = np.zeros((DH, DW, 3))

    def dots(self, xs, ys, color, top=MAP_TOP, bottom=MAP_BOTTOM):
        xs, ys = np.atleast_1d(xs), np.atleast_1d(ys)
        r, c = np.round(ys).astype(int), np.round(xs).astype(int)
        keep = (r >= top) & (r <= bottom) & (c >= 0) & (c < DW)
        self.lit[r[keep], c[keep]] = True
        self.ink[r[keep], c[keep]] = np.clip(color, 0, 255)

    def line(self, x0, y0, x1, y1, color, top=MAP_TOP, bottom=MAP_BOTTOM):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        f = np.linspace(0, 1, steps)
        self.dots(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, color, top, bottom)


def to_screen(ch, x, y):
    scale = DW / ch["view"]
    return DW / 2 + x * scale, ROAD_Y - y * scale


def draw_rings(c, ch, t):
    """Every wave crest still on the map, where it has spread to by now."""
    life = ch["view"] / C * 1.2
    scale = DW / ch["view"]
    first = max(0.0, math.ceil((t - life) / ch["ring"]) * ch["ring"])
    lo, hi = MASK[ch["kind"]]
    for tau in np.arange(first, t, ch["ring"]):
        if not lo <= tau <= hi:
            continue
        radius = C * (t - tau) * scale
        cx, cy = to_screen(ch, source_x(ch, tau), 0.0)
        count = max(12, int(2 * math.pi * radius * 1.3))
        a = np.linspace(0, 2 * math.pi, count, endpoint=False)
        age = (t - tau) / life
        c.dots(cx + radius * np.cos(a), cy + radius * np.sin(a), np.array(WAVE[ch["kind"]]) * (0.85 - 0.6 * age))


def draw_scene(c, ch, t):
    """The road or rails, the source, and you."""
    kind = ch["kind"]
    scale = DW / ch["view"]
    if kind in ("horn", "car"):
        for x in range(0, DW, 6):
            c.line(x, ROAD_Y, x + 3, ROAD_Y, DIM * 0.8)
        c.line(0, ROAD_Y - 5, DW - 1, ROAD_Y - 5, DIM * 0.5)
        c.line(0, ROAD_Y + 5, DW - 1, ROAD_Y + 5, DIM * 0.5)
    elif kind == "train":
        c.line(0, ROAD_Y - 2, DW - 1, ROAD_Y - 2, DIM)
        c.line(0, ROAD_Y + 2, DW - 1, ROAD_Y + 2, DIM)
        for x in range(0, DW, 4):
            c.line(x, ROAD_Y - 3, x, ROAD_Y + 3, DIM * 0.5)
    else:
        for x in range(0, DW, 16):                   # fields far below the jet
            for y in range(MAP_TOP, MAP_BOTTOM, 16):
                c.dots(x, y, DIM * 0.35)
    sx, sy = to_screen(ch, source_x(ch, t), 0.0)
    if kind == "horn":
        c.line(sx, sy, sx, sy + 8, DIM)
        for k in range(5):
            c.line(sx - 1 - k, sy - 2 - k * 0.6, sx - 1 - k, sy + 2 + k * 0.6, GOLD)
    elif kind == "car":
        for dy in range(-2, 3):
            c.line(sx - 6, sy + dy, sx + 6, sy + dy, np.array([230, 90, 80.]))
        c.line(sx + 2, sy - 1, sx + 5, sy - 1, np.array([180, 220, 255.]))
    elif kind == "train":
        length = 25 * scale
        for car in range(7):
            x1 = sx - car * (length + 1)
            for dy in range(-2, 3):
                c.line(x1 - length, sy + dy, x1, sy + dy, np.array([90, 200, 120.]) * (1.15 if car == 0 else 0.8))
    else:
        for k in range(12):                          # a delta-winged jet, nose to the right
            c.line(sx - k, sy - k * 0.6, sx - k, sy + k * 0.6, np.array([235, 235, 250.]))
    lx, ly = to_screen(ch, 0.0, -ch["d"])
    ly = min(ly, MAP_BOTTOM - 6)
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if dx * dx + dy * dy <= 5:
                c.dots(lx + dx, ly + dy, GOLD)
    c.line(lx - 5, ly + 6, lx + 5, ly + 6, GOLD * 0.7)


def pitch_curve(ch, ts):
    """The pitch you hear over time, in semitones from the source's own: one or two branches."""
    tau1, tau2, ok1, ok2 = retarded(ch, ts)
    out = []
    for tau, ok in ((tau1, ok1), (tau2, ok2)):
        if tau is None:
            continue
        _, _, ratio = heard(ch, tau)
        semis = 12 * np.log2(np.maximum(ratio, 1e-6))
        out.append(np.where(ok, semis, np.nan))
    return out


def draw_graph(c, ch, t):
    left, right = 8, DW - 8
    mid = (GRAPH_TOP + GRAPH_BOTTOM) / 2
    span = 10                                        # ± semitones shown
    c.line(left, mid, right, mid, DIM * 0.6, GRAPH_TOP, GRAPH_BOTTOM)
    dur = ch["end"] - ch["start"]
    ts = np.linspace(0, dur, right - left)
    xs = left + np.arange(len(ts))
    for branch in pitch_curve(ch, ts):
        y = mid - np.clip(branch, -span, span) / span * (mid - GRAPH_TOP)
        done = ts <= t
        ok = ~np.isnan(branch)
        c.dots(xs[ok & ~done], y[ok & ~done], DIM * 0.7, GRAPH_TOP, GRAPH_BOTTOM)
        c.dots(xs[ok & done], y[ok & done], np.array(WAVE[ch["kind"]]), GRAPH_TOP, GRAPH_BOTTOM)
    now = left + t / dur * (right - left)
    c.line(now, GRAPH_TOP, now, GRAPH_BOTTOM, GOLD * 0.6, GRAPH_TOP, GRAPH_BOTTOM)


def frame(n):
    c = Canvas()
    seconds = n / FPS
    i = chapter_at(seconds)
    ch = CHAPTERS[i]
    t = seconds - ch["start"]
    draw_rings(c, ch, t)
    draw_scene(c, ch, t)
    draw_graph(c, ch, t)
    return cells(c, n, ch, t)


def write(solid, paint, row, col, text, color):
    for k, ch in enumerate(text):
        if 0 <= col + k < W:
            solid[row, col + k] = ord(ch)
            paint[row, col + k] = np.clip(color, 0, 255)


def readout(ch, t):
    """What the source makes, and what reaches you right now."""
    tau1, tau2, ok1, ok2 = retarded(ch, np.array([t]))
    f = TONE[ch["kind"]]
    if not ok1[0] and not (ok2 is not None and ok2[0]):
        return f"it makes {f:,.0f} Hz  ·  you hear nothing yet: the sound hasn't caught up with you"
    _, _, r1 = heard(ch, tau1)
    if ok2 is not None and ok2[0]:
        _, _, r2 = heard(ch, tau2)
        return (f"it makes {f:,.0f} Hz  ·  you hear it twice: {f * r1[0]:,.0f} Hz leaving, "
                f"{f * r2[0]:,.0f} Hz arriving backwards")
    semis = 12 * math.log2(r1[0])
    return f"it makes {f:,.0f} Hz  ·  you hear {f * r1[0]:,.0f} Hz  ({semis:+.1f} semitones)"


def cells(c, n, ch, t):
    l = c.lit.reshape(H, 4, W, 2)
    bits = (l * BITS[None, :, None, :]).sum(axis=(1, 3))
    count = np.maximum(1, l.sum(axis=(1, 3)))
    rgb = (c.ink * c.lit[..., None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3)) / count[..., None]
    ch_ = np.where(bits > 0, 0x2800 + bits, 32).astype(np.uint16)
    solid = np.zeros((H, W), np.uint16)
    paint = np.zeros((H, W, 3))
    for row in (0, 33, 34, H - 2, H - 1):
        solid[row] = 32

    write(solid, paint, 0, 2, "D O P P L E R", GOLD * 0.85)
    v = ch["v"]
    speed = (f"{v:.0f} m/s  ·  {v * 3.6:.0f} km/h  ·  Mach {v / C:.2f}" if v else "standing still")
    write(solid, paint, 0, W - 2 - len(speed), speed, DIM)
    write(solid, paint, 33, 2, readout(ch, t), INK)
    write(solid, paint, 34, 2, "the pitch you hear, in semitones above or below the source's own", DIM)
    write(solid, paint, 35, 0, "+10", DIM)
    write(solid, paint, 40, 0, "-10", DIM)
    # How far apart the crests are in front of the source and behind it.
    f = TONE[ch["kind"]]
    if v == 0:
        spacing = f"crests {C / f:.2f} m apart in every direction"
    elif v < C:
        spacing = f"crests {(C - v) / f:.2f} m apart ahead of it, {(C + v) / f:.2f} m behind"
    else:
        spacing = "faster than its own waves: no crest can get ahead of it"
    write(solid, paint, 1, 2, spacing, DIM * 1.3)
    bt = boom_time(ch)
    if bt is not None and 0 <= t - bt < 1.2:
        write(solid, paint, 3, 2, "B O O M", np.array([255, 240, 200.]))
    lx, ly = to_screen(ch, 0.0, -ch["d"])
    write(solid, paint, int(min(ly, MAP_BOTTOM - 6) // 4) + 2, int(lx // 2) - 1, "you", GOLD)
    write(solid, paint, H - 2, 2, ch["name"].title(), GOLD)
    write(solid, paint, H - 1, 2, ch["lesson"], INK)

    ch_ = np.where(solid > 0, solid, ch_)
    rgb = np.where((solid > 0)[..., None], paint, rgb)
    # Each pass fades in and out, so the chapters meet in the dark.
    fade = min(1.0, t * 3 + 0.1, (ch["end"] - ch["start"] - t) * 2.5)
    return ch_, np.clip(rgb * max(0.0, fade), 0, 255).round().astype(np.uint8)


def image(n):
    """One frame in the player's five-byte cells: UTF-16 code unit, then RGB."""
    ch, rgb = frame(n)
    out = np.zeros((H, W), dtype=[("c", "<u2"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
    out["c"], out["r"], out["g"], out["b"] = ch, rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return out.tobytes()


if __name__ == "__main__":
    ch, rgb = frame(int(sys.argv[1]) % FRAMES if len(sys.argv) > 1 else 270)
    back = "\x1b[48;2;%d;%d;%dm" % tuple(BG.astype(int))
    for r in range(H):
        print(back + "".join("\x1b[38;2;%d;%d;%dm%s" % (*rgb[r, c], chr(ch[r, c])) for c in range(W))
              + "\x1b[0m")
