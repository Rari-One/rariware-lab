"""Leadlight, the picture: a stained-glass window that moves.

A Lab Player cell holds one character in ONE color over ONE background color
shared by the whole piece. Stained glass has the same rule: each pane is a
single color, and everything between panes is dark lead. So the background is
the lead, and every character is a piece of glass.

Two steps per frame:
  1. paint()  draws the window at 360 x 640 samples: panes, and lead between.
  2. fit()    gives each cell the block character whose shape best matches the
              4 x 8 samples behind it. That keeps the lead lines thin and
              crisp, about twice as fine as the grid itself.

Needs NumPy. Run `python glass.py 46.25 still.ppm` to write one still.
"""
import math
import sys

import numpy as np

import score

SX, SY = 4, 8                                  # samples per cell; each is square on screen
W, H = score.COLS * SX, score.ROWS * SY        # 360 x 640
LEAD = np.array([11, 10, 17], np.float32)      # also the package background
BACKGROUND = "#0b0a11"
X, Y = np.meshgrid(np.arange(W, dtype=np.float32) + .5, np.arange(H, dtype=np.float32) + .5)
TAU = math.tau
SEA = 306.0                                    # resting height of the water
MIDDLE = W / 2


def rgb(*rows):
    return np.array(rows, np.float32)


def jitter(*keys):
    """A fixed pseudo-random number in 0..1 for a pane's address.

    Hand-made glass is never quite even. Hashing the address (instead of
    drawing random numbers in order) gives a pane the same shade every frame.
    """
    h = np.zeros_like(np.asarray(keys[0], np.float64))
    for i, k in enumerate(keys):
        h = h + np.asarray(k, np.float64) * (12.9898 + 65.233 * i)
    v = np.sin(h + 1.7) * 43758.5453
    return (v - np.floor(v)).astype(np.float32)


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Window:
    """A canvas with one drawing rule: every piece of glass gets a lead edge."""

    def __init__(self):
        self.px = np.empty((H, W, 3), np.float32)

    def pane(self, distance, color, lead=2.2, box=None):
        """Set a shape given its signed distance (negative inside)."""
        view = self.px if box is None else self.px[box]
        outer = np.clip(lead + .5 - distance, 0, 1)[..., None]
        inner = np.clip(.5 - distance, 0, 1)[..., None]
        view += (LEAD - view) * outer
        view += (color - view) * inner


def polygon(points, x, y):
    """Signed distance to a polygon: nearest edge, with the sign from crossings."""
    best = np.full(x.shape, 1e9, np.float32)
    inside = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        ex, ey = bx - ax, by - ay
        t = np.clip(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey + 1e-9), 0, 1)
        best = np.minimum(best, (x - ax - t * ex) ** 2 + (y - ay - t * ey) ** 2)
        if ay != by:
            inside ^= ((ay > y) != (by > y)) & (x < ex * (y - ay) / ey + ax)
    d = np.sqrt(best)
    return np.where(inside, -d, d)


def box_around(points, pad=6):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, x1 = max(0, int(min(xs) - pad)), min(W, int(max(xs) + pad) + 1)
    y0, y1 = max(0, int(min(ys) - pad)), min(H, int(max(ys) + pad) + 1)
    return (slice(y0, y1), slice(x0, x1)) if x0 < x1 and y0 < y1 else None


def shape(win, points, color, lead=2.2):
    box = box_around(points)
    if box:
        win.pane(polygon(points, X[box], Y[box]), color, lead, box)


# ------------------------------------------------------------------ the sky

# Glass colors by angle from the sun, in degrees: day, sunset band, night.
# The dawn side leans pink and gold, the dusk side amber and red.
ANGLES = np.array([0, 35, 62, 82, 100, 122, 148, 180], np.float32)
DAWN_GLASS = rgb((150, 222, 240), (88, 182, 232), (150, 200, 222), (255, 214, 140),
                 (250, 146, 140), (166, 92, 168), (62, 62, 152), (34, 44, 122))
