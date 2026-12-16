"""Kingfisher's pictures: one day at a river pool, 60 x 53 characters, 30 frames a second.

A kingfisher watches from an overhanging branch. Every melody note is a
drop of dew that falls from the leaves and lands on the pool exactly when
you hear it. On the fifth bar the bird dives straight down, takes a fish,
bursts back out and knocks the fish against the branch before swallowing
it. At dusk the notes turn into fireflies. Along the riverbed, thirty reeds
grow and shrink with the music: an equalizer driven by the score.

    python kingfisher.py          # show frame 0 in a UTF-8 terminal with 24-bit color
    python kingfisher.py 330      # show frame 330 (of 750): the dive

Standard library only. Nothing here writes files; pack.py builds the package.
Every frame is computed from the time and from score.compose(), the same
events synth.py plays, so the picture cannot drift from the sound.
"""
import math
import struct
import sys

import score

W, H = 60, 53                 # cells. 60 x 53 exports at exactly twice its size, 1080 x 1908
BACKGROUND = (6, 9, 18)
WATER = 28                    # the row of the pool's surface
PERCH_X, PERCH_Y = 21, 13     # the perched bird's top-left cell
BRANCH_Y = 18
DIVE_X = 24                   # left cell of the diving sprite; its beak is at DIVE_X + 1
CATCH_DEPTH = 38              # the row where the beak closes on the fish
FALL = 0.7                    # seconds a dew drop takes to fall to the pool

QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
EIGHTHS = " ▁▂▃▄▅▆▇█"


# ------------------------------------------------------------------ helpers

def mix(a, b, f):
    return tuple(int(round(x + (y - x) * f)) for x, y in zip(a, b))


def scale(c, f):
    return tuple(max(0, min(255, int(round(x * f)))) for x in c)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def noise(*k):
    """A fixed pseudo-random number in [0, 1) for any tuple of integers
    (an FNV-1a hash). The same inputs always give the same value, so the
    leaves, the stars and the dither never flicker."""
    h = 0x811C9DC5
    for v in k:
        for byte in struct.pack("<i", int(v)):
            h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return (h >> 8) / 16777216.0


SHADES = " ░▒▓█"


def shade(cover, threshold, color):
    """A cell that covers about cover (0 to 1) of its area, in color: one of
    the five shade characters, chosen by an ordered dither between the two
    nearest so that in-between values come out as an even mix."""
    level = max(0.0, min(1.0, cover)) * (len(SHADES) - 1)
    k = int(level) + (1 if threshold < level - int(level) else 0)
    return SHADES[min(k, len(SHADES) - 1)], color


def ridge(x, seed, wavelength):
    """Smooth 1-D value noise: random heights at whole wavelengths, eased
    between, plus a finer octave."""
    total = 0.0
    for octave, (wl, amp) in enumerate(((wavelength, 0.7), (wavelength / 3, 0.3))):
        p = x / wl
        i = math.floor(p)
        total += amp * (noise(seed, octave, i) * (1 - ease(p - i)) + noise(seed, octave, i + 1) * ease(p - i))
    return total


# The day, as keyframes: (fraction of the loop, zenith, horizon, far bank,
# shallow water, deep water, leaves). The last row repeats the first, so the
# night runs straight into the next dawn and the loop has no seam.
DAY = [
    (0.00, (24, 32, 80), (80, 70, 130), (26, 36, 56), (44, 62, 110), (12, 18, 42), (30, 58, 58)),
    (0.10, (50, 60, 120), (255, 150, 120), (40, 50, 60), (90, 90, 130), (14, 28, 50), (50, 90, 60)),
    (0.30, (70, 140, 215), (190, 225, 245), (50, 96, 70), (70, 150, 170), (12, 50, 70), (70, 150, 70)),
    (0.55, (60, 120, 210), (210, 230, 240), (56, 104, 66), (80, 160, 170), (12, 54, 72), (80, 160, 70)),
    (0.70, (70, 90, 170), (255, 190, 110), (70, 80, 50), (170, 140, 100), (20, 40, 56), (110, 130, 50)),
    (0.82, (40, 34, 100), (230, 100, 100), (40, 36, 56), (110, 70, 100), (12, 20, 40), (50, 60, 50)),
    (0.92, (22, 28, 74), (64, 58, 116), (24, 32, 52), (40, 56, 104), (10, 16, 38), (28, 54, 56)),
    (1.00, (24, 32, 80), (80, 70, 130), (26, 36, 56), (44, 62, 110), (12, 18, 42), (30, 58, 58)),
]


