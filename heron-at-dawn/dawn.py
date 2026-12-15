"""Heron at Dawn's pictures: a tall pond at first light, 60 x 53 characters.

A great blue heron stands in the shallows while the sky warms. It watches,
coils its neck, strikes once, and comes up with a small fish. Twenty
seconds later it is watching again, and the loop has no seam.

    python dawn.py            # show frame 0 in a UTF-8 terminal with 24-bit color
    python dawn.py 245        # show frame 245 (of 600), just after the strike

Standard library only. Nothing here writes files; pack.py builds the package.

The scene is drawn on a Braille dot canvas (2 x 4 dots per cell), so
silhouettes get four times the vertical detail of the character grid while
each cell still carries a single color. Every motion repeats a whole number
of times per loop, or returns to its starting pose, so frame 600 would be
identical to frame 0.
"""
import math
import struct
import sys

W, H = 60, 53                   # cells. 60 x 53 exports at exactly twice its size
DW, DH = 2 * W, 4 * H           # Braille dots: 120 x 212
FPS = 30
LOOP = 20.0                     # seconds
FRAMES = int(FPS * LOOP)        # 600
BACKGROUND = (16, 20, 38)       # deep indigo, the sky before sunrise
HORIZON = 126                   # dot row where sky meets water

# Braille: the bit for the dot in column c (0-1) and row r (0-3) of a cell.
DOT_BITS = [[0x01, 0x02, 0x04, 0x40], [0x08, 0x10, 0x20, 0x80]]