DUSK_GLASS = rgb((150, 222, 240), (78, 170, 226), (222, 196, 150), (255, 176, 70),
                 (236, 92, 62), (150, 52, 104), (64, 48, 132), (34, 44, 122))
RINGS = np.array([0, 78, 122, 170, 222, 280, 344, 430], np.float32)
SECTORS = np.array([12, 18, 24, 30, 36, 40, 44])

_dx, _dy = X - MIDDLE, Y - SEA - 14
RADIUS = np.hypot(_dx, _dy)
THETA = np.arctan2(_dy, _dx)
RING = np.clip(np.searchsorted(RINGS, RADIUS.ravel(), side="right") - 1, 0, len(SECTORS) - 1).reshape(RADIUS.shape)
RING_GAP = np.minimum(RADIUS - RINGS[RING], RINGS[RING + 1] - RADIUS)


def sky_glass(from_sun):
    """Color for an angle from the sun, in turns -0.5..0.5 (positive = dawn side)."""
    degrees = np.abs(from_sun) * 360
    def look(table):
        return np.stack([np.interp(degrees, ANGLES, table[:, c]) for c in range(3)], -1)
    return np.where((from_sun > 0)[..., None], look(DAWN_GLASS), look(DUSK_GLASS)).astype(np.float32)


def lamp(turn):
    """Where a light sits on its oval path; turn 0 is the left horizon."""
    a = math.pi + turn * TAU
    return MIDDLE + 138 * math.cos(a), SEA + 14 + 216 * math.sin(a)


def paint_sky(win, t):
    """THE SKY IS A WHEEL: one disc of glass, turned once a day."""
    turn = t / score.SECONDS
    n = SECTORS[RING]
    # Polar grid: rings cut into sectors, every other ring staggered.
    a = (THETA / TAU + .5 - turn) * n + .5 * (RING % 2)
    k = np.floor(a)
    side = np.minimum(a - k, k + 1 - a) * TAU * RADIUS / n     # distance to the nearest cut
    middle = (k + .5 - .5 * (RING % 2)) / n
    from_sun = middle - np.round(middle)
    shade = jitter(np.mod(k, n), RING)
    color = sky_glass(-from_sun) * (.80 + .28 * shade)[..., None]
    win.px[:] = color
    # A lamp behind the glass: panes near the sun or moon let more light through.
    for (lx, ly), warm, reach in ((lamp(turn), rgb((96, 74, 30))[0], 105), (lamp(turn + .5), rgb((58, 66, 92))[0], 95)):
        glow = np.exp(-((X - lx) ** 2 + (Y - ly) ** 2) / (2 * reach * reach))
        win.px += np.round(glow * 9)[..., None] / 9 * warm
    edge = np.clip(np.minimum(side, RING_GAP) - 1.0, 0, 1)[..., None]
    win.px[:] = LEAD + (win.px - LEAD) * edge


def make_stars():
    rng = np.random.default_rng(7)
    stars = []
    while len(stars) < 30:
        angle, radius = rng.uniform(-.20, .20), rng.uniform(95, 345)
        if all(math.hypot(radius - r, 330 * (angle - a) * 5) > 44 for a, r, _ in stars) and \
                not (abs(angle) < .045 and 150 < radius < 290):
            stars.append((angle, radius, rng.uniform(5, 9)))
    return stars


STARS = make_stars()


def paint_stars(win, t, plucks):
    for i, (angle, radius, size) in enumerate(STARS):
        a = math.pi + TAU * (t / score.SECONDS + .5 + angle)
        x, y = MIDDLE + radius * math.cos(a), SEA + 14 + radius * math.sin(a)
        if y > SEA + 10:
            continue
        r = size + 4 * plucks[i % 6]                            # harp notes make them flare
        points = []
        for j in range(8):
            q = r if j % 2 == 0 else r * .42
            points.append((x + q * math.sin(j * TAU / 8), y - 1.25 * q * math.cos(j * TAU / 8)))
        shape(win, points, rgb((255, 244, 196))[0], 1.6)


