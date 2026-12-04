"""Thirty-Two Feet — the world. A whole organ at true size, and a camera that zooms out by octaves.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Everything here is measured in metres, and every pipe is as long as its note
needs (pipes.length). The camera starts on one 7.6 cm pipe and, chapter by
chapter, pulls back by about a factor of two, an octave of size, until the
cathedral fits on screen. The journey covers a factor of almost 200 in scale.

The pipes on each chest stand in the traditional order: C-side pipes on the
left, C#-side pipes on the right, the longest on the outside.
"""
import math

import numpy as np

from pipes import length
from score import BAR, BEAT, CHAPTERS, FRAMES

W, H = 130, 43
DW, DH = 2 * W, 4 * H                      # 260 x 172 Braille dots
VIEW_TOP, VIEW_BOTTOM = 4, 163             # the world shows between the header and the captions
VIEW_MID = (VIEW_TOP + VIEW_BOTTOM) / 2
TAU = 2 * math.pi

TIN = np.array([178, 190, 206.])
ZINC = np.array([140, 150, 166.])
OAK = np.array([118, 78, 44.])
WOOD_PIPE = np.array([156, 108, 60.])
COPPER = np.array([214, 136, 72.])
STONE = np.array([72, 74, 92.])
GOLD = np.array([255, 214, 120.])
CHEST = 3.0                                # the manual wind chest's top, in metres
PEDAL_CHEST = 0.6


class Canvas:
    """The screen as dots, drawn into in world metres through a camera."""

    def __init__(self, cx, cy, scale):
        self.cx, self.cy, self.s = cx, cy, scale
        self.lit = np.zeros((DH, DW), bool)
        self.ink = np.zeros((DH, DW, 3))

    def to_screen(self, x, y):
        return DW / 2 + (x - self.cx) * self.s, VIEW_MID - (y - self.cy) * self.s

    def dot(self, x, y, color, screen=False):
        sx, sy = (x, y) if screen else self.to_screen(x, y)
        r, c = int(round(sy)), int(round(sx))
        if VIEW_TOP <= r <= VIEW_BOTTOM and 0 <= c < DW:
            self.lit[r, c] = True
            self.ink[r, c] = np.clip(color, 0, 255)

    def line(self, x0, y0, x1, y1, color, screen=False, every=1):
        a = (x0, y0) if screen else self.to_screen(x0, y0)
        b = (x1, y1) if screen else self.to_screen(x1, y1)
        steps = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
        if steps > 4000:
            return
        for k in range(0, steps, every):
            f = k / max(1, steps - 1)
            self.dot(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, color, screen=True)

    def box(self, x0, y0, x1, y1, color, density=1.0, seed=0):
        """Fill a world rectangle. Density below 1 leaves a hashed texture."""
        ax, ay = self.to_screen(x0, y1)
        bx, by = self.to_screen(x1, y0)
        c0, c1 = max(0, int(math.floor(ax))), min(DW, int(math.ceil(bx)) + 1)
        r0, r1 = max(VIEW_TOP, int(math.floor(ay))), min(VIEW_BOTTOM + 1, int(math.ceil(by)) + 1)
        if c0 >= c1 or r0 >= r1:
            return
        if density >= 1:
            self.lit[r0:r1, c0:c1] = True
            self.ink[r0:r1, c0:c1] = color
            return
        rr, cc = np.mgrid[r0:r1, c0:c1]
        # The texture is fixed to the world, so it doesn't crawl as the camera moves.
        wx = np.floor((cc - DW / 2) / self.s * 40 + self.cx * 40)
        wy = np.floor((VIEW_MID - rr) / self.s * 40 + self.cy * 40)
        h = np.sin(wx * 12.9898 + wy * 78.233 + seed) * 43758.5453
        mask = (h - np.floor(h)) < density
        self.lit[r0:r1, c0:c1] |= mask
        self.ink[r0:r1, c0:c1][mask] = color

    def outline(self, x0, y0, x1, y1, color):
        for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            self.line(a, b, c, d, color)

    def visible(self, x0, y0, x1, y1):
        ax, ay = self.to_screen(x0, y1)
        bx, by = self.to_screen(x1, y0)
        return bx >= 0 and ax < DW and by >= VIEW_TOP and ay <= VIEW_BOTTOM


def diameter(metres, build):
    """Pipe width grows more slowly than its length (the pipe's scale)."""
    d = 0.06 * metres ** 0.85
    return d * (1.35 if build in ("stopped", "flute") else 1.0)