def palette(f):
    for a, b in zip(DAY, DAY[1:]):
        if f <= b[0]:
            k = ease((f - a[0]) / (b[0] - a[0]))
            return [mix(x, y, k) for x, y in zip(a[1:], b[1:])]
    return list(DAY[-1][1:])


# ------------------------------------------------------------------ the bird
# Original sprites. Each row of characters has a matching row of color
# keys: b blue back, c dark blue wing, o orange, w white, k beak, f feet,
# s silver fish, e eye. A space draws nothing.

COLORS = dict(b=(40, 170, 235), c=(20, 96, 180), o=(245, 130, 40), w=(250, 244, 230),
              k=(84, 80, 92), f=(230, 70, 60), s=(205, 215, 225), e=(250, 250, 250))

PERCHED = (
    ["  ▗▅▅▖  ",
     " ▐█▓•▀▀▀",
     " ▐█▒▙   ",
     "  ▜██▌  ",
     "▗▛  ▘▘  "],
    ["  bbbb  ",
     " bboekkk",
     " cbwo   ",
     "  cooo  ",
     "cc  ff  "],
)

WITH_FISH = (
    ["  ▗▅▅▖  ",
     " ▐█▓•▀▀▀",
     " ▐█▒▙◂▆▶",
     "  ▜██▌  ",
     "▗▛  ▘▘  "],
    ["  bbbb  ",
     " bboekkk",
     " cbwosss",
     "  cooo  ",
     "cc  ff  "],
)

KNOCK = (               # head swung down: the fish hits the branch
    ["        ",
     "  ▗▅▅▖  ",
     " ▐██▓•▚ ",
     "  ▜██▙▝▚",
     "▗▛  ▘▘◂▆"],
    ["        ",
     "  bbbb  ",
     " cbboek ",
     "  coookk",
     "cc  ffss"],
)

DIVE = (                # wings folded, beak first
    ["▝▙▟▘",
     " ██ ",
     " ██ ",
     " ▜▛ ",
     " ▐▌ ",
     " ▝▘ "],
    ["cbbc",
     " bo ",
     " bo ",
     " bw ",
     " kk ",
     " kk "],
)

RISE = (                # beak up, fish across it, wings opening
    [" ▗▖ ",
     "◂▐▌▶",
     " ▟▙ ",
     " ██ ",
     "▗██▖",
     "▀▘▝▀"],
    [" kk ",
     "skks",
     " wb ",
     " ob ",
     "cobc",
     "cccc"],
)


def put(grid, x, y, ch, color):
    if 0 <= x < W and 0 <= y < H:
        grid[y][x] = (ch, color)


def light_up(grid, x, y, color, amount):
    """Brighten a cell toward color without changing its character. Spray
    and bubbles use this: a new character would bring the dark background
    with it and punch a hole in the water or the bank."""
    if 0 <= x < W and 0 <= y < H:
        ch, c = grid[y][x]
        grid[y][x] = ("▒" if ch == " " else ch, mix(c, color, amount))


def draw_sprite(grid, sprite, x, y, asleep=False, tint=1.0):
    chars, keys = sprite
    for dy, (row, krow) in enumerate(zip(chars, keys)):
        for dx, (ch, key) in enumerate(zip(row, krow)):
            if ch == " ":
                continue
            if key == "e" and asleep:
                ch = "▁"
            put(grid, x + dx, y + dy, ch, scale(COLORS[key], tint))


# ------------------------------------------------------------------ the piece

