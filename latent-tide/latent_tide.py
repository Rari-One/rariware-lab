"""Latent Tide's pictures: what a machine dreams of when the terminal goes quiet.
60 x 53 characters, 30 frames a second, one seamless 26-second loop.

A dark-glass tide breathes under a pulsing cursor. Bright nodes lift out of
the water one by one, each on its own note, and link into a slowly turning
tower with a counter-turning core. Then the sky opens: electric-blue rain
falls into the tide, every bright drop landing on its pluck and ringing out
in widening ripples, while aurora curtains sweep the sky. In the fold the
rain turns to embers, the tower opens up and dissolves into stars and mist,
and the tide settles back into its first breath.

    python latent_tide.py          # show frame 0 in a UTF-8 terminal with 24-bit color
    python latent_tide.py 510      # show frame 510 (of 780): the downpour

Standard library only. Nothing here writes files; pack.py builds the package.
Every frame is computed from the time and from score.compose(), the same
events synth.py plays, so the picture cannot drift from the sound.
"""
import math
import struct
import sys

import score

W, H = 60, 53                 # cells. 60 x 53 exports at exactly twice its size, 1080 x 1908
BACKGROUND = (6, 9, 20)       # dark glass, #060914
HORIZON = 37                  # the first row of the tide
BEACON_X, BEACON_Y = 29, 36   # the cursor that keeps watch on the horizon
LOOP = score.LOOP
FALL = 0.7                    # seconds a bright drop takes to fall
RISE = 0.7                    # seconds a node takes to lift out of the tide

# The camera: pixels are 9 wide and 18 tall per cell, and a Braille dot
# is a 4.5-pixel square, two across and four down in every cell.
CX, PY0 = 29.5 * 9, 420.0     # where the tower's axis and middle land
DISTANCE, FOCAL, MIDDLE = 7.0, 690.0, 1.9

INK = (12, 20, 40)
FOG = (40, 72, 140)
HAZE = (36, 96, 160)
DEEP = (18, 38, 96)
CYAN = (56, 242, 255)
ICE = (214, 251, 255)
COBALT = (58, 112, 255)
SAPPHIRE = (30, 64, 170)
TEAL = (46, 226, 206)
VIOLET = (150, 96, 255)
MAGENTA = (226, 88, 232)
AMBER = (255, 178, 64)
GOLD = (255, 218, 130)
STARLIGHT = (192, 212, 255)
WHITE = (255, 255, 255)
HUES = dict(cyan=CYAN, sapphire=(110, 160, 255), violet=VIOLET, gold=GOLD)

# Braille: the bit for each dot, by column (0, 1) and row (0 to 3).
BRAILLE = ((0x01, 0x02, 0x04, 0x40), (0x08, 0x10, 0x20, 0x80))

# The acts as levels over the loop: (seconds, level), eased between. Each
# is the same at 0 and 26 s, so the last frame flows into the first.
SLEEP = [(0, 1), (5.5, 1), (8, 0.3), (20.5, 0.3), (24, 1), (26, 1)]
WAKE = [(0, 0), (6, 0), (9, 1), (20.5, 1), (24.5, 0), (26, 0)]
DOWNPOUR = [(0, 0), (13, 0), (14.2, 1), (19, 1), (21.5, 0), (26, 0)]
AURORA = [(0, 0), (13, 0), (15, 1), (19.5, 1), (23.5, 0), (26, 0)]
SWELL = [(0, 0), (13, 0), (14.5, 1), (19.5, 1), (23, 0), (26, 0)]
EMBERS = [(0, 0), (20, 0), (21.5, 1), (23.5, 0.7), (25.6, 0), (26, 0)]
CARRIER = [(0, 1), (5, 1), (8, 0), (21, 0), (24.5, 1), (26, 1)]
MIST = [(0, 0.6), (5, 0.5), (8, 0.35), (20.5, 0.35), (23, 1), (25, 0.75), (26, 0.6)]


# ------------------------------------------------------------------ helpers