def flat(stop, build, keys, left, right, base, color, outer_first=True):
    """A row of pipes: C-side keys on the left half, C#-side on the right, longest outside."""
    c_side = sorted([k for k in keys if k % 2 == 0])
    cs_side = sorted([k for k in keys if k % 2 == 1], reverse=True)
    order = c_side + cs_side
    # A flat holding only one side spreads its pipes across the whole width.
    mid = right if not cs_side else (left if not c_side else (left + right) / 2)
    pipes = []
    for i, key in enumerate(order):
        half = len(c_side) if i < len(c_side) else len(cs_side)
        j = i if i < len(c_side) else i - len(c_side)
        side = -1 if i < len(c_side) else 1
        if side < 0:
            x = left + (mid - left) * (j + 0.5) / half
        else:
            x = mid + (right - mid) * (j + 0.5) / half
        metres = length(key, FEET[stop], "stopped" if build == "stopped" else "open")
        pipes.append(dict(stop=stop, build=build, key=key, x=x, base=base, length=metres,
                          width=diameter(metres, build), color=color))
    return pipes


FEET = {"Flageolet 2'": 2, "Octave 4'": 4, "Principal 8'": 8, "Gedackt 8'": 8,
        "Subbass 16'": 16, "Contrabass 32'": 32}


def build_case():
    """Every pipe on show, standing on its chest."""
    pipes = []
    pipes += flat("Flageolet 2'", "flute", range(48, 85), -0.42, 0.42, CHEST, TIN)
    pipes += flat("Octave 4'", "open", range(36, 73, 2), -1.55, -0.5, CHEST, TIN)
    pipes += flat("Octave 4'", "open", range(37, 73, 2), 0.5, 1.55, CHEST, TIN)
    pipes += flat("Principal 8'", "open", range(36, 61, 2), -3.4, -1.7, CHEST, TIN * 1.05)
    pipes += flat("Principal 8'", "open", range(37, 61, 2), 1.7, 3.4, CHEST, TIN * 1.05)
    pipes += flat("Gedackt 8'", "stopped", range(36, 61, 2), -4.5, -3.6, CHEST, WOOD_PIPE)
    pipes += flat("Gedackt 8'", "stopped", range(37, 61, 2), 3.6, 4.5, CHEST, WOOD_PIPE)
    pipes += flat("Subbass 16'", "stopped", range(36, 49, 2), -6.2, -5.0, PEDAL_CHEST, WOOD_PIPE * 0.9)
    pipes += flat("Subbass 16'", "stopped", range(37, 49, 2), 5.0, 6.2, PEDAL_CHEST, WOOD_PIPE * 0.9)
    pipes += flat("Contrabass 32'", "open", range(36, 45, 2), -8.6, -6.6, PEDAL_CHEST, ZINC)
    pipes += flat("Contrabass 32'", "open", range(37, 45, 2), 6.6, 8.6, PEDAL_CHEST, ZINC)
    for p in pipes:
        p["foot"] = min(0.35, 0.55 * p["length"]) * (0.6 if p["length"] > 5 else 1)
    return pipes