class Day:
    """Everything that does not change from frame to frame: the score,
    the story, the leaves, the far bank and the fish."""

    def __init__(self, **overrides):
        self.s, self.chords, self.events, self.story = score.compose(**overrides)
        self.frames = score.frame_count(self.s)
        self.loop = self.frames / score.FPS
        self.beat = 60.0 / self.s["bpm"]
        self.bar = 4 * self.beat
        seed = self.s["seed"]
        # The leafy fringe that hangs from the top, deepest near the trunk.
        self.fringe = [int(2 + 4 * ridge(x, seed + 1, 7) + 4 * max(0, 1 - x / 18)) for x in range(W)]
        # The far bank's tree line, in eighths of a row.
        self.bank = [int(8 * (21.5 + 5 * ridge(x, seed + 2, 9))) for x in range(W)]
        self.drops = [e for e in self.events if e["voice"] == "lead"]
        # Fish: (depth row, laps per loop, phase, direction). Whole laps per
        # loop, so every fish is back where it started when the loop ends.
        self.school = [(33, 1, 0.1, 1), (41, 2, 0.6, -1), (36, 1, 0.45, -1), (44, 1, 0.8, 1)]

    # ---------------------------------------------------------- one frame

    def frame(self, n):
        t = n / score.FPS
        f = t / self.loop
        zenith, horizon, bank, shallow, deep, leaf = palette(f)
        grid = [[(" ", BACKGROUND) for _ in range(W)] for _ in range(H)]
        self.draw_sky(grid, t, f, zenith, horizon)
        self.draw_bank(grid, bank)
        self.draw_water(grid, t, shallow, deep, horizon)
        self.draw_reeds(grid, t, f)
        self.draw_fish(grid, t)
        self.draw_tree(grid, t, leaf)
        self.draw_notes(grid, t, f)
        self.draw_bird(grid, t)
        self.draw_spray(grid, t, horizon)
        return grid

    def light(self, f):
        """How bright the day is, 0 at midnight to 1 at noon."""
        return 0.5 - 0.5 * math.cos(2 * math.pi * min(1.0, max(0.0, (f + 0.02) / 0.94)))

    def draw_sky(self, grid, t, f, zenith, horizon):
        """Sky as shade blocks (░ ▒ ▓ █). Each cell picks between the two
        nearest shades with a fixed threshold (an ordered dither), so the
        sky fills in smoothly as the light grows instead of shimmering."""
        day = self.light(f)
        sun = self.sun(f)
        for y in range(WATER):
            v = y / (WATER - 1)
            color = mix(zenith, horizon, v ** 1.4)
            for x in range(W):
                glow = 0.0
                if sun:
                    glow = max(0.0, 1 - math.hypot((x - sun[0]) * 0.5, y - sun[1]) / 6.0)
                cover = min(1.0, 0.3 + 0.62 * day * (0.6 + 0.4 * v) + glow)
                grid[y][x] = shade(cover, noise(x, y, 7),
                                   mix(color, (255, 236, 180), min(1.0, glow * 1.3)))
        # Stars, only while it is dark.
        dark = max(0.0, 1 - day * 3)
        if dark > 0:
            for k in range(26):
                x, y = int(noise(k, 1) * W), int(noise(k, 2) * 20)
                twinkle = 0.6 + 0.4 * math.sin(t * 3 + k)
                put(grid, x, y, "·" if k % 3 else "*", scale((230, 230, 255), dark * twinkle))
        if sun:                     # the disc: solid cells inside an ellipse,
            sx, sy = sun            # twice as wide in columns as in rows
            for y in range(int(sy) - 2, int(sy) + 3):
                for x in range(int(sx) - 3, int(sx) + 4):
                    if math.hypot((x - sx) * 0.5, y - sy) < 1.6 and y < WATER:
                        put(grid, x, y, "█", (255, 240, 190))

    def sun(self, f):
        """The sun climbs from the far bank on the right and sets on the left."""
        p = (f - 0.06) / 0.78
        if not 0 <= p <= 1:
            return None
        return 50 - 40 * p, 24 - 15 * math.sin(math.pi * p)

    def draw_bank(self, grid, color):
        """The far bank's trees, with eighth blocks for a soft top."""
        for x in range(W):
            top = self.bank[x]
            for y in range(top // 8, WATER):
                ch = "█" if y > top // 8 else EIGHTHS[8 - top % 8]
                grid[y][x] = (ch, scale(color, 0.85 + 0.15 * (y - top / 8) / 6))

    def ripples(self, t):
        """Every drop that has landed, as (column, age, strength)."""
        out = []
        for e in self.drops:
            age = t - e["t"]
            if 0 <= age < 1.6 and e["t"] / self.loop < self.story["dusk"]:
                out.append((self.note_x(e), age, 2.5))
        for key, strength in (("splash_in", 5.0), ("splash_out", 4.0)):
            age = t - self.story[key]
            if 0 <= age < 2.2:
                out.append((DIVE_X + 1.5, age, strength))
        return out

    def draw_water(self, grid, t, shallow, deep, sky):
        """The surface is a row of eighth blocks: small waves travel along it,
        and every landing drop sends a bump out each way (a ripple). Below,
        the water darkens with depth and light flickers near the top."""
        rings = self.ripples(t)
        for x in range(W):
            height = 4.6 + 1.1 * math.sin(0.55 * x + 2 * math.pi * 10 * t / self.loop)
            for cx, age, strength in rings:
                r = 1 + 9 * age
                for side in (-1, 1):
                    d = abs(x - (cx + side * r))
                    if d < 1.5:
                        height += strength * (1 - age / 2.2) * (1 - d / 1.5)
            # A ripple is a crest and a trough: the water dips just inside it.
            for cx, age, strength in rings:
                r = 1 + 9 * age
                for side in (-1, 1):
                    if abs(x - (cx + side * (r - 1.5))) < 1:
                        height -= 0.6 * strength * (1 - age / 2.2)
            level = max(1, min(8, int(height)))
            grid[WATER][x] = (EIGHTHS[level], mix(mix(shallow, sky, 0.5), (255, 255, 255), 0.25))
        for y in range(WATER + 1, H):
            v = (y - WATER) / (H - WATER)
            color = mix(shallow, deep, v ** 0.7)
            for x in range(W):
                caustic = 0.5 + 0.5 * math.sin(0.7 * x + 0.9 * y - 2 * math.pi * 6 * t / self.loop) \
                    * math.sin(0.33 * x - 0.5 * y + 2 * math.pi * 4 * t / self.loop)
                cover = 0.2 + 0.55 * (1 - v) + 0.25 * (1 - v) * caustic
                grid[y][x] = shade(cover, noise(x, y, 11), scale(color, 0.9 + 0.35 * (1 - v) * caustic))

    def draw_reeds(self, grid, t, f):
        """Thirty reeds, one per band from deep bass at the left to the
        highest hiss at the right. Each grows with the energy in its band."""
        levels = self.band_levels(t)
        bed = H - 2
        day = 0.6 + 0.4 * self.light(f)
        for x in range(W):           # pebbles on the riverbed
            ch = "▄▆▅▃"[int(noise(x, 5) * 4)]
            put(grid, x, bed + 1, "█", scale((70, 62, 54), day))
            put(grid, x, bed, ch, scale((96, 84, 70), day * (0.7 + 0.3 * noise(x, 6))))
        for band, level in enumerate(levels):
            x = 2 * band + 1
            tall = 2 + level * 11                     # in rows
            sway = int(round(0.6 * math.sin(t * 2.2 + band)))
            for k in range(int(tall)):
                y = bed - k
                lean = sway if k > tall * 0.6 else 0
                tip = k >= int(tall) - 1
                color = mix((40, 120, 60), (230, 210, 90), level if tip else level * 0.3)
                put(grid, x + lean, y, "╻" if tip and tall % 1 < 0.5 else "┃", scale(color, day))

    def fish_x(self, laps, phase, direction, t):
        span = W + 10
        p = (phase + direction * laps * t / self.loop) % 1.0
        return p * span - 5

    def draw_fish(self, grid, t):
        """Little silver fish, plus the one that swims in from the left to
        the point where the kingfisher will catch it."""
        for k, (row, laps, phase, direction) in enumerate(self.school):
            x = self.fish_x(laps, phase, direction, t)
            y = row + int(round(0.6 * math.sin(t * 1.7 + k)))
            body = "▶▆▆▸" if direction > 0 else "◂▆▆◀"
            for i, ch in enumerate(body):
                put(grid, int(x) + i, y, ch, (150, 170, 185))
        catch = self.story["catch"]
        if t < catch:
            x = DIVE_X - 2 + 5.5 * (t - catch)
            for i, ch in enumerate("▶▆▆▸"):
                put(grid, int(round(x)) + i, CATCH_DEPTH, ch, (205, 215, 225))

    def draw_tree(self, grid, t, leaf):
        """The trunk on the left, the branch the bird sits on and a fringe of
        leaves along the top, drawn with quadrant blocks so each cell holds
        four leaf pixels."""
        bark = scale(leaf, 0.55)
        bark = mix(bark, (70, 50, 36), 0.6)
        for y in range(H - 2):
            if y > WATER:
                break
            for x in range(3 - (y > 22)):
                put(grid, x, y, "█" if x < 2 else "▌", scale(bark, 0.8 + 0.2 * x))
        for x in range(2, 33):            # the branch, thinning toward its tip
            y = BRANCH_Y + (1 if x < 8 else 0)
            put(grid, x, y, "▀", bark)
        for x, ch in ((31, "▞"), (32, "▚"), (33, "▘"), (12, "▖"), (13, "▙")):
            put(grid, x, BRANCH_Y + (1 if ch in "▖▙" else -1), ch, leaf)
        sway = math.sin(2 * math.pi * 3 * t / self.loop)
        for x in range(W):
            depth = self.fringe[x]
            for y in range(depth):
                bits = 0
                for q in range(4):
                    edge = (y == depth - 1)
                    if noise(x, y, q, 3) < (0.55 if edge else 0.92):
                        bits |= 1 << q
                if bits:
                    shade = 0.75 + 0.35 * noise(x, y, 4) + 0.06 * sway * (y == depth - 1)
                    grid[y][x] = (QUADRANTS[bits], scale(leaf, shade))

    def note_x(self, e):
        """Low notes drop near the trunk, high notes far out over the pool."""
        return 6 + (e["pitch"] - 64) / 26 * 46

    def draw_notes(self, grid, t, f):
        """Each melody note is a drop of dew. It falls from the leaves FALL
        seconds early and lands on the pool on the note. After dusk the
        notes are fireflies instead, which light up on the note and fade."""
        for e in self.drops:
            x = int(round(self.note_x(e)))
            if e["t"] / self.loop < self.story["dusk"]:
                start = e["t"] - FALL
                if start <= t < e["t"]:
                    top = self.fringe[min(W - 1, max(0, x))]
                    p = (t - start) / FALL
                    y = top + (WATER - top) * p * p       # falling faster and faster
                    put(grid, x, int(y), "●", (200, 232, 255))
                    if p > 0.3:
                        put(grid, x, int(y) - 1, "·", (110, 150, 200))
            else:
                age = t - e["t"]
                if 0 <= age < 1.8:
                    y = int(9 + noise(int(e["t"] * 100), 9) * 13 - age * 1.5)
                    glow = math.exp(-age * 1.4)
                    if glow > 0.45:
                        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            put(grid, x + dx, y + dy, "·", mix((40, 50, 30), (200, 230, 90), glow))
                    put(grid, x, y, "●" if glow > 0.3 else "•",
                        mix((60, 80, 30), (250, 255, 150), glow))

    def draw_bird(self, grid, t):
        st, beat = self.story, self.beat
        last_bar = (self.s["bars"] - 1) * self.bar
        asleep = t < beat or t > last_bar + beat
        if t < st["crouch"]:
            dip = (t % beat) < 0.14 and self.bar <= t                 # a bob on every beat
            draw_sprite(grid, PERCHED, PERCH_X, PERCH_Y + dip, asleep)
        elif t < st["launch"]:
            draw_sprite(grid, PERCHED, PERCH_X, PERCH_Y + 1)            # crouch and lean
        elif t < st["splash_in"]:
            p = (t - st["launch"]) / (st["splash_in"] - st["launch"])
            beak = PERCH_Y + 3 + (WATER - PERCH_Y - 3) * p * p         # gravity: faster and faster
            draw_sprite(grid, DIVE, DIVE_X, int(beak) - 5)
        elif t < st["catch"]:
            p = (t - st["splash_in"]) / (st["catch"] - st["splash_in"])
            beak = WATER + (CATCH_DEPTH - WATER) * (1 - (1 - p) ** 2)  # the water slows it
            draw_sprite(grid, DIVE, DIVE_X, int(beak) - 5, tint=0.8)
        elif t < st["splash_out"]:
            p = (t - st["catch"]) / (st["splash_out"] - st["catch"])
            top = CATCH_DEPTH - 1 + (WATER - 1 - CATCH_DEPTH + 1) * p * p
            draw_sprite(grid, RISE, DIVE_X, int(top), tint=0.8)
        elif t < st["land"]:
            p = (t - st["splash_out"]) / (st["land"] - st["splash_out"])
            top = WATER - 1 + (PERCH_Y - WATER + 1) * (1 - (1 - p) ** 2)
            draw_sprite(grid, RISE, DIVE_X, int(top))
        elif t < st["swallow"]:
            knocking = any(0 <= t - k < 0.16 for k in st["knocks"])
            draw_sprite(grid, KNOCK if knocking else WITH_FISH, PERCH_X, PERCH_Y)
            if knocking:
                put(grid, PERCH_X + 7, BRANCH_Y, "*", (255, 240, 200))
        else:
            gulp = t - st["swallow"] < 0.2
            dip = (t % beat) < 0.14 and t < last_bar
            draw_sprite(grid, PERCHED, PERCH_X, PERCH_Y + (gulp or dip), asleep)

    def draw_spray(self, grid, t, sky):
        """Spray from each splash: droplets thrown up and pulled back down,
        and bubbles rising behind the bird while it is under water."""
        st = self.story
        for key, count in (("splash_in", 16), ("splash_out", 12)):
            age = t - st[key]
            if not 0 <= age < 0.9:
                continue
            for k in range(count):
                vx = (noise(k, 21, count) - 0.5) * 18
                vy = 6 + noise(k, 22, count) * 14
                x = DIVE_X + 1.5 + vx * age
                y = WATER - vy * age + 22 * age * age          # a parabola
                if y < WATER:
                    light_up(grid, int(x), int(y), (240, 248, 255), 0.85 - 0.6 * age)
        if st["splash_in"] <= t < st["splash_out"] + 0.6:
            for k in range(14):
                born = st["splash_in"] + k * 0.07
                age = t - born
                if age < 0:
                    continue
                if born < st["catch"]:
                    p = (born - st["splash_in"]) / (st["catch"] - st["splash_in"])
                    y0 = WATER + (CATCH_DEPTH - WATER) * (1 - (1 - p) ** 2) - 4
                else:
                    y0 = CATCH_DEPTH - 2
                y = y0 - age * 9
                x = DIVE_X + 1 + int(round(1.2 * math.sin(age * 9 + k)))
                if WATER < y < H - 3:
                    light_up(grid, x, int(y), (215, 245, 255), 0.75 if k % 2 else 0.55)

    # ---------------------------------------------------------- the reeds

    def band_levels(self, t, bands=30):
        """How loud each of thirty bands is at time t, from the score.

        Each sounding event adds energy at its fundamental and a few
        harmonics, shaped by an envelope like the instrument's. Bands are
        spaced evenly on a log scale from 40 Hz to 10 kHz, as the ear hears.
        """
        energy = [0.0] * bands
        spectra = dict(
            lead=((1, 1.0), (2, 0.5), (3, 0.35)), pad=((1, 0.25), (2, 0.12)),
            bass=((1, 1.0), (3, 0.2)), chirp=((1, 0.9),), dive=((1, 0.8), (3, 0.3)),
            rise=((1, 0.8), (3, 0.3)), bloop=((1, 0.6),))
        fixed = dict(kick=(55, 1.4, 0.12), hat=(8500, 0.8, 0.04), snap=(2600, 0.8, 0.07),
                     knock=(500, 1.0, 0.06), splash=(1800, 1.6, 0.35))
        for e in self.events:
            age = t - e["t"]
            if age < 0 or age > e["dur"] + 0.4:
                continue
            voice = e["voice"]
            if voice in fixed:
                freq, gain, decay = fixed[voice]
                width = 4.0 if voice == "splash" else 1.4
                amount = gain * e["vel"] * math.exp(-age / decay)
                self.spread(energy, freq, amount, width)
                continue
            freq = score.hz(e["pitch"])
            if voice == "dive":
                freq *= 2 ** (-3 * min(1.0, age / e["dur"]) ** 1.6)
            elif voice == "rise":
                freq *= 2 ** (2 * min(1.0, age / e["dur"]))
            env = math.exp(-age / 0.3) if voice != "pad" else 0.7
            if age > e["dur"]:
                env *= max(0.0, 1 - (age - e["dur"]) / 0.4)
            for harmonic, amp in spectra.get(voice, ((1, 0.5),)):
                self.spread(energy, freq * harmonic, amp * e["vel"] * env, 1.1)
        return [1 - math.exp(-1.2 * x) for x in energy]

    @staticmethod
    def spread(energy, freq, amount, width):
        bands = len(energy)
        center = math.log2(max(40.0, freq) / 40.0) / math.log2(10000 / 40.0) * (bands - 1)
        for k in range(max(0, int(center - 3 * width)), min(bands, int(center + 3 * width) + 1)):
            energy[k] += amount * math.exp(-((k - center) / width) ** 2)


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
    day = Day()
    show(day.frame(int(sys.argv[1]) % day.frames if len(sys.argv) > 1 else 0))
