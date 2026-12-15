"""Kelp Light's pictures: a tall column of sea, 60 x 53 characters, 30 frames a second.

Sunlight falls from the surface in slanting shafts and fades with depth.
Kelp sways with the swell. Every bubble that rises from the three vents in
the seabed is a note in score.py, born on its beat.

    python kelp.py            # show frame 0 in a UTF-8 terminal with 24-bit color
    python kelp.py 300        # show frame 300 (of 720)

Standard library only. Nothing here writes files; pack.py builds the package.

Every moving thing repeats a whole number of times per loop (see cycle()),
so frame 720 would be identical to frame 0 and the loop has no seam.
"""
import math
import random
import struct
import sys

import score

W, H = 60, 53                   # cells. 60 x 53 exports at exactly twice its size, 1080 x 1908
DW, DH = 2 * W, 4 * H           # Braille dots: each cell holds 2 x 4
BACKGROUND = (3, 10, 20)
SURFACE_ROWS = 2
SEABED = 48.6                   # the seabed's average height, in rows from the top

# Braille: the bit for the dot in column c (0-1) and row r (0-3) of a cell.
DOT_BITS = [[0x01, 0x02, 0x04, 0x40], [0x08, 0x10, 0x20, 0x80]]

# Quadrant blocks: each cell as 2 x 2 solid pixels. Bits: 1 top left,
# 2 top right, 4 bottom left, 8 bottom right. The kelp uses these, so it
# reads as solid against the dotted light.
QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"