def mix(a, b, f):
    f = max(0.0, min(1.0, f))
    return tuple(int(round(x + (y - x) * f)) for x, y in zip(a, b))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def level(points, t):
    """An act's level at time t, eased between its points."""
    t %= LOOP
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * ease((t - t0) / (t1 - t0))
    return points[-1][1]


def noise(*k):
    """A fixed pseudo-random number in [0, 1) for any tuple of integers
    (an FNV-1a hash). The same inputs always give the same value, so the
    stars, the mist and the rain never flicker by accident."""
    h = 0x811C9DC5
    for v in k:
        for byte in struct.pack("<i", int(v)):
            h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return (h >> 8) / 16777216.0


# A fixed threshold for every Braille dot, for ordered dithering: fog,
# haze, water and aurora light up the dots whose threshold is below their level.
DITHER = [[noise(sx, by, 3) for sx in range(2 * W)] for by in range(4 * H)]


def wave(t, cycles, phase=0.0):
    """A sine that repeats a whole number of times per loop."""
    return math.sin(2 * math.pi * cycles * t / LOOP + phase)


class Canvas:
    """One frame. Every cell keeps the brightest thing drawn into it.
    Lines, waves, rain and ripples go into a finer layer of Braille dots
    first; finish() turns each cell's dots into one Braille character."""

    def __init__(self):
        self.cells = [[(" ", BACKGROUND, 0.0)] * W for _ in range(H)]
        self.dots = {}

    def put(self, x, y, ch, color, light, bias=0.0):
        x, y = int(math.floor(x)), int(math.floor(y))
        if 0 <= x < W and 0 <= y < H and light > 0.02 and light + bias > self.cells[y][x][2]:
            # A gentle gamma lifts the dim end, so faint light still reads on a phone.
            rgb = mix(BACKGROUND, color, light ** 0.7) if light <= 1 else mix(color, WHITE, light - 1)
            self.cells[y][x] = (ch, rgb, light + bias)

    def dot(self, bx, by, color, light):
        ix, iy = int(math.floor(bx)), int(math.floor(by))
        if not (0 <= ix < 2 * W and 0 <= iy < 4 * H) or light < 0.03:
            return
        old = self.dots.get((ix, iy))
        if old is None:
            self.dots[(ix, iy)] = (light, color)
        else:
            # Where two lights cross they add up a little: interference,
            # capped so that a pile of faint lights never outshines the cursor.
            brighter = color if light > old[0] else old[1]
            self.dots[(ix, iy)] = (min(1.2, max(old[0], light) + 0.3 * min(old[0], light)), brighter)

    def line(self, p, q, c0, c1, l0, l1, fraction=1.0):
        """A line of dots from pixel p towards pixel q, shaded from (c0, l0) to (c1, l1)."""
        dx, dy = (q[0] - p[0]) * fraction, (q[1] - p[1]) * fraction
        steps = int(max(abs(dx), abs(dy)) / 4.5 * 1.3) + 1
        for s in range(steps + 1):
            f = s / steps
            g = f * fraction
            self.dot((p[0] + dx * f) / 4.5, (p[1] + dy * f) / 4.5,
                     mix(c0, c1, g), l0 + (l1 - l0) * g)

    def finish(self):
        cells = {}
        for (ix, iy), (light, color) in self.dots.items():
            key = (ix // 2, iy // 4)
            bits, best, rgb = cells.get(key, (0, 0.0, color))
            bits |= BRAILLE[ix % 2][iy % 4]
            if light > best:
                best, rgb = light, color
            cells[key] = (bits, best, rgb)
        for (x, y), (bits, light, color) in cells.items():
            self.put(x, y, chr(0x2800 + bits), color, light, 0.15)
        return [[(ch, rgb) for ch, rgb, _ in row] for row in self.cells]


# ------------------------------------------------------------------ the dream

class Dream:
    def __init__(self, **options):
        self.s, self.chords, self.events, self.story = score.compose(**options)
        self.frames = score.FRAMES
        self.nodes = self.story["nodes"]
        self.edges = self.story["edges"]
        self.drops = self.story["drops"]
        seed = self.s["seed"]
        r = lambda *k: noise(seed, *k)
        self.stars = []
        for i in range(96):
            hue = STARLIGHT if r(i, 4) < 0.78 else (184, 160, 255) if r(i, 4) < 0.9 else CYAN
            self.stars.append((int(r(i, 1) * W), 1 + int(r(i, 2) ** 1.35 * 31),
                               0.25 + 0.65 * r(i, 3) ** 2, 1 + int(r(i, 5) * 6), r(i, 6) * 6.283, hue))
        self.motes = [(2 + r(i, 11) * 54, 1 + int(r(i, 12) * 2), r(i, 13), r(i, 14) * 6.283,
                       VIOLET if i % 3 == 0 else CYAN) for i in range(44)]
        self.drizzle = []
        for i in range(260):
            t = 13.2 + r(i, 21) * 8.4
            if r(i, 22) < level(DOWNPOUR, t):
                self.drizzle.append((t, 1 + int(r(i, 23) * 56), 37 + int(r(i, 24) * 14),
                                     0.3 + 0.3 * r(i, 25), (SAPPHIRE, COBALT, VIOLET)[int(r(i, 26) * 3)]))
        self.embers = [(20.2 + r(i, 31) * 2.0, 3 + r(i, 32) * 49, 4 + r(i, 33) * 26,
                        0.9 + 1.3 * r(i, 34), r(i, 35) * 6.283,
                        (AMBER, AMBER, GOLD, VIOLET, CYAN)[int(r(i, 36) * 5)]) for i in range(56)]

    # The beacon pulses once a bar, on every ping.
    def beacon_level(self, t):
        phase = t % score.BAR
        pulse = min(1.0, phase / 0.07) * math.exp(-phase / 0.5)
        return (0.45 + 0.55 * pulse) * (0.6 + 0.4 * level(SLEEP, t)), pulse

    def draw_fog(self, c, t):
        """Depth fog over the horizon: an ordered dither of faint dots that
        thickens towards the water and swells into mist in the fold, with a
        low haze of light along the horizon around the beacon."""
        thick = level(MIST, t)
        glow, _ = self.beacon_level(t)
        for by in range(4 * 22, 4 * HORIZON):
            depth = ((by / 4 - 21) / 16) ** 1.8
            row = DITHER[by]
            for sx in range(2 * W):
                x = sx / 2
                f = depth * thick * (0.55 + 0.25 * math.sin(x / 3.4 + 2 * math.pi * 2 * t / LOOP)
                                     + 0.2 * wave(t, -3, x / 1.5))
                f += depth ** 2 * 0.5 * glow * math.exp(-((x - BEACON_X - 0.5) / 12) ** 2)
                if row[sx] < f * 0.32:
                    c.dot(sx, by, mix(FOG, HAZE, f), 0.22 + 0.4 * f)

    def draw_stars(self, c, t):
        wake = level(WAKE, t)
        sky = 1 - 0.45 * level(AURORA, t)
        for x, y, bright, cycles, phase, hue in self.stars:
            light = bright * (0.85 + 0.35 * wake) * (0.6 + 0.4 * wave(t, cycles, phase)) * sky
            ch = "+" if light > 0.6 else "·" if light > 0.26 else "."
            c.put(x, y, ch, hue, light, 0.05)

    def draw_aurora(self, c, t):
        """Aurora curtains: a bright hem that sways along the sky, with
        vertical rays of light rising from it through violet into magenta.
        The rays are lighter over the tower, so it stays clear."""
        a = level(AURORA, t)
        if a < 0.01:
            return
        for sx in range(2 * W):
            x = sx / 2
            hem = 15 + 3.2 * wave(t, 2, x / 6.4) + 1.4 * wave(t, -3, x / 2.1)
            band = 0.35 + 0.65 * (0.5 + 0.5 * wave(t, -2, x / 4.1 + 1.0)) ** 1.5
            ray = (0.5 + 0.5 * math.sin(sx * 1.31 + 2 * math.pi * 3 * t / LOOP + math.sin(sx * 0.23))) ** 2
            strength = a * band * (0.5 + 0.5 * min(1.0, abs(x - CX / 9) / 13))
            hem_by = int(hem * 4)
            c.dot(sx, hem_by, mix(TEAL, ICE, 0.35 * band), 0.5 + 0.5 * strength)
            if ray < 0.2:
                continue
            height = 4 * (3 + 10 * ray * band)
            for by in range(max(10, int(hem_by - height)), hem_by + 3):
                u = (hem_by - by) / height
                if u < 0:
                    light = strength * 0.45 * (1 + u * 4)
                    color = TEAL
                else:
                    light = strength * (0.3 + 0.7 * ray) * max(0.0, 1 - u) ** 1.2
                    color = mix(TEAL, VIOLET, u * 1.8) if u < 0.55 else mix(VIOLET, MAGENTA, (u - 0.55) * 2.2)
                if DITHER[by][sx] < 0.35 + 0.65 * ray:
                    c.dot(sx, by, color, 0.12 + 0.75 * light)

    def draw_drift(self, c, t):
        """Slow motes rising off the water, one or two trips a loop."""
        calm = 0.45 + 0.55 * level(SLEEP, t)
        for x0, cycles, phase, sway, hue in self.motes:
            f = (t * cycles / LOOP + phase) % 1
            y = HORIZON - 0.5 - f * 28
            x = x0 + 1.2 * wave(t, 2, sway)
            light = 0.85 * math.sin(math.pi * f) * calm
            if light > 0.5:
                c.put(x, y, "·", hue, light, 0.1)
            else:
                c.dot(x * 2, y * 4, hue, light)

    # The carrier: three slow sine traces above the horizon, the hum made
    # visible. They breathe with the tide while the machine sleeps and fade
    # out when it wakes. (base row, height, wavelength in cells, cycles per loop, color)
    TRACES = [(25.5, 1.3, 30, -1, VIOLET), (29.0, 1.0, 22, 1, COBALT), (32.2, 0.7, 16, 2, TEAL)]

    def draw_carrier(self, c, t):
        on = level(CARRIER, t)
        if on < 0.01:
            return
        breath = 0.75 + 0.25 * math.cos(2 * math.pi * t / score.BAR)
        glow, _ = self.beacon_level(t)
        for k, (base, height, length, cycles, color) in enumerate(self.TRACES):
            for sx in range(0, 2 * W):
                x = sx / 2
                y = base + height * breath * math.sin(2 * math.pi * (x / length + cycles * t / LOOP) + 2 * k)
                near = math.exp(-((x - BEACON_X - 0.5) / 10) ** 2)
                light = on * (0.42 + 0.12 * k + 0.4 * glow * near) * (0.75 + 0.25 * math.sin(x / 2.3 + k))
                if sx % 3 != 2:
                    c.dot(sx, y * 4, mix(color, ICE, 0.3 * near * glow), light)

    # The tide: six wave lines from the far horizon to the near water, each
    # (rows below the horizon, height in rows, wavelength in cells, and two
    # speeds as whole cycles per loop).
    LINES = [(0.2, 0.14, 12, 1, 2), (1.1, 0.2, 14, 1, 2), (2.3, 0.27, 17, 1, 3),
             (3.8, 0.35, 20, 2, 3), (5.6, 0.45, 24, 2, 4), (7.8, 0.56, 29, 2, 4),
             (10.4, 0.68, 34, 3, 5), (13.4, 0.82, 40, 3, 5)]

    def draw_tide(self, c, t):
        """The phosphor tide breathes once a bar and swells under the rain.
        The water between the lines is a faint, slowly moving dither, and
        the beacon lays a flickering path of light across it."""
        swell = 1 + 0.9 * level(SWELL, t)
        breath = 0.82 + 0.18 * math.cos(2 * math.pi * t / score.BAR)
        glow, _ = self.beacon_level(t)
        for by in range(4 * HORIZON + 4, 4 * H):
            row = DITHER[by]
            depth = (by / 4 - HORIZON) / 16
            for sx in range(2 * W):
                if row[sx] < 0.025 + 0.02 * wave(t, 2, sx / 5.4 + by / 3.2):
                    c.dot(sx, by, DEEP, 0.25 + 0.25 * depth)
        for k, (below, height, length, fast, slow) in enumerate(self.LINES):
            near = k / (len(self.LINES) - 1)
            base = HORIZON + below
            amp = height * swell * breath
            color = mix(COBALT, CYAN, near)
            for sx in range(2 * W):
                x = sx / 2 + 0.25
                y = base + amp * (0.7 * math.sin(2 * math.pi * (x / length + fast * t / LOOP) + k)
                                  + 0.3 * math.sin(2 * math.pi * (2.3 * x / length - slow * t / LOOP) + 2 * k))
                light = (0.5 + 0.45 * near) * (1 + 0.7 * glow * math.exp(-((x - 29.75) / (2.5 + 3 * near)) ** 2))
                c.dot(sx, y * 4, mix(color, ICE, 0.25 * glow * math.exp(-((x - 29.75) / 4) ** 2)), light)
                if k >= 2:
                    c.dot(sx, y * 4 + 1, color, light * 0.5)
                if k >= 5:
                    c.dot(sx, y * 4 + 2, DEEP, light * 0.3)
        frame = int(round(t * score.FPS))
        for by in range(4 * HORIZON + 4, 4 * H):
            fade = 1 - (by / 4 - HORIZON) / 15
            for sx in (2 * BEACON_X, 2 * BEACON_X + 1):
                if noise(sx, by, frame // 2) < 0.55 * glow * fade:
                    c.dot(sx, by, mix(CYAN, ICE, glow), 0.6 * glow * fade)

    def draw_beacon(self, c, t):
        """A terminal cursor as a lighthouse: a block that pulses on every
        ping, with a soft halo and a ring spreading out over the water."""
        glow, pulse = self.beacon_level(t)
        c.put(BEACON_X, BEACON_Y, "█", mix(CYAN, ICE, pulse), 0.55 + 0.55 * glow, 1.0)
        for by in range(4 * BEACON_Y - 1, 4 * BEACON_Y - 60, -1):
            up = (4 * BEACON_Y - by) / 60
            if noise(by, int(round(t * score.FPS)) // 3) < (1 - up) ** 1.5 * glow:
                c.dot(2 * BEACON_X + by % 2, by, mix(CYAN, ICE, pulse), 0.55 * glow * (1 - up))
        for by in range(4 * BEACON_Y - 18, 4 * BEACON_Y + 4):
            for sx in range(2 * BEACON_X - 20, 2 * BEACON_X + 22):
                d = math.hypot((sx - 2 * BEACON_X - 0.5) * 4.5, (by - 4 * BEACON_Y - 2) * 4.5) / 62
                a = glow * math.exp(-d * d)
                if DITHER[by][sx] < a * 0.75:
                    c.dot(sx, by, mix(CYAN, ICE, a), 0.25 + 0.6 * a)
        for p in self.story["pings"]:
            dt = (t - p) % LOOP
            if dt < 2.2:
                rx = 1 + 14 * (1 - math.exp(-dt / 0.8))
                light = 0.6 * math.exp(-dt / 0.6)
                for s in range(int(rx * 5) + 8):
                    a = math.pi * s / (int(rx * 5) + 7)
                    c.dot((BEACON_X + 0.5 + rx * math.cos(a)) * 2,
                          (HORIZON + 0.4 + 0.28 * rx * math.sin(a)) * 4, mix(CYAN, ICE, light), light)

    def project(self, node, t):
        """Where a node is at time t, in pixels, and how near it is (0 far,
        1 near), or None while it sleeps or after it has dissolved. A node
        rises out of the tide just before it ignites; in the fold the tower
        opens out and each node drifts up as it fades."""
        if t < node["on"] - RISE:
            return None
        x, y, z = node["pos"]
        grow = 1 + 0.25 * ease((t - score.FOLD) / 4.0)
        x, y, z = x * grow, (y - MIDDLE) * grow + MIDDLE, z * grow
        q = (t - node["off"]) / 1.6
        if q >= 1:
            return None
        if q > 0:
            y += 0.8 * q
            x, z = x * (1 + 0.35 * q), z * (1 + 0.35 * q)
        rise = ease((t - node["on"] + RISE) / RISE)
        y = -0.6 + (y + 0.6) * rise
        a = score.spin(t, node["group"])
        xr = x * math.cos(a) + z * math.sin(a)
        zr = -x * math.sin(a) + z * math.cos(a)
        depth = DISTANCE + zr
        px = CX + FOCAL * xr / depth
        py = PY0 - FOCAL * (y - MIDDLE) / depth
        return px, py, max(0.0, min(1.0, (1.6 - zr) / 3.2)), rise, max(0.0, q)

    def draw_structure(self, c, t):
        """The dreaming tower: edges grow from the earlier node to the later
        one once both have ignited, shaded by depth, and retract and fade as
        their nodes dissolve. Nodes flash as they ignite; memory nodes glow
        amber; the core is violet."""
        dim = 1 - 0.2 * level(DOWNPOUR, t)
        places = [self.project(n, t) for n in self.nodes]
        for i, j in self.edges:
            a, b = self.nodes[i], self.nodes[j]
            pa, pb = places[i], places[j]
            if pa is None or pb is None:
                continue
            start = max(a["on"], b["on"])
            if t < start:
                continue
            fade = 1 - ease((t - min(a["off"], b["off"])) / 0.6)
            if fade <= 0:
                continue
            if a["on"] > b["on"]:
                (a, pa), (b, pb) = (b, pb), (a, pa)
            core = a["group"] == "core"
            near0, near1 = pa[2], pb[2]
            far_c, near_c = (VIOLET, MAGENTA) if core else (COBALT, (150, 248, 255))
            c.line(pa, pb, mix(far_c, near_c, near0), mix(far_c, near_c, near1),
                   (0.45 + 0.55 * near0) * fade * dim, (0.45 + 0.55 * near1) * fade * dim,
                   ease((t - start) / 0.35) * (0.4 + 0.6 * fade))
        for n, p in zip(self.nodes, places):
            if p is None:
                continue
            px, py, near, rise, q = p
            x, y = px / 9, py / 18
            if t < n["on"]:
                # Rising: a bright node with a fading trail back to the water.
                for k in range(1, 7):
                    c.dot(px / 4.5, py / 4.5 + k * 1.5, CYAN, 0.5 * rise * (1 - k / 7))
                c.put(x, y, "•", ICE, 0.55 + 0.35 * rise, 0.6)
                continue
            flash = math.exp(-(t - n["on"]) / 0.25)
            if n["chime"] and t >= n["off"]:
                flash += 0.8 * math.exp(-(t - n["off"]) / 0.2)
            light = ((0.5 + 0.45 * near) * dim + 0.8 * flash) * (1 - q) * (0.94 + 0.06 * wave(t, 13, x))
            if n["memory"]:
                ch, color = "◆", mix(AMBER, GOLD, flash + 0.3 * near)
                light += 0.15
            elif n["group"] == "core":
                ch, color = ("●" if flash > 0.3 else "•"), mix(VIOLET, MAGENTA, near + flash)
            else:
                ch = "●" if flash > 0.3 else "•" if near > 0.3 else "·"
                color = mix(CYAN, ICE, near + flash)
            if q > 0.45:
                ch = "·"
            c.put(x, y, ch, color, light, 0.6)

    def draw_rain(self, c, t):
        """Electric-blue rain. Each bright drop falls for FALL seconds and
        lands on the water on the exact frame its pluck sounds; a fine,
        silent drizzle fills the downpour around it."""
        for i, d in enumerate(self.drops):
            dt = t - d["t"]
            hue = HUES[d["hue"]]
            if -FALL <= dt < 0:
                p = (dt + FALL) / FALL
                head = 1 + (d["row"] - 1) * p ** 1.25
                sx = 2 * d["x"] + i % 2
                for k in range(20):
                    light = (0.35 + 0.75 * d["vel"]) * (1 - k / 20) ** 1.4
                    c.dot(sx, head * 4 - k, mix(hue, ICE, 0.7 if k < 3 else 0.0), light)
                    if k < 6:
                        c.dot(sx + (1 if sx % 2 == 0 else -1), head * 4 - k, hue, light * 0.6)
            elif 0 <= dt < 0.2:
                c.put(d["x"], d["row"], "*" if dt < 0.1 else "+", mix(hue, ICE, 0.6),
                      1.3 * d["vel"] - 2 * dt, 0.7)
        for t_hit, x, row, light, hue in self.drizzle:
            dt = t - t_hit
            if -0.5 <= dt < 0:
                head = 2 + (row - 2) * (dt + 0.5) / 0.5
                for k in range(9):
                    c.dot(2 * x, head * 4 - k, hue, light * (1 - k / 9))
            elif 0 <= dt < 0.1:
                c.dot(2 * x, row * 4, mix(hue, ICE, 0.5), light * 1.5)

    def draw_ripples(self, c, t):
        """Every bright drop sends out two rings, flattened by perspective
        and larger nearer the viewer. Where rings cross they brighten."""
        for d in self.drops:
            dt = t - d["t"]
            if not 0 <= dt < 2.2:
                continue
            hue = HUES[d["hue"]]
            size = 0.55 + 0.6 * (d["row"] - HORIZON) / 13
            for delay, scale, strength in ((0.0, 1.0, 1.0), (0.28, 0.62, 0.7)):
                u = dt - delay
                if u < 0:
                    continue
                rx = (0.5 + 9 * (1 - math.exp(-u / 0.75))) * size * scale
                light = min(1.0, d["vel"] * 1.3) * math.exp(-u / 0.8) * strength
                if light < 0.06:
                    continue
                steps = int(rx * 7) + 10
                for s in range(steps):
                    a = 2 * math.pi * s / steps
                    y = d["row"] + 0.5 + 0.3 * rx * math.sin(a)
                    if y >= HORIZON:
                        c.dot((d["x"] + 0.5 + rx * math.cos(a)) * 2, y * 4,
                              mix(hue, ICE, math.exp(-u / 0.3)), light)

    def draw_embers(self, c, t):
        """In the fold the rain turns to embers that drift slowly down and
        go out before they reach the water."""
        glow = level(EMBERS, t)
        if glow < 0.01:
            return
        for t0, x0, y0, speed, phase, hue in self.embers:
            age = t - t0
            if age < 0:
                continue
            y = y0 + speed * age
            x = x0 + 1.4 * math.sin(2 * math.pi * age / 3.3 + phase)
            light = 1.1 * glow * min(1, age / 0.5) * (0.65 + 0.35 * math.sin(2 * math.pi * 1.3 * age + phase))
            light *= min(1, max(0, HORIZON - 1 - y) / 4)
            c.put(x, y, "•" if light > 0.62 else "·", hue, light, 0.3)

    def frame(self, n):
        t = n / score.FPS
        c = Canvas()
        self.draw_fog(c, t)
        self.draw_aurora(c, t)
        self.draw_stars(c, t)
        self.draw_drift(c, t)
        self.draw_carrier(c, t)
        self.draw_tide(c, t)
        self.draw_beacon(c, t)
        self.draw_structure(c, t)
        self.draw_rain(c, t)
        self.draw_ripples(c, t)
        self.draw_embers(c, t)
        return c.finish()


def cells(grid):
    """The frame as Lab Player bytes: per cell, a uint16 character and r, g, b."""
    out = bytearray()
    for row in grid:
        for ch, (r, g, b) in row:
            out += struct.pack("<HBBB", ord(ch), r, g, b)
    return bytes(out)


def show(grid):
    """Print a frame with 24-bit ANSI color."""
    bg = "\x1b[48;2;%d;%d;%dm" % BACKGROUND
    for row in grid:
        print(bg + "".join("\x1b[38;2;%d;%d;%dm%s" % (*c, ch) for ch, c in row) + "\x1b[0m")


if __name__ == "__main__":
    dream = Dream()
    show(dream.frame(int(sys.argv[1]) % dream.frames if len(sys.argv) > 1 else 0))
