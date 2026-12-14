"""Redbird's pictures: a small red bird crosses the country in one day.

Standard library only. Every frame is computed from scratch from the
time and from the same events that synth.py plays, so the picture never
drifts from the sound:

  - the bird hops on each beat while perched, and beats its wings on the
    kick while flying,
  - each melody note leaves a small spark behind it in the air,
  - the equalizer under the scene is driven by the notes that are
    sounding, voice by voice.

    python redbird.py 240          # print frame 240 in a 24-bit color terminal

The landscape is generated from the same seed as the melody, so a new
seed gives a new journey with a new tune.
"""
import bisect
import math
import random
import sys

import score

W, H = 120, 44
SCENE = 38            # rows 0..37 are the landscape
CAPTION = 38          # chord name and bar dots
EQ_TOP, EQ_ROWS = 39, 5
BACKGROUND = (10, 12, 24)


# ------------------------------------------------------------------ helpers

def mix(a, b, f):
    return tuple(int(round(x + (y - x) * f)) for x, y in zip(a, b))


def scale(c, f):
    return tuple(max(0, min(255, int(round(x * f)))) for x in c)


def smooth(x):
    """Smoothstep: 0 below 0, 1 above 1, an S-curve between."""
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def hashed(*k):
    """A stable pseudo-random number in [0, 1) for a tuple of integers.

    Used as an ordered dither: each dot gets a fixed threshold, so the
    sky's glow fills in smoothly as it brightens instead of shimmering.
    """
    h = 2166136261
    for v in k:
        h = ((h ^ (v & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return h / 4294967296.0


# The day: (time as a fraction of the loop, zenith, horizon, far hills,
# near hills, ground). Colors are interpolated between these keyframes,
# and the last matches the first, so night runs straight into pre-dawn.
DAY = [
    (0.00, (14, 16, 44), (120, 70, 120), (52, 50, 92), (34, 38, 70), (24, 30, 50)),
    (0.12, (40, 60, 120), (250, 160, 110), (96, 92, 140), (52, 84, 88), (40, 70, 60)),
    (0.35, (70, 130, 200), (190, 225, 245), (120, 150, 190), (70, 140, 90), (56, 110, 60)),
    (0.62, (60, 100, 180), (255, 200, 120), (140, 120, 150), (90, 120, 70), (70, 96, 50)),
    (0.80, (50, 40, 110), (250, 110, 90), (110, 70, 120), (70, 60, 90), (50, 46, 66)),
    (1.00, (14, 16, 44), (120, 70, 120), (52, 50, 92), (34, 38, 70), (24, 30, 50)),
]


def day_colors(f):
    for a, b in zip(DAY, DAY[1:]):
        if f <= b[0]:
            k = (f - a[0]) / (b[0] - a[0])
            return [mix(x, y, k) for x, y in zip(a[1:], b[1:])]
    return list(DAY[-1][1:])


# ------------------------------------------------------------------ the bird
# Original sprites, facing right. Each row of characters has a matching row
# of color keys: r red, d dark red, k black mask, o orange beak, w eye,
# b brown legs, space for nothing.

BIRD_COLORS = dict(r=(226, 40, 46), d=(150, 22, 34), k=(28, 18, 22),
                   o=(255, 160, 60), w=(255, 240, 220), b=(120, 84, 60),
                   g=(250, 90, 80))

PERCHED = (
    ["   ▗▙  ",
     "  ▟█●▶ ",
     " ▟██▛  ",
     "▟▛▀▘   ",
     "  ││   "],
    ["   rr  ",
     "  rrko ",
     " drrr  ",
     "dddd   ",
     "  bb   "],
)

FLY_UP = (
    [" ▜▙   ▗▙  ",
     "  ▜▙▄▟█●▶ ",
     "▝▀▀▀██▛▘  "],
    [" dd   rr  ",
     "  ddrrrko ",
     "ddddrrrr  "],
)

FLY_MID = (
    ["      ▗▙  ",
     "  ▄▄▄▟█●▶ ",
     "▝▀▀▀██▛▘  "],
    ["      rr  ",
     "  dddrrko ",
     "ddddrrrr  "],
)

FLY_DOWN = (
    ["      ▗▙  ",
     "    ▄▟█●▶ ",
     "▝▀▀▜██▛▘  ",
     "   ▐▛     "],
    ["      rr  ",
     "    rrrko ",
     "ddddrrrr  ",
     "   dd     "],
)


def draw_sprite(grid, sprite, x, y, blink=False):
    chars, keys = sprite
    for j, (row, krow) in enumerate(zip(chars, keys)):
        for i, (ch, k) in enumerate(zip(row, krow.ljust(len(row)))):
            if ch == " " or k == " ":
                continue
            if ch == "●" and blink:
                ch, k = "━", "k"
            color = BIRD_COLORS.get(k, BIRD_COLORS["r"])
            put(grid, x + i, y + j, ch, color)


def put(grid, x, y, ch, color):
    if 0 <= x < W and 0 <= y < H:
        grid[y][x] = (ch, color)


# ------------------------------------------------------------------ the scene

class Journey:
    """Everything that does not change from frame to frame."""

    def __init__(self, **overrides):
        self.s, self.chords, self.events = score.compose(**overrides)
        s = self.s
        self.frames = score.frame_count(s)
        self.beat = score.beat_seconds(s)
        self.bar = 4 * self.beat
        self.music = s["bars"] * self.bar
        self.total = self.frames / score.FPS
        self.times = [e["t"] for e in self.events]
        self.plucks = [e for e in self.events if e["voice"] == "pluck"]
        rng = random.Random(s["seed"] * 7919 + 1)

        # Camera: the world scrolls past at up to `speed` cells a second.
        # It waits through the first bar, eases up to speed, and eases to
        # a stop at the end of the music. The scroll is the running sum of
        # that speed, taken in small steps.
        self.speed = 15.0
        steps = 8
        self.scroll = [0.0]
        x = 0.0
        for i in range(1, self.frames * steps + 1):
            t = i / (score.FPS * steps)
            x += self.velocity(t) / (score.FPS * steps)
            if i % steps == 0:
                self.scroll.append(x)

        # The world is a ring: the trip ends exactly one lap from where it
        # began, back at the same oak, so the last frame leads straight
        # into the first. The lap is rounded to a multiple of 4 cells so
        # every parallax layer also comes round a whole number of cells.
        lap = 4 * round(self.scroll[-1] / 4)
        self.scroll = [x * lap / self.scroll[-1] for x in self.scroll]
        self.lap = lap

        # Terrain: 1-D value noise (smoothly interpolated random heights,
        # three octaves), one profile per parallax layer. Each profile is
        # made periodic by cross-fading its start into its end.
        self.layers = []
        for depth, base, amp, wavelength in ((0.25, 17.5, 5.0, 26),
                                             (0.5, 11.0, 3.5, 18),
                                             (1.0, 4.5, 1.6, 22)):
            period = int(lap * depth)
            table = [rng.uniform(-1, 1) for _ in range(256)]
            blend = min(40, period // 3)
            raw = [base + amp * value_noise(table, x, wavelength)
                   for x in range(period + blend)]
            heights = [raw[x] if x >= blend else
                       raw[x + period] + (raw[x] - raw[x + period]) * smooth(x / blend)
                       for x in range(period)]
            self.layers.append((depth, heights))

        # The home oak, then scenery around the ring, placed by the seed.
        self.start_x = 20
        self.trees = [(self.start_x + 9, "oak")]
        x = self.start_x + 24
        while x < lap + self.start_x - 14:
            kind = rng.choice(("pine", "pine", "round", "house", "fence", "lamp"))
            self.trees.append((x, kind))
            x += rng.randint(7, 16)
        self.stars = [(rng.randrange(W), rng.randrange(SCENE // 2),
                       rng.random()) for _ in range(70)]

    def velocity(self, t):
        b, m = self.bar, self.music
        return self.speed * smooth((t - b) / (0.75 * b)) * (1 - smooth((t - (m - b)) / b))

    # -------------------------------------------------------- bird motion

    def bird_x(self, t):
        """Out to cruising position after take-off, back home to land."""
        b, m = self.bar, self.music
        cruise = 40
        lift = smooth((t - b) / b) - smooth((t - (m - b)) / b)
        return self.start_x + (cruise - self.start_x) * lift

    def bird_y(self, t):
        b, m = self.bar, self.music
        perch = self.ground_row(self.trees[0][0]) - 8 - 5
        # Cruising height swoops slowly, two bars per swoop.
        cruise = 10 + 2.5 * math.sin(2 * math.pi * (t - b) / (2 * b))
        up = smooth((t - b) / (0.6 * b))
        down = smooth((t - (m - 0.85 * b)) / (0.85 * b))
        y = perch + (cruise - perch) * up
        return y + (perch - y) * down

    def height(self, layer, x):
        """Height of a layer at a (fractional) position, wrapping round the ring."""
        heights = self.layers[layer][1]
        i = math.floor(x)
        f = x - i
        n = len(heights)
        return heights[i % n] * (1 - f) + heights[(i + 1) % n] * f

    def ground_row(self, world_x):
        return SCENE - int(self.height(2, int(world_x)))

    # -------------------------------------------------------- one frame

    def frame(self, n):
        t = n / score.FPS
        grid = [[(" ", BACKGROUND) for _ in range(W)] for _ in range(H)]
        day = min(1.0, t / self.total)
        zenith, horizon, far, near, ground = day_colors(day)
        scroll = self.scroll[n]

        self.draw_sky(grid, t, day, zenith, horizon)
        self.draw_sun(grid, day)
        for layer, color in enumerate((far, near, ground)):
            self.draw_ridge(grid, layer, scroll * self.layers[layer][0], color)
        self.draw_scenery(grid, scroll, day, ground)
        self.draw_sparks(grid, t, scroll)
        self.draw_bird(grid, t)
        self.draw_caption(grid, t)
        self.draw_eq(grid, t, horizon)
        return grid

    def draw_sky(self, grid, t, day, zenith, horizon):
        """The sky is Braille dots: denser and warmer near the horizon.

        Each Braille cell holds 2 x 4 dots, so the glow is dithered at
        eight times the cell resolution.
        """
        darkness = max(smooth((0.1 - day) / 0.1), smooth((day - 0.84) / 0.12))
        light = sum(zenith) / 400
        for y in range(SCENE):
            f = y / (SCENE - 1)
            color = mix(zenith, horizon, f ** 1.6)
            density = 0.05 + 0.7 * light + 0.4 * f ** 2
            for x in range(W):
                bits = 0
                for dy in range(4):
                    for dx in range(2):
                        if hashed(x * 2 + dx, y * 4 + dy, 5) < density:
                            bits |= BRAILLE[dy][dx]
                if bits:
                    grid[y][x] = (chr(0x2800 + bits), scale(color, 0.75 + 0.25 * f))
        # Stars come out when it is dark, and twinkle on their own phases.
        if darkness > 0.02:
            for sx, sy, ph in self.stars:
                x, y = sx, sy
                tw = 0.6 + 0.4 * math.sin(2 * math.pi * (t * 0.7 + ph))
                ch = "*" if ph > 0.92 else "·"
                put(grid, x, y, ch, scale((230, 230, 255), darkness * tw))

    def scroll_for(self, t):
        return self.scroll[min(len(self.scroll) - 1, int(t * score.FPS))]

    def draw_sun(self, grid, day):
        """The sun rises on the left, crosses the sky and sets on the right."""
        if not 0.06 < day < 0.9:
            return
        p = (day - 0.06) / 0.84
        cx = 8 + p * (W - 16)
        cy = 26 - 22 * math.sin(math.pi * p)
        warm = 1 - math.sin(math.pi * p)
        color = mix((255, 244, 200), (255, 150, 80), warm)
        r = 2.6
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - 2 * r) - 1, int(cx + 2 * r) + 2):
                bits = 0
                for dy in range(4):
                    for dx in range(2):
                        px = (x + (dx + 0.5) / 2 - cx) / 2
                        py = y + (dy + 0.5) / 4 - cy
                        if px * px + py * py < r * r:
                            bits |= BRAILLE[dy][dx]
                if bits and 0 <= y < SCENE:
                    put(grid, x, y, chr(0x2800 + bits), color)

    def draw_ridge(self, grid, layer, offset, color):
        """A hill line drawn with eighth blocks (▁▂▃▄▅▆▇█) for a smooth top."""
        for x in range(W):
            h = self.height(layer, offset + x)
            full = int(h)
            for k in range(full):
                y = SCENE - 1 - k
                if 0 <= y < SCENE:
                    grid[y][x] = ("█", color)
            part = int((h - full) * 8)
            y = SCENE - 1 - full
            if part and 0 <= y < SCENE and grid[y][x][0] != "█":
                grid[y][x] = (chr(0x2580 + part), color)

    def draw_scenery(self, grid, scroll, day, ground):
        lit = smooth((day - 0.7) / 0.12) + smooth((0.1 - day) / 0.1)
        trunk = scale(ground, 0.7)
        leaf = mix(ground, (40, 120, 70), 0.4)
        window = mix((60, 50, 40), (255, 200, 110), min(1.0, lit))
        for wx, kind, x in self.visible(scroll):
            g = self.ground_row(wx)
            if kind == "pine":
                for k, row in enumerate(("▲", "▟█▙", "▟███▙")):
                    for i, ch in enumerate(row):
                        put(grid, x - len(row) // 2 + i, g - 4 + k, ch, leaf)
                put(grid, x, g - 1, "┃", trunk)
            elif kind == "round":
                for k, row in enumerate(("▄██▄", "▀██▀")):
                    for i, ch in enumerate(row):
                        put(grid, x - 2 + i, g - 4 + k, ch, scale(leaf, 1.1))
                put(grid, x - 1, g - 2, "┃", trunk)
                put(grid, x - 1, g - 1, "┃", trunk)
            elif kind == "house":
                wall = mix(ground, (190, 160, 130), 0.5)
                roof = mix(ground, (150, 60, 50), 0.6)
                for i, ch in enumerate("▟███▙"):
                    put(grid, x - 2 + i, g - 3, ch, roof)
                for i in range(5):
                    put(grid, x - 2 + i, g - 2, "█", wall)
                    put(grid, x - 2 + i, g - 1, "█", wall)
                put(grid, x, g - 2, "▪", window)
            elif kind == "fence":
                for i in range(7):
                    put(grid, x - 3 + i, g - 1, "╋" if i % 3 == 0 else "━", scale(trunk, 1.4))
            elif kind == "lamp":
                put(grid, x, g - 1, "┃", scale(trunk, 1.3))
                put(grid, x, g - 2, "┃", scale(trunk, 1.3))
                put(grid, x, g - 3, "●", window)
            elif kind == "oak":
                crown = mix(ground, (60, 110, 60), 0.5)
                for k, row in enumerate(("   ▄▄██▄▄   ", " ▟████████▙ ", "████████████", "▝▀██▀▀▀▀██▀▘")):
                    for i, ch in enumerate(row):
                        if ch != " ":
                            put(grid, x - 6 + i, g - 18 + k, ch, crown)
                for k in range(g - 14, g):
                    put(grid, x - 1, k, "█", trunk)
                    put(grid, x, k, "█", trunk)
                # The branch the bird stands on.
                for i, ch in enumerate("━━━━━━━━┛"):
                    put(grid, x - 10 + i, g - 8, ch, scale(trunk, 1.3))

    def visible(self, scroll):
        """Scenery on screen, including what comes round again after a lap."""
        for wx, kind in self.trees:
            for lap in (0, self.lap):
                x = int(round(wx + lap - scroll))
                if -12 <= x <= W + 12:
                    yield wx, kind, x

    def draw_sparks(self, grid, t, scroll):
        """Each melody note leaves a spark where the bird was when it played.

        The spark stays put in the world, so it drifts back as the land
        scrolls on, and it rises and dims as the note fades.
        """
        for e in self.plucks:
            age = t - e["t"]
            if not 0 <= age < 1.8:
                continue
            spawn = self.scroll_for(e["t"]) + self.bird_x(e["t"])
            x = int(round(spawn - scroll)) - 1
            y = int(round(self.bird_y(e["t"]) + 1 - age * 4))
            hue = (e["pitch"] % 12) / 12
            color = scale(hue_color(hue), 1.0 - age / 1.8)
            ch = "*" if age < 0.25 else "•" if age < 0.8 else "·"
            if 0 <= y < SCENE:
                put(grid, x, y, ch, color)

    def draw_bird(self, grid, t):
        x = int(round(self.bird_x(t)))
        y = self.bird_y(t)
        phase = (t / self.beat) % 1.0
        flying = self.bar * 0.95 < t < self.music - 0.1
        if flying:
            # The wings beat down on every kick and the body lifts a little.
            sprite = FLY_DOWN if phase < 0.22 else FLY_MID if phase < 0.5 else FLY_UP
            y -= 0.7 * math.sin(math.pi * min(1.0, phase / 0.5))
            x -= 1
        else:
            sprite = PERCHED
            # A hop on every beat while perched.
            if phase < 0.3 and t < self.bar:
                y -= 1
        blink = (t % 3.1) < 0.12 or t > self.total - 0.6
        draw_sprite(grid, sprite, x, int(round(y)), blink)

    def draw_caption(self, grid, t):
        bar = min(self.s["bars"] - 1, int(t / self.bar))
        name = self.chords[bar]["name"]
        for i, ch in enumerate(name):
            put(grid, 2 + i, CAPTION, ch, (200, 170, 120))
        n = self.s["bars"]
        for i in range(n):
            ch = "●" if i == bar and t < self.music else "•" if i < bar or t >= self.music else "·"
            put(grid, W - 2 - 2 * (n - i), CAPTION, ch, (226, 40, 46) if i <= bar else (90, 80, 90))

    # -------------------------------------------------------- equalizer

    def draw_eq(self, grid, t, horizon):
        """Thirty bands from deep bass to treble, one per four columns.

        No FFT here: each sounding event adds energy to the bands near its
        pitch (and its overtones), shaped by an envelope that follows the
        synth's. Drums fill fixed bands: kick low, hats high.
        """
        levels = self.band_levels(t)
        for b, level in enumerate(levels):
            eighths = int(round(min(1.0, level) * EQ_ROWS * 8))
            color = hue_color(0.98 - 0.16 * b / len(levels))
            color = mix(color, horizon, 0.15)
            for row in range(EQ_ROWS):
                fill = eighths - row * 8
                y = EQ_TOP + EQ_ROWS - 1 - row
                if fill <= 0:
                    if row == 0:
                        for i in range(3):
                            put(grid, b * 4 + i, y, "▁", (40, 30, 40))
                    continue
                ch = "█" if fill >= 8 else chr(0x2580 + fill)
                shade = scale(color, 0.6 + 0.4 * row / EQ_ROWS)
                for i in range(3):
                    put(grid, b * 4 + i, y, ch, shade)

    def band_levels(self, t, bands=30):
        lo = bisect.bisect_left(self.times, t - 4.0)
        hi = bisect.bisect_right(self.times, t)
        energy = [0.0] * bands
        for e in self.events[lo:hi]:
            dt = t - e["t"]
            v, vel = e["voice"], e["vel"]
            if v in ("kick", "hat", "shaker", "tap"):
                spread = {"kick": (0, 5, 0.2, 1.4), "hat": (24, 30, 0.12, 0.7),
                          "shaker": (21, 28, 0.1, 0.35), "tap": (14, 22, 0.12, 0.6)}[v]
                a, b, decay, gain = spread
                g = gain * vel * math.exp(-dt / decay)
                for k in range(a, b):
                    energy[k] += g * (1 - abs((k - a) / (b - a) - 0.4))
                continue
            if v == "pad":
                env = smooth(dt / 0.35) * (1 - smooth((dt - e["dur"]) / 0.6))
                gain, overtones = 0.45, (1, 0.5, 0.3)
            elif v == "pluck":
                env = min(1.0, dt / 0.01) * math.exp(-dt / 0.3) * (1 - smooth((dt - e["dur"]) / 0.2))
                gain, overtones = 1.1, (1, 0, 0.5, 0, 0.3)
            else:  # bass
                env = math.exp(-dt / 1.2) * (1 - smooth((dt - e["dur"]) / 0.1))
                gain, overtones = 1.0, (1, 0.4, 0.15)
            if env <= 0:
                continue
            for h, amp in enumerate(overtones, 1):
                if amp:
                    center = band_of(score_hz(e["pitch"]) * h, bands)
                    for k in range(max(0, int(center) - 2), min(bands, int(center) + 3)):
                        energy[k] += gain * vel * amp * env * math.exp(-((k - center) / 1.1) ** 2)
        return [1 - math.exp(-1.3 * x) for x in energy]


def value_noise(table, x, wavelength):
    """Value noise: random values at evenly spaced points, eased between,
    with three octaves of finer detail added at half the strength each."""
    total, amp, wl = 0.0, 1.0, float(wavelength)
    for octave in range(3):
        p = x / wl + octave * 37.1
        i = int(p)
        f = smooth(p - i)
        total += amp * (table[i % len(table)] * (1 - f) + table[(i + 1) % len(table)] * f)
        amp *= 0.5
        wl /= 2.3
    return total / 1.75


BRAILLE = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


def score_hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def band_of(freq, bands):
    """Band index on a logarithmic scale from 40 Hz to 10 kHz."""
    return (math.log2(max(40.0, freq) / 40.0) / math.log2(10000 / 40.0)) * (bands - 1)


def hue_color(h):
    """A soft, bright color around the color wheel (h from 0 to 1)."""
    r = 0.5 + 0.5 * math.cos(2 * math.pi * (h + 0.0))
    g = 0.5 + 0.5 * math.cos(2 * math.pi * (h - 1 / 3))
    b = 0.5 + 0.5 * math.cos(2 * math.pi * (h - 2 / 3))
    return tuple(int(80 + 175 * c) for c in (r, g, b))


def cells(grid):
    """Pack a grid into the Lab Player's five-byte cells."""
    out = bytearray()
    for row in grid:
        for ch, (r, g, b) in row:
            out += ord(ch).to_bytes(2, "little") + bytes((r, g, b))
    return bytes(out)


if __name__ == "__main__":
    j = Journey()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 240
    for row in j.frame(n % j.frames):
        sys.stdout.write("".join("\x1b[38;2;%d;%d;%dm%s" % (c + (ch,)) for ch, c in row))
        sys.stdout.write("\x1b[0m\n")