# An 8 x 8 Bayer matrix for ordered dithering: each dot gets a threshold,
# spread so that any brightness lights an even scatter of dots.
BAYER = [[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
         [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
         [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
         [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]


def cycle(t, times=1):
    """An angle that goes round `times` whole turns per loop. Building every
    motion from these is what makes the 24 seconds repeat seamlessly."""
    return math.tau * times * t / score.LOOP


def water_color(depth):
    """The color of sunlight after travelling through `depth` of the column
    (0 at the surface, 1 at the seabed).

    Water absorbs red light fastest, green slower and blue slowest (the
    Beer-Lambert law: what is left falls off exponentially with distance).
    Over about 15 metres, white sunlight turns blue-green.
    """
    metres = 1 + 14 * depth
    sun = (255, 248, 230)
    absorb = (0.30, 0.060, 0.032)           # per metre, for red, green and blue
    return tuple(s * math.exp(-k * metres) for s, k in zip(sun, absorb))


def mix(a, b, f):
    return tuple(x + (y - x) * f for x, y in zip(a, b))


def rgb(c, scale=1.0):
    return tuple(max(0, min(255, round(v * scale))) for v in c)


class Rays:
    """Shafts of light: each is a soft band (a Gaussian across its width)
    that slants down to the right, away from a sun on the upper left. The
    shafts drift and brighten as the surface above them moves."""

    SLANT = 0.32                        # columns across per row down
    SHAFTS = [  # (column at the surface, width, drift, flicker turns per loop, phase)
        (4, 2.2, 3.0, 3, 0.0), (17, 3.0, 2.5, 2, 1.9), (29, 2.0, 3.5, 4, 4.1),
        (38, 3.4, 2.0, 3, 2.7), (48, 2.4, 3.0, 2, 5.3),
    ]

    def __init__(self, t):
        self.bands = []
        swell = 0.5 + 0.5 * math.cos(cycle(t, score.SWELLS))
        for x0, width, drift, flicker, phase in self.SHAFTS:
            x = x0 + drift * math.sin(cycle(t, 1) + phase)
            glow = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(cycle(t, flicker) + phase))
            self.bands.append((x, width, glow * (0.7 + 0.3 * swell)))

    def at(self, x, y):
        depth = y / (H - 1)
        light = 0.0
        for x0, width, glow in self.bands:
            w = width * (1 + 0.9 * depth)             # shafts widen as they fall
            d = (x - x0 - self.SLANT * y) / w
            light += glow * math.exp(-d * d)
        return light * math.exp(-1.3 * depth)


def ground(x):
    """Seabed height at column x, in rows from the top: a gentle swell of
    sand, with a mound of rock around each vent."""
    g = SEABED + 1.3 * math.sin(0.19 * x + 1.0) + 0.6 * math.sin(0.51 * x + 0.3)
    for v in score.VENTS:
        g -= 1.6 * math.exp(-((x - v) / 2.2) ** 2)
    return g


def caustics(x, y, t):
    """The bright net that a rippling surface focuses onto the seabed.

    Three waves crossing at different angles; where their sum is close to
    zero they reinforce into a thin bright line, so 1 - |sum| makes a net.
    """
    a = math.sin(0.55 * x + 0.9 * y + cycle(t, 3))
    b = math.sin(-0.38 * x + 1.3 * y + cycle(t, 4) + 2.0)
    c = math.sin(0.12 * x - 1.1 * y + cycle(t, 5) + 4.0)
    return max(0.0, 1 - abs(a + b + c) * 0.9) ** 3


class Kelp:
    """One stalk of kelp, drawn in quadrant blocks.

    The stalk bends with a travelling wave: the sway starts at the holdfast
    and takes time to climb, so the top lags behind the bottom (the -2.6u
    term). The sway grows with height (u ** 1.5), because the holdfast is
    anchored and the top floats free. Blades trail from the stalk on
    alternate sides.
    """

    def __init__(self, x, height, sway, phase, near):
        self.x, self.height, self.sway, self.phase, self.near = x, height, sway, phase, near

    def points(self, t):
        """Points on the stalk and its blades, as (x, y) in Braille dot
        units (2 x 4 per cell), where a step is the same distance across
        as down."""
        base_x = 2 * self.x
        base_y = 4 * ground(self.x) + 2
        length = 4 * self.height
        dots = []
        swing = cycle(t, score.SWELLS)
        for s in range(int(length)):
            u = s / length
            x = (base_x + 6 * u
                 + self.sway * u ** 1.5 * math.sin(swing - 2.6 * u + self.phase)
                 # A shorter wave travels up the stalk too, giving it an S-curve.
                 + 3.0 * u * math.sin(cycle(t, 2 * score.SWELLS) - 9 * u + self.phase))
            y = base_y - s
            width = 1 + 1.5 * (1 - u)                    # the stalk tapers to the top
            for k in range(int(width + 0.5)):
                dots.append((x + k, y))
            if s % 8 == 4 and u > 0.10:
                side = 1 if (s // 8) % 2 else -1
                # A blade is a leaf shape: its half-width follows a sine, wide
                # in the middle and pointed at the tip. A gas-filled float at
                # its base holds it up, so it rises out from the stalk; its
                # tip trails downstream, leaning the way the stalk moves.
                flow = math.cos(swing - 2.6 * u + self.phase)
                blade = 9 + 6 * u
                for q in range(1, int(blade)):
                    f = q / blade
                    bx = x + side * q * 0.75 + flow * q * 0.5
                    by = y - q * 0.55 + 2.5 * f * f
                    half = 1.8 * math.sin(math.pi * f)
                    for k in range(-int(half), int(half) + 1):
                        dots.append((bx, by + k))
        return dots

    def color(self, light, depth):
        # Golden-brown, glowing where a shaft of light passes through it,
        # and fading toward the water's own color with depth and distance.
        if not self.near:
            # Far stalks are silhouettes, tinted by the water between.
            return rgb(mix((34, 58, 52), water_color(depth), 0.35), 0.55 + 0.9 * light)
        lit = mix((112, 76, 28), (252, 208, 104), min(1.0, light * 1.25))
        return rgb(mix(lit, water_color(depth), 0.10 + 0.25 * depth), 1.05 - 0.35 * depth)


FOREST = [  # column, height in rows, sway in dots, phase, near
    Kelp(10, 36, 9, 0.8, False), Kelp(33, 25, 8, 2.9, False), Kelp(52, 31, 8, 5.0, False),
    Kelp(4, 44, 13, 0.0, True), Kelp(21, 31, 10, 1.4, True),
    Kelp(45, 39, 12, 4.2, True),
]


def snow():
    """Marine snow: specks of drifting organic matter. Each falls exactly
    one screen height per loop, so it is back where it started at the end."""
    rng = random.Random(score.SEED + 1)
    return [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, math.tau),
             rng.choice((1, 1, 2))) for _ in range(34)]


SNOW = snow()


def bubble_glyph(radius):
    if radius < 2.3:
        return "°"
    if radius < 3.1:
        return "o"
    if radius < 4.4:
        return "○"
    return "◯"


def bubbles(t):
    """Where each bubble is at time t: (column, row, glyph, color, shine).

    shine is how much the bubble lights the water around it: a bubble's
    surface reflects light like a tiny mirror (at a steep enough angle,
    total internal reflection sends all of it back), so bubbles sparkle.

    A bubble's age wraps around the loop (modulo LOOP), so one born near
    the end of the loop is still rising at the start of the next.
    """
    cells = []
    top = SURFACE_ROWS + 0.5
    for b in score.compose():
        age = (t - b["t"]) % score.LOOP
        start = ground(b["vent"]) - 1.2
        if age < b["rise"]:
            p = age / b["rise"]
            climb = p * (0.75 + 0.25 * p)          # speeds up as it leaves the vent
            y = start - (start - top) * climb
            # Rising bubbles of a few millimetres zigzag (a path instability).
            zig = 0.32 * b["radius"] * min(1.0, 4 * p)
            x = b["vent"] + zig * math.sin(math.tau * 1.4 * age + b["wobble"])
            # Boyle's law: as the pressure falls the bubble grows. 12 metres
            # of water is about 2.2 atmospheres, so the volume more than
            # doubles and the radius grows by about 30%.
            r = b["radius"] * (1 + 0.3 * climb)
            glint = max(0.0, 1 - age / 0.25)        # a flash as it is born and sings
            color = mix(mix((150, 215, 235), (235, 252, 255), climb), (255, 255, 255), glint)
            # A trail of tiny bubbles shed behind it, a row and a half below.
            if age > 0.3:
                trail = mix(water_color(y / (H - 1)), (210, 240, 250), 0.6)
                cells.append((x - 0.4 * zig * math.sin(math.tau * 1.4 * age + b["wobble"]),
                              y + 1.5, "·", trail, 0.0))
            cells.append((x, y, bubble_glyph(r) if age > 0.12 else "*", color, 0.5 + 0.9 * glint))
        elif age < b["rise"] + 0.45:
            # It breaks the surface: a spark, then a fading speck.
            after = age - b["rise"]
            ch = "*" if after < 0.15 else "·"
            cells.append((b["vent"], top, ch, rgb((255, 255, 250), 1 - 0.6 * after), 0.0))
    return cells


class Frame:
    """One picture: a 60 x 53 list of (character, (r, g, b))."""

    def __init__(self, n):
        t = n / score.FPS
        self.t = t
        rays = Rays(t)
        self.light = [[rays.at(x + 0.5, y + 0.5) for x in range(W)] for y in range(H)]
        self.bubbles = bubbles(t)
        for bx, by, _, _, shine in self.bubbles:
            # A soft halo, about two cells across, so the water glows round it.
            for y in range(max(0, int(by) - 2), min(H, int(by) + 3)):
                for x in range(max(0, int(bx) - 3), min(W, int(bx) + 4)):
                    d2 = ((x - bx) / 1.6) ** 2 + ((y - by) / 1.0) ** 2
                    self.light[y][x] += shine * math.exp(-d2)
        self.cells = [[(" ", BACKGROUND) for _ in range(W)] for _ in range(H)]
        self.draw_water()
        self.draw_kelp()
        self.draw_seabed()
        self.draw_snow()
        self.draw_bubbles()
        self.draw_surface()

    def brightness(self, x, y):
        """How many of a cell's eight dots to light: blue ambient light that
        fades quickly with depth, plus the shafts. Below a small threshold a
        cell stays dark, so the shafts glow against black water."""
        depth = y / (H - 1)
        b = 0.42 * math.exp(-4.0 * depth) + self.light[y][x]
        return max(0.0, min(1.0, (b - 0.10) / 0.9))

    def draw_water(self):
        for y in range(SURFACE_ROWS, H):
            depth = y / (H - 1)
            base = water_color(depth)
            for x in range(W):
                b = self.brightness(x, y)
                mask = 0
                for c in range(2):
                    for r in range(4):
                        if b * 64 > BAYER[(4 * y + r) % 8][(2 * x + c) % 8] + 0.5:
                            mask |= DOT_BITS[c][r]
                if mask:
                    self.cells[y][x] = (chr(0x2800 + mask), rgb(base, 0.45 + 0.85 * b))

    def draw_kelp(self):
        # Far stalks first, so near ones are drawn over them.
        for stalk in sorted(FOREST, key=lambda k: k.near):
            masks = {}
            for x, y in stalk.points(self.t):
                # Dot units to quadrants: the same across, half as many down.
                qx, qy = int(math.floor(x)), int(math.floor(y / 2))
                if 0 <= qx < 2 * W and 2 * SURFACE_ROWS <= qy < 2 * H:
                    cell = (qx // 2, qy // 2)
                    masks[cell] = masks.get(cell, 0) | (1 << (qx % 2 + 2 * (qy % 2)))
            for (x, y), mask in masks.items():
                color = stalk.color(self.light[y][x], y / (H - 1))
                self.cells[y][x] = (QUADRANTS[mask], rgb(color))

    def draw_seabed(self):
        """Sand, drawn with eighth blocks (▁ to █) so its edge sits between rows."""
        blocks = " ▁▂▃▄▅▆▇█"
        for x in range(W):
            g = ground(x + 0.5)
            rock = sum(math.exp(-((x + 0.5 - v) / 2.2) ** 2) for v in score.VENTS)
            for y in range(int(g), H):
                fill = 1.0 if y > g else (y + 1 - g)
                ch = blocks[max(0, min(8, round(fill * 8)))]
                if ch == " ":
                    continue
                depth = y / (H - 1)
                # Rock shows only near the top of each vent's mound.
                rocky = min(1.0, rock * 1.3) * max(0.0, 1 - (y - g) / 2.5)
                sand = mix((104, 92, 66), (34, 38, 44), rocky)
                glow = caustics(x, y, self.t) * (0.85 - 0.7 * min(1.0, rock))
                color = mix(mix(sand, water_color(depth), 0.30), (170, 225, 205), glow)
                # Darker further down, as the sand is further from the light.
                self.cells[y][x] = (ch, rgb(color, 0.62 - 0.07 * (y - g)))

    def draw_snow(self):
        for x0, y0, phase, size in SNOW:
            y = (y0 + H * self.t / score.LOOP) % H
            x = (x0 + 1.2 * math.sin(cycle(self.t, 2) + phase)) % W
            cx, cy = int(x), int(y)
            if cy < SURFACE_ROWS or cy >= ground(cx) - 1:
                continue
            depth = cy / (H - 1)
            ch = "·" if size == 1 else "∙"
            self.cells[cy][cx] = (ch, rgb(mix(water_color(depth), (200, 210, 200), 0.5), 0.9))

    def draw_bubbles(self):
        for x, y, ch, color, _ in self.bubbles:
            cx, cy = int(round(x)), int(round(y))
            if 0 <= cx < W and 0 <= cy < H:
                self.cells[cy][cx] = (ch, rgb(color))

    def draw_surface(self):
        """The underside of the surface, bright with the sky. Two ripples
        moving in opposite directions make its edge flicker."""
        for x in range(W):
            ripple = (math.sin(0.45 * x - cycle(self.t, 9)) +
                      0.7 * math.sin(0.83 * x + cycle(self.t, 7) + 1.3)) / 1.7
            sky = mix((120, 200, 215), (236, 252, 250), 0.5 + 0.5 * ripple)
            self.cells[0][x] = ("█", rgb(sky))
            ch = "▀" if ripple > 0.15 else "▔" if ripple > -0.45 else "·"
            self.cells[1][x] = (ch, rgb(sky, 0.85))


def cells(frame):
    """The frame as Lab Player bytes: per cell, a uint16 character and r, g, b."""
    out = bytearray()
    for row in frame.cells:
        for ch, (r, g, b) in row:
            out += struct.pack("<HBBB", ord(ch), r, g, b)
    return bytes(out)


def show(frame):
    """Print a frame with 24-bit ANSI color."""
    bg = "\x1b[48;2;%d;%d;%dm" % BACKGROUND
    for row in frame.cells:
        print(bg + "".join("\x1b[38;2;%d;%d;%dm%s" % (*c, ch) for ch, c in row) + "\x1b[0m")


if __name__ == "__main__":
    show(Frame(int(sys.argv[1]) if len(sys.argv) > 1 else 0))