# An 8 x 8 Bayer matrix for ordered dithering: each dot gets a threshold,
# spread so that any brightness lights an even scatter of dots. The sky and
# water are dithered with it, so dawn glows instead of banding.
BAYER = [[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
         [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
         [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
         [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]

STRIKE_T = 8.1                  # the second the beak hits the water
STRIKE_X, STRIKE_Y = 84, 148    # where it lands, in dots


def cycle(t, times=1):
    """An angle that goes round `times` whole turns per loop. Building every
    motion from these is what makes the 20 seconds repeat seamlessly."""
    return math.tau * times * t / LOOP


def mix(a, b, f):
    return tuple(x + (y - x) * f for x, y in zip(a, b))


def smooth(f):
    """Smoothstep easing: slow at both ends, like a muscle, not a motor."""
    f = max(0.0, min(1.0, f))
    return f * f * (3 - 2 * f)


class Canvas:
    """A dot canvas: a color and a lit/unlit flag for every Braille dot."""

    def __init__(self):
        self.color = [[BACKGROUND] * DW for _ in range(DH)]
        self.lit = [[False] * DW for _ in range(DH)]
        self.solid = [[False] * DW for _ in range(DH)]

    def dot(self, x, y, color, solid=False):
        if 0 <= x < DW and 0 <= y < DH:
            self.color[y][x] = color
            self.lit[y][x] = True
            self.solid[y][x] = solid

    def disc(self, cx, cy, r, color):
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.dot(x, y, color, solid=True)

    def ellipse(self, cx, cy, rx, ry, color, tilt=0.0):
        cos_t, sin_t = math.cos(tilt), math.sin(tilt)
        reach = max(rx, ry)
        for y in range(int(cy - reach), int(cy + reach) + 1):
            for x in range(int(cx - reach), int(cx + reach) + 1):
                dx, dy = x - cx, y - cy
                u = dx * cos_t + dy * sin_t
                v = -dx * sin_t + dy * cos_t
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                    self.dot(x, y, color, solid=True)

    def line(self, x0, y0, x1, y1, r, color):
        """A thick line: discs stamped along the segment."""
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
        for i in range(steps + 1):
            f = i / steps
            self.disc(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, r, color)

    def curve(self, p0, p1, p2, r0, r1, color):
        """A tapering quadratic Bezier curve: the heron's neck is one."""
        steps = 60
        for i in range(steps + 1):
            f = i / steps
            x = (1 - f) ** 2 * p0[0] + 2 * (1 - f) * f * p1[0] + f * f * p2[0]
            y = (1 - f) ** 2 * p0[1] + 2 * (1 - f) * f * p1[1] + f * f * p2[1]
            self.disc(x, y, r0 + (r1 - r0) * f, color)


def sky_color(y):
    """Dawn in four stops: indigo, violet, rose, and gold at the horizon."""
    stops = [(0.0, (22, 26, 56)), (0.45, (74, 58, 104)),
             (0.78, (196, 110, 96)), (1.0, (250, 186, 112))]
    f = y / HORIZON
    for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
        if f <= f1:
            return mix(c0, c1, (f - f0) / (f1 - f0))
    return stops[-1][1]


def draw_sky_and_water(cv, t):
    """Dithered gradient sky, a low sun, and water that mirrors both.

    The water is the sky flipped and darkened, with horizontal shimmer:
    each row is offset by a sine whose phase advances a whole number of
    turns per loop, so the reflection crawls without ever jumping.
    """
    # The sun sits right and a little higher than the fish's rise path
    # (the beak tip climbs near x=84), so the silver fish crosses darker
    # sky and water instead of merging with the sun and its reflection.
    sun_x, sun_y = 97, HORIZON - 22
    for y in range(DH):
        if y < HORIZON:
            base = sky_color(y)
            bright = 0.48 + 0.78 * (y / HORIZON) ** 1.4
        else:
            depth = (y - HORIZON) / (DH - HORIZON)
            base = mix(sky_color(HORIZON - 1 - int(depth * 60)), (14, 34, 44),
                       0.55 + 0.40 * depth)
            bright = 0.85 - 0.42 * depth
        for x in range(DW):
            glow = math.exp(-(((x - sun_x) / 19) ** 2 + ((y - sun_y) / 24) ** 2))
            shimmer = 0.0
            if y >= HORIZON:
                shimmer = 0.16 * math.sin(0.9 * x + 2.2 * y + cycle(t, 6))
                # the sun's reflection column, broken into dashes
                dash = math.sin(1.7 * y + cycle(t, 9) + 3 * math.sin(0.4 * x))
                if abs(x - sun_x) < 6 and dash > 0.25:
                    shimmer += 0.35 * (1 - abs(x - sun_x) / 6)
            level = bright + 0.42 * glow + shimmer
            if level * 64 > BAYER[y % 8][x % 8]:
                color = mix(base, (255, 214, 150), min(0.8, glow))
                cv.dot(x, y, tuple(min(255, c * (1.0 + 0.55 * level))
                                   for c in color))
    # the sun itself, half risen
    cv.disc(sun_x, sun_y, 8, (255, 226, 168))
    cv.disc(sun_x, sun_y, 5, (255, 240, 200))


def draw_treeline(cv, t):
    """A dark shore of trees across the horizon, with mist in front of it."""
    for x in range(DW):
        top = HORIZON - 7 - 4 * math.sin(0.11 * x + 1.0) \
            - 2.5 * math.sin(0.31 * x) - 3 * math.exp(-((x - 18) / 12) ** 2)
        for y in range(int(top), HORIZON + 3):
            cv.dot(x, y, (30, 48, 50), solid=True)
    # mist: pale dithered bands drifting a whole number of turns per loop
    for band in range(3):
        cy = HORIZON - 12 + band * 7
        for x in range(DW):
            drift = 6 * math.sin(cycle(t, 1) + band * 2.1)
            wobble = 1.6 * math.sin(0.08 * x + cycle(t, 2) + band)
            for y in range(int(cy + wobble - 2), int(cy + wobble + 3)):
                if (x + int(drift)) % 4 and 0 <= y < HORIZON - 9:
                    cv.dot(x, y, mix(cv.color[y][x], (240, 205, 180), 0.18))


def draw_reeds(cv, t):
    """Reeds at both edges, swaying as travelling waves: the bend grows
    with height, so the tips move most, like real stems in a breeze."""
    rng_positions = [3, 6, 9, 12, 15, 104, 108, 111, 114, 117]
    for i, x0 in enumerate(rng_positions):
        height = 62 + (i * 37) % 30
        phase = i * 1.37
        for s in range(height):
            f = s / height
            sway = 3.2 * f * f * math.sin(cycle(t, 3) + phase - 2.2 * f)
            x = x0 + sway
            y = 196 - s
            shade = 0.7 + 0.3 * f
            cv.disc(x, y, 1.1, tuple(c * shade for c in (52, 84, 58)))
        # cattail head on every other stem
        if i % 2 == 0:
            f = 0.82
            sway = 3.2 * f * f * math.sin(cycle(t, 3) + phase - 2.2 * f)
            cv.ellipse(x0 + sway, 196 - height * f, 1.8, 6, (96, 62, 40))


def draw_lilies(cv, t):
    """Lily pads low in the frame, bobbing a whole number of times."""
    pads = [(22, 192, 11), (96, 198, 13), (70, 204, 9), (40, 205, 8)]
    for i, (cx, cy, r) in enumerate(pads):
        bob = 0.8 * math.sin(cycle(t, 4) + i * 1.9)
        cv.ellipse(cx, cy + bob, r, r * 0.32, (38, 78, 54))
        cv.ellipse(cx - r * 0.3, cy + bob - 1, r * 0.55, r * 0.18, (54, 100, 66))
    # one small pink flower, opening toward the light
    fx, fy = 96, 193 + 0.8 * math.sin(cycle(t, 4) + 1.9)
    for dx, dy in [(-3, 0), (3, 0), (-1.5, -2.5), (1.5, -2.5), (0, -3.5)]:
        cv.disc(fx + dx, fy + dy, 2.0, (240, 160, 180))
    cv.disc(fx, fy - 1, 1.4, (250, 210, 110))


# The heron's pose over time: (second, head x, head y, beak angle in radians,
# neck control point). Between keys the pose eases with smoothstep, except
# the strike itself, which is fast on purpose. The last key is the first
# pose again, which is what closes the loop.
POSES = [
    (0.0, 66, 66, 0.30, (58, 84)),
    (4.5, 68, 76, 0.60, (60, 90)),     # watching something below
    (6.5, 57, 58, 0.15, (66, 78)),     # coiling back
    (7.6, 55, 56, 0.10, (67, 76)),     # held, still
    (STRIKE_T, 74, 128, 1.25, (64, 96)),   # the strike
    (8.8, 72, 120, 1.05, (63, 94)),    # head coming up, fish caught
    (10.5, 63, 72, -0.15, (58, 86)),   # fish held high
    (12.0, 61, 64, -0.60, (57, 82)),   # head tipped back, swallowing
    (14.0, 64, 66, 0.20, (58, 84)),    # settling
    (LOOP, 66, 66, 0.30, (58, 84)),
]


def pose(t):
    for (t0, *a), (t1, *b) in zip(POSES, POSES[1:]):
        if t0 <= t <= t1:
            f = (t - t0) / (t1 - t0)
            # the strike accelerates; everything else eases
            f = f * f if t1 == STRIKE_T else smooth(f)
            return (a[0] + (b[0] - a[0]) * f,
                    a[1] + (b[1] - a[1]) * f,
                    a[2] + (b[2] - a[2]) * f,
                    (a[3][0] + (b[3][0] - a[3][0]) * f,
                     a[3][1] + (b[3][1] - a[3][1]) * f))
    return POSES[0][1], POSES[0][2], POSES[0][3], POSES[0][4]


def draw_heron(cv, t):
    """The bird: slate body, white neck, black cap, dagger beak, stilt legs.

    Drawn back to front: far leg, tail, body, wing, neck, head, beak.
    A faint reflection is stamped into the water first, broken by shimmer.
    """
    hx, hy, angle, control = pose(t)
    breathe = 0.7 * math.sin(cycle(t, 5))
    body = (44, 100 + breathe)
    slate, dark, pale = (108, 124, 140), (72, 88, 106), (232, 234, 228)

    # reflection: dark vertical streaks under the body, wavering
    for i in range(26):
        x = 30 + i + 1.5 * math.sin(0.8 * i + cycle(t, 6))
        length = 20 - abs(i - 13)
        for y in range(150, 150 + max(4, length)):
            if (y + i) % 3:
                cv.dot(int(x), y, mix(cv.color[y][int(x)], (40, 54, 66), 0.55))

    # legs: two segments each, knees bent backward as birds' ankles are
    for hip, knee, foot in [((40, 112), (37, 132), (39, 154)),
                            ((50, 112), (53, 130), (51, 152))]:
        cv.line(*hip, *knee, 1.0, (52, 48, 44))
        cv.line(*knee, *foot, 0.9, (52, 48, 44))
        for toe in (-4, 0, 4):
            cv.line(foot[0], foot[1], foot[0] + toe, foot[1] + 2, 0.9, (52, 48, 44))

    # tail and body
    for i in range(16):
        f = i / 16
        cv.disc(30 - 9 * f, 96 - 4 * f + breathe, 5.5 * (1 - f) + 1.2, dark)
    cv.ellipse(body[0], body[1], 19, 13, slate, tilt=-0.12)
    cv.ellipse(body[0] - 2, body[1] + 1, 14, 8.5, dark, tilt=-0.18)   # wing
    cv.ellipse(body[0] + 6, body[1] + 6, 10, 6, mix(slate, pale, 0.35), tilt=-0.1)
    # shaggy chest plumes where neck meets body
    for i in range(4):
        cv.line(57 + i, 104 + breathe, 58 + i, 112 + breathe, 0.8, pale)

    # neck: an S-curve from the chest to the head
    cv.curve((56, 96 + breathe), control, (hx, hy), 4.6, 3.3, pale)
    cv.curve((54, 94 + breathe), (control[0] - 3, control[1]),
             (hx - 2, hy - 1), 2.2, 1.4, mix(pale, slate, 0.45))

    # head, black cap stripe, and the long yellow beak. The head and beak
    # are drawn a touch thick: at Braille resolution a thin shape's edge
    # cells flip between dotted and solid as it moves, and the silhouette
    # breaks up. A little extra width keeps those cells solid.
    cv.ellipse(hx, hy, 6.5, 4.6, pale, tilt=angle * 0.7)
    cv.ellipse(hx - 1, hy - 2.2, 5.5, 2.4, (30, 32, 40), tilt=angle * 0.7)
    tip = (hx + 21 * math.cos(angle), hy + 21 * math.sin(angle))
    # The beak tapers like the dagger it is: thick at the base so its
    # cells stay solid, thin at the tip so no stray solid block breaks
    # off beyond a dotted cell.
    base = (hx + 4 * math.cos(angle), hy + 4 * math.sin(angle) - 1)
    mid = ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2)
    cv.curve(base, mid, tip, 2.0, 0.6, (240, 190, 80))
    cv.line(hx + 4 * math.cos(angle), hy + 4 * math.sin(angle) + 1.4,
            tip[0] - 7, tip[1] - 0.5, 1.1, (214, 160, 64))
    cv.disc(hx + 2.5, hy - 0.8, 1.3, (250, 200, 70))       # eye
    cv.disc(hx + 2.5, hy - 0.8, 0.6, (16, 16, 20))

    # the fish: silver, wiggling, from the moment the head rises
    if 8.8 <= t <= 12.0:
        wiggle = 2.2 * math.sin(cycle(t, 40))
        fx, fy = tip[0] - 2, tip[1] + 5
        cv.ellipse(fx, fy, 5.5, 2.2, (206, 220, 226), tilt=0.5 + 0.12 * wiggle)
        cv.disc(fx - 6, fy + 2 + wiggle * 0.4, 2.0, (170, 190, 200))
        cv.disc(fx + 3.5, fy - 0.5, 0.7, (20, 24, 30))
    return tip


def draw_ripples_and_splash(cv, t):
    """Rings from the heron's feet, rings from the strike, and the splash.

    A ripple is an ellipse whose radius grows with age while its brightness
    fades: a wave packet spreading and losing energy. Droplets follow
    parabolas, as thrown water does.
    """
    def ring(cx, cy, r, color, strength):
        steps = max(24, int(r * 5))
        for i in range(steps):
            a = math.tau * i / steps
            x, y = cx + r * math.cos(a), cy + r * 0.30 * math.sin(a)
            if 0 <= int(x) < DW and 0 <= int(y) < DH and (i * 7) % 5:
                cv.dot(int(x), int(y),
                       mix(cv.color[int(y)][int(x)], color, strength))

    # gentle rings around the feet, two per loop each
    for foot_x, phase in [(39, 0.0), (51, 0.5)]:
        age = ((t / LOOP) * 2 + phase) % 1.0
        ring(foot_x, 155, 4 + 15 * age, (255, 220, 180), 0.35 * (1 - age))

    # the strike: splash droplets, then widening rings
    since = t - STRIKE_T
    if 0 <= since <= 1.1:
        for i in range(26):
            spread = ((i * 53) % 17 - 8) * 1.6
            speed = 26 + (i * 29) % 30
            x = STRIKE_X + spread * since * 1.6
            y = STRIKE_Y - speed * since + 95 * since * since
            cv.disc(x, y, 1.1, (235, 244, 248))
    if 0 <= since <= 7.0:
        for k in range(4):
            age = since - k * 0.55
            if age > 0:
                ring(STRIKE_X, STRIKE_Y + 3, 3 + 11 * age,
                     (255, 228, 190), max(0.0, 0.6 - 0.09 * age - 0.08 * k))


def draw_motes(cv, t):
    """A few midges drifting in the first light, each on its own Lissajous
    path with whole-number turns per loop, so they never jump."""
    for i in range(9):
        cx = 18 + (i * 41) % 84
        cy = 40 + (i * 29) % 70
        x = cx + 7 * math.sin(cycle(t, 2 + i % 3) + i * 2.3)
        y = cy + 5 * math.sin(cycle(t, 3 + i % 4) + i * 1.1)
        glow = 0.5 + 0.5 * math.sin(cycle(t, 7) + i * 2.7)
        if glow > 0.35:
            cv.disc(x, y, 0.9, mix((120, 110, 90), (255, 232, 180), glow))


def frame(n):
    """Frame n of the loop as a Canvas."""
    t = n / FPS
    cv = Canvas()
    draw_sky_and_water(cv, t)
    draw_treeline(cv, t)
    draw_reeds(cv, t)
    draw_ripples_and_splash(cv, t)
    draw_heron(cv, t)
    draw_lilies(cv, t)
    draw_motes(cv, t)
    return cv


def cells(cv):
    """Pack a Canvas into the player's cell bytes: a little-endian Braille
    character plus red, green and blue, per cell, row by row.

    A cell's color is the average of its lit dots, with one exception:
    when a drawn shape covers at least three of the eight dots, the color
    comes from the shape's dots alone. Averaging in the dithered sky
    washed out thin shapes -- the beak, the head's edge -- so their
    silhouettes broke up as they moved. Colored by the shape alone, an
    edge cell flips between block and dots in the same hue and holds
    together. Fewer than three shape dots (a mote, a reed tip) is not a
    shape worth recoloring the sky for, so those cells average normally.
    """
    out = bytearray()
    for cy in range(H):
        for cx in range(W):
            bits, total, count, solid, shape = 0, [0, 0, 0], 0, 0, [0, 0, 0]
            for r in range(4):
                for c in range(2):
                    x, y = cx * 2 + c, cy * 4 + r
                    if cv.lit[y][x]:
                        bits |= DOT_BITS[c][r]
                        for k in range(3):
                            total[k] += cv.color[y][x][k]
                        count += 1
                        if cv.solid[y][x]:
                            solid += 1
                            for k in range(3):
                                shape[k] += cv.color[y][x][k]
            if count:
                if solid >= 3:
                    rgb = tuple(max(0, min(255, round(v / solid)))
                                for v in shape)
                else:
                    rgb = tuple(max(0, min(255, round(v / count)))
                                for v in total)
                # Cells mostly covered by a drawn shape use a solid block:
                # the heron, reeds and treeline stay solid while the
                # dithered sky and water stay dotted.
                ch = 0x2588 if solid >= 5 else 0x2800 + bits
                out += struct.pack("<HBBB", ch, *rgb)
            else:
                out += struct.pack("<HBBB", 0x20, 255, 255, 255)
    return bytes(out)


def show(n):
    """Print one frame to a UTF-8 terminal with 24-bit color."""
    cv = frame(n)
    for cy in range(H):
        line = []
        for cx in range(W):
            bits, total, count = 0, [0, 0, 0], 0
            for r in range(4):
                for c in range(2):
                    x, y = cx * 2 + c, cy * 4 + r
                    if cv.lit[y][x]:
                        bits |= DOT_BITS[c][r]
                        for k in range(3):
                            total[k] += cv.color[y][x][k]
                        count += 1
            if count:
                r, g, b = (round(v / count) for v in total)
                line.append("\x1b[38;2;%d;%d;%dm%s" % (r, g, b, chr(0x2800 + bits)))
            else:
                line.append(" ")
        print("".join(line) + "\x1b[0m")


if __name__ == "__main__":
    show(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