def paint_sun(win, x, y, t):
    if y > SEA + 80:
        return
    for j in range(16):                                         # rays, alternately long and short
        a = j * TAU / 16 + t * TAU / score.SECONDS * 2
        reach, half = (72, .17) if j % 2 == 0 else (58, .17)
        pts = [(x + 38 * math.cos(a - half), y + 38 * math.sin(a - half)),
               (x + reach * math.cos(a), y + reach * math.sin(a)),
               (x + 38 * math.cos(a + half), y + 38 * math.sin(a + half))]
        shape(win, pts, rgb((255, 206, 74), (250, 150, 46))[j % 2])
    d = np.hypot(X - x, Y - y)
    win.pane(d - 34, rgb((255, 232, 130))[0])
    win.pane(d - 19, rgb((255, 250, 206))[0], 1.8)


def paint_moon(win, x, y):
    if y > SEA + 80:
        return
    d = np.hypot(X - x, Y - y)
    angle = np.arctan2(Y - y, X - x) / TAU * 14
    cut = np.minimum(angle % 1, 1 - angle % 1) * TAU * d / 14
    halo = np.where((np.floor(angle) % 2 == 0)[..., None], rgb((120, 140, 214))[0], rgb((90, 108, 190))[0])
    win.pane(np.maximum(d - 58, 1.4 - cut), halo)
    win.pane(d - 41, rgb((236, 238, 224))[0])
    # Three darker pieces for the lunar seas, kept inside the disc.
    for ox, oy, r in ((-13, -10, 13), (12, 4, 10), (-8, 17, 8)):
        win.pane(np.hypot(X - x - ox, Y - y - oy) - r, rgb((190, 198, 208))[0], 1.6)


# ------------------------------------------------------------------ the sea

BANDS = 10
TOPS = np.cumsum([0, 24, 26, 28, 31, 34, 37, 40, 43, 46])
WATER = rgb((112, 214, 200), (74, 194, 194), (48, 170, 186), (36, 146, 176), (30, 122, 164),
            (28, 102, 152), (26, 84, 138), (26, 70, 124), (26, 58, 110), (24, 48, 98))


def heave(x, t):
    """Extra lift where the whale leaves and re-enters: a decaying ripple."""
    lift = 0
    for when, where, size in ((score.BREACH, 66, 16), (score.SPLASH, 292, 26), (score.SPLASH + .9, 300, 14)):
        age = t - when
        if -.35 < age < 7:
            swell = math.exp(-max(age, 0) * .75) * smooth(-.35, .1, age)
            far = np.abs(x - where)
            lift = lift + size * swell * np.cos(far / 26 - age * 5) * np.exp(-far / (50 + 45 * max(age, 0)))
    return lift