PIPES = build_case()
FEATURED = next(p for p in PIPES if p["stop"] == "Flageolet 2'" and p["key"] == 72)
# The Trompette en chamade: trumpets mounted flat, C side pointing left, C# side right.
CHAMADE = [dict(key=k, length=length(k, 8), y=2.5 - 0.05 * ((k - 36) // 2), side=-1 if k % 2 == 0 else 1)
           for k in range(36, 61)]


def pipe_top(p):
    return p["base"] + p["foot"] + p["length"]


# The camera for each chapter: (centre x, centre y, dots per metre). Within a
# chapter it keeps drifting back a little, and between chapters it glides.
SHOTS = [
    (FEATURED["x"], CHEST + FEATURED["foot"] + FEATURED["length"] * 0.55, 1250),   # I: one pipe
    (0.0, 3.75, 82),                                                              # II: 2' and 4'
    (0.0, 2.95, 26),                                                              # III: the manual chest
    (3.3, 3.55, 40),                                                              # IV: the Gedackt
    (0.0, 6.15, 120),                                                             # V: the Cornet
    (0.0, 3.1, 17.5),                                                             # VI: reeds and pedal
    (0.0, 5.7, 12.2),                                                             # VII: thirty-two feet
    (0.0, 13.2, 5.7),                                                             # VIII: the cathedral
]


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def camera(n):
    """Where the camera is on frame n: glide in the first beat and a quarter, then drift back."""
    i = next(k for k in range(len(CHAPTERS) - 1, -1, -1) if CHAPTERS[k][0] * BAR <= n)
    start = CHAPTERS[i][0] * BAR
    end = CHAPTERS[i + 1][0] * BAR if i + 1 < len(CHAPTERS) else FRAMES
    drift = 0.9 ** ((n - start) / (end - start))
    x, y, s = SHOTS[i]
    if i == 0:
        return x, y, s * drift
    px, py, ps = SHOTS[i - 1]
    ps *= 0.9
    g = ease((n - start) / (1.25 * BEAT))
    return px + (x - px) * g, py + (y - py) * g, math.exp(math.log(ps) + (math.log(s) - math.log(ps)) * g) * drift


def draw_building(c):
    """The stone church around the organ: piers, a pointed vault and a rose window."""
    if c.s > 70:
        return
    c.box(-30, -2, 30, 0, STONE * 0.55, density=0.35, seed=1)           # floor
    for side in (-1, 1):
        for x in (11.5, 19.5):
            c.box(side * x - 0.7, 0, side * x + 0.7, 17, STONE, density=0.45, seed=2)   # piers
        for k in range(60):                                              # pointed arches
            a = k / 59 * math.pi / 2
            c.dot(side * (11.5 - 11.5 * (1 - math.cos(a)) * 0.95), 17 + 11.5 * math.sin(a) * 1.05, STONE * 1.2)
            c.dot(side * (11.5 + 8 * (1 - math.cos(a))), 17 + 8 * math.sin(a), STONE)
    for k in range(18):                                                   # vault ribs
        f = k / 17
        c.line(-11.5 + 23 * f, 17, 0, 29, STONE * 0.7, every=3)
    cx, cy, r = 0.0, 19.3, 3.3                                            # rose window
    colors = [np.array(v) for v in ((200, 50, 60), (60, 90, 200), (60, 170, 110), (230, 180, 60))]
    for k in range(int(r * c.s * 7) + 1):
        a = TAU * k / (r * c.s * 7 + 1)
        c.dot(cx + r * math.cos(a), cy + r * math.sin(a), STONE * 1.4)
    for petal in range(12):
        a = TAU * petal / 12
        for t in np.linspace(0.25, 0.92, max(3, int(r * c.s))):
            for w in (-0.12, 0, 0.12):
                c.dot(cx + r * t * math.cos(a + w * (1 - t)), cy + r * t * math.sin(a + w * (1 - t)),
                      colors[petal % 4] * (0.7 + 0.3 * t))


def draw_case(c):
    """The oak case: the manual chest, the pedal chest and the tower caps."""
    c.box(-4.8, CHEST - 0.35, 4.8, CHEST, OAK, density=0.8, seed=3)
    c.box(-8.9, PEDAL_CHEST - 0.25, 8.9, PEDAL_CHEST, OAK * 0.9, density=0.8, seed=4)
    for side in (-1, 1):
        for x0, x1, top in ((6.4, 8.8, 11.0), (4.85, 6.35, 3.4)):
            c.outline(side * x0, PEDAL_CHEST, side * x1, top, OAK * 1.2)
            mid = side * (x0 + x1) / 2
            c.line(side * x0, top, mid, top + 0.6, OAK * 1.3)
            c.line(mid, top + 0.6, side * x1, top, OAK * 1.3)


def draw_console(c, n):
    """The console, the organist, and a visitor 1.75 m tall for scale."""
    if c.s > 120:
        return
    c.box(-0.75, 0, 0.75, 1.05, OAK * 0.8, density=0.7, seed=5)
    c.box(-0.65, 0.78, 0.65, 0.82, np.array([230, 226, 210.]))            # keys
    c.box(-0.65, 0.88, 0.65, 0.92, np.array([230, 226, 210.]))
    c.box(-0.9, 0, 0.9, 0.12, OAK * 0.6)                                   # pedalboard
    for side in (-1, 1):
        for k in range(6):
            c.dot(side * 0.7, 1.0 + 0.08 * k, GOLD * 0.7)                 # stop knobs
    c.box(-0.25, 0.45, 0.25, 0.5, OAK)                                     # bench
    body = np.array([60, 66, 88.])
    c.box(-0.18, 0.5, 0.18, 1.15, body)                                    # organist, seated
    c.box(-0.1, 1.15, 0.1, 1.38, np.array([220, 190, 160.]))
    vx = -2.2                                                              # the visitor
    c.box(vx - 0.18, 0.85, vx + 0.18, 1.48, np.array([120, 70, 70.]))
    c.box(vx - 0.1, 1.5, vx + 0.1, 1.75, np.array([220, 190, 160.]))
    for side in (-1, 1):
        c.line(vx + side * 0.08, 0, vx + side * 0.1, 0.85, np.array([70, 70, 90.]))
    c.line(vx + 0.18, 1.4, vx + 0.45, 1.75, np.array([120, 70, 70.]))      # pointing up


def draw_pipe(c, p, glow, n):
    """One pipe: conical foot, body, mouth, and a stopper if it's capped."""
    x, w, L = p["x"], p["width"], p["length"]
    foot_top = p["base"] + p["foot"]
    top = foot_top + L
    if not c.visible(x - w, p["base"], x + w, top + 0.4):
        return
    color = p["color"] * (0.62 + 0.55 * glow)
    if w * c.s < 1.5:
        c.line(x, p["base"], x, top, color)
    else:
        for k in range(6):                                                 # the foot narrows to the toe
            f = k / 5
            half = w / 2 * (0.25 + 0.75 * f)
            c.box(x - half, p["base"] + p["foot"] * f * 0.8, x + half, p["base"] + p["foot"] * (f * 0.8 + 0.2),
                  color * 0.85)
        c.box(x - w / 2, foot_top, x + w / 2, top, color, density=0.85 if w * c.s > 6 else 1, seed=p["key"])
        c.box(x - w * 0.32, foot_top, x + w * 0.32, foot_top + w * 0.28,
              GOLD * (0.25 + 0.75 * glow) if glow else np.array([20, 20, 28.]))   # the mouth
        if p["build"] == "stopped":
            c.box(x - w / 2 * 1.1, top, x + w / 2 * 1.1, top + w * 0.25, OAK * 1.3)
    if glow > 0.05 and p["build"] != "stopped":
        # Sound leaving the open top: a few dots of moving air.
        for k in range(4):
            phase = (n * 0.12 + k / 4 + p["key"] * 0.37) % 1
            c.dot(x + (k - 1.5) * w * 0.3, top + phase * max(w * 3, 6 / c.s), GOLD * glow * (1 - phase))


def draw_chamade(c, sounding_keys):
    """The Trompette en chamade: horizontal trumpets fanning out over the console."""
    for t in CHAMADE:
        glow = 1.0 if t["key"] in sounding_keys else 0.0
        root = t["side"] * 0.12
        for k in range(24):
            f = k / 23
            x = root + t["side"] * t["length"] * f
            half = 0.012 + 0.09 * f ** 3
            c.line(x, t["y"] - half, x, t["y"] + half, COPPER * (0.8 + 0.45 * glow) + 60 * glow)


def draw_cornet(c, key, glow):
    """The Cornet's five pipes for one key: 8', 4', 2 2/3', 2' and 1 3/5' long."""
    if c.s < 30:
        return
    base = 5.7
    c.box(-0.62, base - 0.08, 0.62, base, OAK * 1.1)
    for i, feet in enumerate((8, 4, 8 / 3, 2, 8 / 5)):
        metres = length(key, feet)
        x = -0.48 + i * 0.24
        p = dict(x=x, base=base, foot=0.08, length=metres, width=diameter(metres, "flute") * 1.4,
                 color=TIN, build="flute", key=key + i)
        draw_pipe(c, p, glow[i], 0)


def draw_featured(c, n, speaking):
    """At close range, the featured pipe shows its jet and the standing wave inside."""
    if c.s < 300:
        return
    p = FEATURED
    x, w = p["x"], p["width"]
    mouth = CHEST + p["foot"]
    top = mouth + p["length"]
    # This pipe stands out from its neighbours: a bright outline around it.
    c.outline(x - w / 2, mouth, x + w / 2, top, np.array([235, 240, 250.]))
    # The standing wave: for an open pipe the pressure swings most in the middle.
    # It is drawn slowed right down; the real thing swings thousands of times a second.
    for k in range(0, int(p["length"] * c.s), 2):
        y = mouth + k / c.s
        swing = math.sin(math.pi * (y - mouth) / p["length"]) * (0.55 + 0.45 * math.sin(n * 0.9))
        level = 1.0 if speaking else 0.3
        c.line(x - w * 0.42 * swing, y, x + w * 0.42 * swing, y, GOLD * (0.2 + 0.6 * swing) * level)
    # The jet: a sheet of air from the flue, flipping in and out of the upper lip.
    lip = mouth + w * 0.28
    for k in range(30):
        f = k / 29
        y = mouth - 0.002 + f * (lip - mouth + 0.002)
        sway = math.sin(n * 1.1 - f * 5) * f * w * 0.35 * (1 if speaking else 0.15)
        c.dot(x + sway, y, np.array([170, 220, 255.]) * (0.6 + 0.4 * speaking))
    # Wind rising through the foot from the chest below.
    for k in range(12):
        phase = (n * 0.08 + k / 12) % 1
        c.dot(x + math.sin(k * 2.3) * w * 0.2 * (1 - phase), CHEST + phase * p["foot"],
              np.array([120, 170, 230.]) * 0.8)