def wave_top(band, x, t):
    """TRAVELING WAVES: whole numbers of cycles per minute, so they loop."""
    q = TAU * t / score.SECONDS
    size = 7.5 * .86 ** band
    way = 1 if band % 2 == 0 else -1
    y = SEA + TOPS[band]
    y = y + size * np.sin(TAU * x / (210 - 6 * band) - way * q * (11 - band // 2) + band * 1.9)
    y = y + size * .45 * np.sin(TAU * x / 97 + way * q * (15 - band) + band * .7)
    return y - heave(x, t) * .72 ** band


def paint_sea(win, t):
    turn = t / score.SECONDS
    day = .5 + .5 * math.sin(TAU * turn)                        # 1 at noon, 0 at midnight
    low = math.exp(-((turn - .5) / .09) ** 2)                   # dusk
    early = math.exp(-(min(turn, 1 - turn) / .09) ** 2)         # dawn
    lights = ((lamp(turn), rgb((255, 214, 130))[0]), (lamp(turn + .5), rgb((190, 206, 255))[0]))
    for band in range(BANDS):
        top = wave_top(band, X[0], t)[None, :]
        below = Y - top
        if band + 1 < BANDS:
            below = np.minimum(below, wave_top(band + 1, X[0], t)[None, :] - Y)
        rows = slice(max(0, int(top.min()) - 4), H if band == BANDS - 1 else int(top.max()) + 110)
        x, y = X[rows], Y[rows]
        # Cuts slide along the band. It travels a whole number of panes per loop.
        wide, count = 46 + 5 * band, 14 - band // 2
        way = 1 if band % 2 == 0 else -1
        s = (x + .35 * way * (y - top)) / wide - way * turn * count + band * .37
        k = np.floor(s)
        cut = np.minimum(s - k, k + 1 - s) * wide
        shade = jitter(np.mod(k, count), np.full_like(k, band + 20))
        base = WATER[band] * (.42 + .58 * day) + rgb((6, 12, 40))[0] * (1 - day)
        # Warm light fades to violet with depth. Mixing orange straight into
        # teal would pass through gray, because they are near-opposite colors.
        deep = min(1, band / 4)
        for strength, warm in ((low, rgb((240, 116, 66))[0]), (early, rgb((255, 158, 128))[0])):
            glow = warm + (rgb((112, 78, 158))[0] - warm) * deep
            base = base + (glow - base) * (.92 * strength * .84 ** band)
        color = base * (.80 + .36 * shade)[..., None]
        for (lx, ly), tint in lights:                           # a broken path of light on the water
            if ly < SEA + 30:
                center = lx + (jitter(np.mod(k, count), np.full_like(k, band + 50)) - .5) * 46
                near = np.exp(-((((k + .5 - band * .37 + way * turn * count) * wide) - center) / (30 + 7 * band)) ** 2)
                near = near * float(smooth(SEA + 30, SEA - 60, ly)) * .62 * .87 ** band
                color = color + (tint - color) * near[..., None]
        distance = np.maximum(1.9 - below[rows], np.where(below[rows] > 0, 1.2 - cut, 1.9 - below[rows]))
        area = below[rows] > -3 if band == 0 else below[rows] > -1
        view = win.px[rows]
        alpha = np.clip(.5 - distance, 0, 1)[..., None]
        view[:] = np.where(area[..., None], LEAD + (color - LEAD) * alpha, view)


# ---------------------------------------------------------------- the whale

LENGTH = 236.0
# Where the nose is, and when. The body follows the path the nose has taken,
# so it bends by itself: straight on a glide, arched over a leap.
GLIDE = [(3, -120, 520), (7, 20, 500), (11, 150, 474), (15, 290, 486), (19, 440, 520), (23, 600, 540), (27, 800, 560)]
LEAP = [(37, -150, 900), (40, -90, 720), (42.4, -26, 560), (44, 26, 402), (45, 66, 300), (45.6, 108, 210),
        (46.25, 180, 166), (46.9, 252, 206), (47.5, 292, 300), (48.4, 324, 420), (49.8, 352, 580), (52, 392, 860), (54, 420, 1100)]


def trace(keys, step=1 / 60):
    """Catmull-Rom spline through timed points, then arc length along it."""
    k = np.array(keys, np.float64)
    t = np.arange(k[0, 0], k[-1, 0], step)
    i = np.clip(np.searchsorted(k[:, 0], t, side="right") - 1, 0, len(k) - 2)
    slope = np.gradient(k[:, 1:], k[:, 0], axis=0)
    span = (k[i + 1, 0] - k[i, 0])[:, None]
    u = ((t - k[i, 0])[:, None]) / span
    p = ((2 * u**3 - 3 * u**2 + 1) * k[i, 1:] + (u**3 - 2 * u**2 + u) * span * slope[i]
         + (3 * u**2 - 2 * u**3) * k[i + 1, 1:] + (u**3 - u**2) * span * slope[i + 1])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    return t, p, s


PATHS = [trace(GLIDE), trace(LEAP)]
BODY_U = np.array([0, .02, .06, .14, .26, .40, .55, .70, .82, .91, 1.0])
BACK = np.array([0, 11, 18, 26, 31, 31, 25, 16, 10, 6, 4])
BELLY = np.array([0, 10, 19, 29, 34, 29, 19, 11, 7, 5, 4])
BACK_GLASS = rgb((92, 132, 196), (70, 108, 178), (112, 154, 212), (62, 96, 166))


def paint_whale(win, t, path, moonlit):
    times, points, along = path
    if not times[0] < t < times[-1]:
        return
    nose = np.interp(t, times, along)
    knots = np.linspace(0, 1, 34)
    s = nose - knots * LENGTH
    px, py = np.interp(s, along, points[:, 0]), np.interp(s, along, points[:, 1])
    # A slow beat travels down the body and grows toward the tail.
    beat = np.sin(TAU * (t * .42 - knots * .8)) * 9 * knots**1.6
    tx, ty = -np.gradient(px), -np.gradient(py)                 # forward direction
    norm = np.hypot(tx, ty) + 1e-9
    tx, ty = tx / norm, ty / norm
    px, py = px + ty * beat, py - tx * beat
    spine = list(zip(px, py))
    box = box_around(spine, 74)
    if not box:
        return
    x, y = X[box], Y[box]

    # Tail flukes and the far flipper go behind the body.
    fx, fy = -tx[-2], -ty[-2]
    def at(ox, oy, ax, ay, along_, across):
        return ox + ax * along_ - ay * across, oy + ay * along_ + ax * across
    flap = .28 * math.sin(TAU * (t * .42 - .8))
    fluke_color = BACK_GLASS[0] * moonlit
    for side in (-1, 1):
        lobe = [(-10, 2), (6, 15), (26, 36), (30, 41), (27, 24), (20, 9), (15, 0), (0, -1)]
        pts = [at(px[-1], py[-1], fx, fy, a + side * flap * c, side * c) for a, c in lobe]
        shape(win, pts, fluke_color * (1.0 if side > 0 else .84))

    # BODY COORDINATES: for each sample, how far along the spine (u) and how
    # far to the side (v). Panes can then be cut in straight lines in (u, v)
    # and they bend with the whale.
    best = np.full(x.shape, 1e9, np.float32)
    u, v = np.zeros_like(best), np.zeros_like(best)
    for i in range(len(knots) - 1):
        ex, ey = px[i + 1] - px[i], py[i + 1] - py[i]
        size = ex * ex + ey * ey + 1e-9
        q = np.clip(((x - px[i]) * ex + (y - py[i]) * ey) / size, 0, 1)
        d = np.hypot(x - px[i] - q * ex, y - py[i] - q * ey)
        near = d < best
        best = np.where(near, d, best)
        u = np.where(near, knots[i] + q / (len(knots) - 1), u)
        side = np.sign((x - px[i]) * ey - (y - py[i]) * ex)     # positive is the belly side
        v = np.where(near, d * side, v)
    back, belly = np.interp(u, BODY_U, BACK), np.interp(u, BODY_U, BELLY)
    body = np.where(v < 0, best - back, best - belly)
    line = np.interp(u, [0, .10, .2, .4, .7, 1], [3, 7, 9, 8, 4, 40])      # where back meets belly
    cuts = np.array([.17, .29, .41, .53, .65, .77, .88])
    segment = np.searchsorted(cuts, u.ravel()).reshape(u.shape)
    cut = np.min(np.abs(u[..., None] - cuts), -1) * LENGTH
    is_back = v < line
    color = BACK_GLASS[segment % 4] * moonlit
    pale = rgb((238, 226, 196), (222, 208, 176))[(np.floor((v - line) / 6.5).astype(int)) % 2] * (.55 + .45 * moonlit)
    color = np.where(is_back[..., None], color, pale)
    grooves = np.abs((v - line) / 6.5 - np.round((v - line) / 6.5)) * 6.5  # throat pleats
    seam = np.where(is_back, cut, np.where(u < .5, grooves, cut))
    seam = np.minimum(seam, np.abs(v - line))
    color = LEAD + (color - LEAD) * np.clip(seam - .6, 0, 1)[..., None]
    win.pane(body, color, 2.6, box)

    eye = np.interp(.115, knots, px), np.interp(.115, knots, py)
    d = np.hypot(x - eye[0] - ty[4] * 1, y - eye[1] + tx[4] * 1)
    win.pane(d - 3.4, rgb((255, 236, 170))[0], 2.8, box)

    # The near flipper hangs from the chest and rows slowly.
    i = 9
    swing = .55 + .30 * math.sin(TAU * t * .21)
    ax, ay = -tx[i] * math.cos(swing) - ty[i] * math.sin(swing), -ty[i] * math.cos(swing) + tx[i] * math.sin(swing)
    root = px[i] - ty[i] * 17, py[i] + tx[i] * 17
    fin = [(-4, -8), (22, -9), (48, -3), (62, 6), (44, 9), (18, 9), (-4, 7)]
    shape(win, [at(*root, ax, ay, a, c) for a, c in fin], BACK_GLASS[2] * moonlit * 1.12)


# --------------------------------------------------------- the small things

def paint_boat(win, t):
    x = MIDDLE
    y = float(wave_top(0, np.array([x]), t)[0]) + 4
    lean = float(np.diff(wave_top(0, np.array([x - 16, x + 16]), t))[0]) / 32 * .8
    c, s = math.cos(lean), math.sin(lean)
    def put(points):
        return [(x + a * c - b * s, y + a * s + b * c) for a, b in points]
    night = .72 + .28 * math.sin(TAU * t / score.SECONDS)
    shape(win, put([(-3, -72), (-3, -15), (-29, -15), (-19, -42)]), rgb((250, 236, 204))[0] * max(night, .72))
    shape(win, put([(2, -76), (13, -50), (28, -15), (2, -15)]), rgb((226, 58, 48))[0] * max(night, .8))
    shape(win, put([(-36, -10), (36, -10), (24, 6), (-24, 6)]), rgb((176, 92, 40))[0] * max(night, .75))
    # A lantern in the stern, lit from dusk to dawn.
    lit = float(smooth(27, 31, t) * (1 - smooth(57, 59.5, t)))
    if lit > 0:
        gx, gy = put([(-30, -17)])[0]
        win.pane(np.hypot(X - gx, Y - gy) - 4.2, LEAD + (rgb((255, 214, 96))[0] - LEAD) * lit, 1.8)


def paint_fish(win, t):
    """A loose school crossing right to left while the sun goes down."""
    rng = np.random.default_rng(11)
    for i in range(13):
        ox, oy, size, rate = rng.uniform(-90, 90), rng.uniform(-58, 58), rng.uniform(.8, 1.25), rng.uniform(.7, 1.1)
        x = 520 - (t - 21) * 34 + ox
        y = 482 + oy + 9 * math.sin(TAU * t * .13 * rate + i)
        if not (-30 < x < W + 30) or not 19 < t < 43:
            continue
        wag = 2.4 * math.sin(TAU * t * 1.4 * rate + i * 2)
        g = rgb((255, 186, 72), (250, 128, 62), (255, 220, 130))[i % 3] * (.72 + .28 * float(1 - smooth(28, 40, t)))
        shape(win, [(x + size * a, y + size * b) for a, b in ((8, 0), (17, -7 + wag), (17, 7 + wag))], g * .85, 1.6)
        shape(win, [(x + size * a, y + size * b) for a, b in ((-13, 0), (-3, -7), (9, 0), (-3, 7))], g, 1.8)


def make_spray():
    """Shards of water thrown by the leap. Each flies a parabola."""
    rng = np.random.default_rng(23)
    drops = []
    for when, where, count, power in ((score.BREACH, 66, 20, 150), (score.SPLASH, 292, 34, 205), (score.SPLASH + .9, 302, 14, 150)):
        for _ in range(count):
            a = rng.uniform(-.62, .62)
            v = power * rng.uniform(.55, 1.12)
            drops.append((when + rng.uniform(0, .25), where + rng.uniform(-22, 22), v * math.sin(a), -v * math.cos(a),
                          rng.uniform(5, 11), rng.uniform(0, TAU), int(rng.integers(3))))
    return drops


SPRAY = make_spray()


def paint_spray(win, t):
    for when, x0, vx, vy, size, spin, tint in SPRAY:
        age = t - when
        if age < 0 or age > 4:
            continue
        x, y = x0 + vx * age, SEA + vy * age + .5 * 150 * age * age
        if y > SEA + 8 or not -10 < x < W + 10:
            continue
        a = spin + age * 3
        pts = [(x + size * q * math.cos(a + r), y + size * q * math.sin(a + r)) for r, q in ((0, 1.3), (1.9, .8), (3.5, 1), (4.9, .75))]
        shape(win, pts, rgb((206, 236, 246), (150, 214, 232), (246, 250, 250))[tint], 1.5)


# --------------------------------------------------------------- the border

BORDER = 16                                    # samples: exactly four cells
TILES = 20
TILE_GLASS = rgb((196, 48, 58), (226, 156, 48), (44, 140, 112), (62, 92, 176))


def ring_out(notes, t, fade):
    """How strongly each border tile glows. HEIGHT IS PITCH: low notes at the foot."""
    glow = np.zeros(TILES)
    for start, length, pitch, low, high in notes:
        age = (t - start) % score.SECONDS
        if age < length + 1.6:
            level = min(1, age / .05 + .3) * (1 if age < length else 0) * math.exp(-age * fade)
            level = max(level, math.exp(-age * 3.2))
            tile = int(round((pitch - low) / (high - low) * (TILES - 1)))
            glow[TILES - 1 - tile] = max(glow[TILES - 1 - tile], level)
    return glow


TUNE = [(s, d, p, 71, 86) for s, d, p in score.melody()]       # B4..D6
HARP = [(s, d, p, 50, 69) for s, d, p in score.harp()]         # D3..A4


def paint_border(win, t):
    """The score, drawn as glass: harp on the left edge, tune on the right."""
    day = .5 + .5 * math.sin(TAU * t / score.SECONDS)
    tall = H / TILES
    row = np.minimum((Y / tall).astype(int), TILES - 1)
    for right, glow in ((False, ring_out(HARP, t, 1.5)), (True, ring_out(TUNE, t, .35))):
        box = (slice(None), slice(W - BORDER, W) if right else slice(0, BORDER))
        r = row[box]
        base = TILE_GLASS[(r + (2 if right else 0)) % 4] * (.36 + .22 * day)
        g = glow[r][..., None]
        color = base + (rgb((255, 246, 214))[0] - base) * g
        y = Y[box] % tall
        x = X[box] - (W - BORDER) if right else X[box]
        inner = x if right else BORDER - x
        edge = np.minimum(np.minimum(y, tall - y), inner + .5)
        win.px[box] = LEAD + (color - LEAD) * np.clip(edge - 1.0, 0, 1)[..., None]


def paint(t):
    win = Window()
    turn = t / score.SECONDS
    plucks = [0.0] * 6
    for i, (start, _, _) in enumerate(score.harp()):
        age = t - start
        if 0 <= age < 1.5:
            slot = round((start % score.BAR) / score.EIGHTH) % 6
            plucks[slot] = max(plucks[slot], math.exp(-age * 4))
    paint_sky(win, t)
    paint_stars(win, t, plucks)
    paint_sun(win, *lamp(turn), t)
    paint_moon(win, *lamp(turn + .5))
    paint_sea(win, t)
    paint_boat(win, t)
    paint_fish(win, t)
    paint_whale(win, t, PATHS[0], .86)
    paint_whale(win, t, PATHS[1], 1.12)
    paint_spray(win, t)
    paint_border(win, t)
    return np.clip(win.px, 0, 255)


# ---------------------------------------------------- samples to characters

def block_shapes():
    """The coverage of each block character on the 4 x 8 sample grid."""
    shapes = [(" ", np.zeros((SY, SX)))]
    for n in range(1, 9):                                       # filled from the bottom
        m = np.zeros((SY, SX)); m[SY - n:] = 1
        shapes.append((chr(0x2580 + n), m))
    m = np.zeros((SY, SX)); m[:4] = 1
    shapes.append(("\u2580", m))                                # upper half
    for n in range(1, 8):                                       # filled from the left
        m = np.zeros((SY, SX)); full, part = divmod(n, 2)
        m[:, :full] = 1
        if part:
            m[:, full] = .5
        shapes.append((chr(0x2590 - n), m))
    quarters = {"\u2590": "0101", "\u2596": "0010", "\u2597": "0001", "\u2598": "1000", "\u2599": "1011", "\u259a": "1001",
                "\u259b": "1110", "\u259c": "1101", "\u259d": "0100", "\u259e": "0110", "\u259f": "0111"}
    for ch, bits in quarters.items():
        m = np.zeros((SY, SX))
        for i, bit in enumerate(bits):
            m[(i // 2) * 4:(i // 2) * 4 + 4, (i % 2) * 2:(i % 2) * 2 + 2] = int(bit)
        shapes.append((ch, m))
    return shapes


SHAPES = block_shapes()
CODES = np.array([ord(ch) for ch, _ in SHAPES], np.uint16)
MASKS = np.array([m.ravel() for _, m in SHAPES], np.float32)
AREA = np.maximum((MASKS ** 2).sum(1), 1e-6)
STEP = 10                                      # color rounding: calmer glass, smaller file


def fit(px):
    """LEAST SQUARES, ONCE PER CELL.

    A cell shows lead + mask * (ink - lead). For a given mask, the best ink is
    a projection, and the error it removes is |mask . picture|^2 / |mask|^2.
    So try every block character at once and keep the one that removes most.
    """
    cells = (px - LEAD).reshape(score.ROWS, SY, score.COLS, SX, 3).transpose(0, 2, 1, 3, 4)
    cells = cells.reshape(-1, SX * SY, 3)
    dots = np.einsum("cpk,sp->csk", cells, MASKS, optimize=True)
    gain = (dots ** 2).sum(-1) / AREA
    gain[:, 8] *= 1.015                                         # when it is close, prefer a whole pane
    pick = gain.argmax(1)
    ink = LEAD + dots[np.arange(len(pick)), pick] / AREA[pick][:, None]
    ink = np.clip(np.round(ink / STEP) * STEP, 0, 255).astype(np.uint8)
    dark = gain.max(1) < 60                                     # nothing here but lead
    pick[dark] = 0
    ink[pick == 0] = 255
    out = np.empty((len(pick), 5), np.uint8)
    code = CODES[pick]
    out[:, 0], out[:, 1], out[:, 2:] = code & 255, code >> 8, ink
    return out


def frame(n):
    return fit(paint(n / score.FPS)).tobytes()


if __name__ == "__main__":
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else score.APEX
    target = sys.argv[2] if len(sys.argv) > 2 else "still.ppm"
    with open(target, "wb") as f:
        f.write(b"P6 %d %d 255\n" % (W, H) + paint(seconds).astype(np.uint8).tobytes())
    print(f"wrote {target}")
