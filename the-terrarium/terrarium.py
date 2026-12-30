"""The Terrarium: the picture.

The scene is painted on a canvas of 90 x 160 square pixels. Each pair of
pixels, one above the other, then becomes one Lab Player cell (90 x 80).
A cell has one ink colour over the shared background, so a pair becomes a
full block, an upper or lower half block, or empty air. The air inside the
bottle is that background colour, which lets the star glyphs float there
without dark boxes around them.

    python terrarium.py 1100     # print one frame as text
"""
import math
import random
import sys

import numpy as np

import score as S

W, H = 90, 80
PW, PH = W, H * 2
BG = (8, 15, 19)
BGA = np.array(BG, np.float32)
FULL, UPPER, LOWER = 0x2588, 0x2580, 0x2584

CX = 44                 # centre column of the bottle
TOPY = 10               # top of the glass lip
NECK = 16               # end of the neck
SHOULDER = 32           # start of the straight body
SOIL = 110              # soil surface
GRAVEL = 130            # top of the drainage pebbles
FLOOR = 136             # inside bottom
BASE = 140              # outside bottom
DESK = 130              # back edge of the desk
HALF = 34               # half width of the body
SEED_HOME = 25.0
BLOOM_Y = 51.0

YY, XX = np.mgrid[0:PH, 0:PW].astype(np.float32)


def col(r, g, b):
    return np.array([r, g, b], np.float32)


def mix(a, b, k):
    return a + (b - a) * k


def ramp3(a, b, c, k):
    """Three-stop colour gradient for an array k in 0..1."""
    k = np.clip(k, 0, 1)[..., None] * 2
    return np.where(k < 1, a + (b - a) * k, b + (c - b) * (k - 1))


GOLD = col(255, 196, 72)
AMBER = col(232, 128, 40)
IVORY = col(255, 248, 222)
CYAN = col(70, 226, 232)
EMERALD = col(40, 190, 120)
LEAF_D, LEAF_M, LEAF_L = col(18, 92, 62), col(44, 158, 84), col(150, 226, 110)


# ---------------------------------------------------------------- bottle

def half_width(y):
    """Silhouette of the bottle: neck, eased shoulder, body, round heel."""
    if y < NECK:
        return 10.0
    if y < SHOULDER:
        u = (y - NECK) / (SHOULDER - NECK)
        return 10 + (HALF - 10) * (0.5 - 0.5 * math.cos(math.pi * u ** 0.85))
    r = 8.0
    if y > BASE - r:
        d = y - (BASE - r)
        return HALF - r + math.sqrt(max(0.0, r * r - d * d))
    return float(HALF)


HW = np.array([half_width(y + .5) if TOPY <= y < BASE else -1 for y in range(PH)])
DX = np.abs(XX - CX)
OUTER = DX <= HW[:, None] + .01
# Glass is two pixels thick at the sides and four at the base.
INNER = np.zeros_like(OUTER)
for y in range(TOPY + 6, FLOOR):
    lim = min(HW[max(0, y - 2):y + 4]) - 2
    INNER[y] = DX[y] <= lim + .01
GLASS = OUTER & ~INNER
# Everything that grows stays one pixel clear of the glass.
SAFE = INNER & np.roll(INNER, 2, 1) & np.roll(INNER, -2, 1) & np.roll(INNER, -2, 0) & np.roll(INNER, 2, 0)

SURF = SOIL + np.round(1.2 * np.sin(XX[0] * .21) + .8 * np.sin(XX[0] * .53 + 1))
SURF[CX - 3:CX + 4] = SOIL
EARTH = INNER & (YY >= SURF[None, :])
AIR = INNER & ~EARTH


def build_room():
    """Wall and desk, lit by a warm lamp off to the upper left."""
    d = np.hypot(XX + 10, YY - 30)
    lamp = np.exp(-(d / 95.0) ** 1.5)
    wall = col(13, 13, 20) + lamp[..., None] * col(58, 34, 20)
    wall[(XX.astype(int) % 15) == 7] *= .88
    rgb = wall.copy()

    rng = random.Random(11)
    grain = np.ones((PH, PW), np.float32)
    for y in range(DESK, PH, 2):
        x = 0
        while x < PW:
            n = rng.randint(10, 30)
            grain[y:y + 2, x:x + n] = rng.uniform(.93, 1.06)
            x += n
    for y in (146, 156):
        grain[y:y + 2] *= .8
    dl = np.exp(-(np.hypot(XX - 20,  (YY - 142) * 2.5) / 80.0) ** 1.4)
    desk = (col(58, 33, 24) + dl[..., None] * col(96, 56, 26)) * grain[..., None]
    rgb[DESK:] = desk[DESK:]
    rgb[DESK:DESK + 2] *= .6
    # Contact shadow under the bottle.
    sh = np.exp(-(((XX - CX) / 36) ** 2 + ((YY - BASE) / 3.5) ** 2) * 1.5)
    rgb *= (1 - .6 * sh)[..., None]
    return rgb.astype(np.float32), lamp


ROOM, LAMP = build_room()

# Fixed light shapes, scaled each frame by how bright the plant is.
_out = np.maximum(DX - np.maximum(HW, 10)[:, None], 0)
WALL_GLOW = np.exp(-(_out / 10) ** 1.5) * np.exp(-(((YY - 72) / 55) ** 2))
WALL_GLOW[DESK:] = 0
DESK_GLOW = np.exp(-(((XX - CX) / 36) ** 2 + ((YY - 147) / 10) ** 2))
DESK_GLOW[:DESK] = 0
# Soft vertical streaks make the desk light read as a reflection.
STREAK = .88 + .12 * np.sin(XX * .45 + 1) * np.cos(XX * .21)


def build_glass():
    rgb = np.zeros((PH, PW, 3), np.float32)
    left = XX < CX
    rgb[GLASS] = col(62, 104, 112)
    rgb[GLASS & left] = col(92, 140, 140)
    edge = GLASS & ~(np.roll(OUTER, 1, 1) & np.roll(OUTER, -1, 1))
    rgb[edge & left] = col(150, 196, 190)
    rgb[edge & ~left] = col(84, 128, 136)
    base = GLASS & (YY >= FLOOR)
    rgb[base] = col(58, 100, 104)
    rgb[base & (YY < FLOOR + 2)] = col(96, 146, 146)
    mask = GLASS.copy()
    # Rolled lip.
    lip = (YY >= TOPY) & (YY < TOPY + 4) & (DX <= 12)
    mask |= lip
    rgb[lip] = col(104, 156, 156)
    rgb[lip & (YY < TOPY + 2)] = col(160, 206, 200)
    # Cork, slightly tapered, with speckles.
    cork = (YY >= 2) & (YY < TOPY + 8) & (DX <= 9 - (YY - 2) * .15) & ~lip
    cork &= ~((YY < 4) & (DX > 8))
    rng = np.random.default_rng(5)
    sp = rng.random((PH // 2, PW)).repeat(2, 0)
    shade = np.clip(1.15 - (XX - CX + 9) / 30, .6, 1.2) * np.where(sp < .18, .72, 1.0)
    c = col(176, 124, 74) * shade[..., None]
    rgb[cork] = c[cork]
    rgb[cork & (YY < 4)] = col(214, 164, 108)
    rgb[cork & (YY >= TOPY + 4)] *= .7
    mask |= cork
    return rgb, mask, cork


GLASS_RGB, GLASS_MASK, CORK = build_glass()
# Highlights on the front of the glass.
SHINE = np.zeros_like(OUTER)
SHINE[40:72, CX - 30] = True
SHINE[76:82, CX - 30] = True
SHINE[84:98, CX + 30] = True


def build_earth():
    rng = np.random.default_rng(21)
    n = rng.random((PH // 2, PW)).repeat(2, 0)
    depth = np.clip((YY - SOIL) / 22, 0, 1)
    soil = ramp3(col(66, 42, 32), col(46, 30, 26), col(34, 24, 24), depth)
    soil = soil * np.where(n < .08, .82, np.where(n > .95, 1.3, 1.0))[..., None]
    rgb = soil.astype(np.float32)
    # Pebbles: ellipses in two staggered rows, lit from the top left.
    g = YY >= GRAVEL
    rgb[g] = col(24, 22, 26)
    r = random.Random(4)
    tones = [col(150, 140, 136), col(176, 146, 112), col(116, 132, 150), col(160, 116, 100)]
    for py, off in ((GRAVEL + 2, 0), (GRAVEL + 5, 4)):
        x = CX - 34 + off
        while x < CX + 36:
            rx = r.uniform(3.0, 4.2)
            e = ((XX - x) / rx) ** 2 + ((YY - py) / 2.2) ** 2
            m = (e < 1) & (YY >= GRAVEL)
            c = r.choice(tones)
            lit = np.where(YY < py - .5, 1.1, .62)[..., None]
            rgb[m] = (c * lit)[m]
            x += rx * 2 + 1.2
    return rgb


EARTH_RGB = build_earth()


def build_moss():
    """Moss cushions: overlapping bumps along the surface."""
    r = random.Random(8)
    h = np.zeros(PW)
    for c, w, a in ((17, 6, 5), (25, 5, 3.5), (33, 4, 2.5), (55, 4, 2.5), (62, 5, 3.5), (71, 6, 5)):
        h = np.maximum(h, a * np.sqrt(np.clip(1 - ((np.arange(PW) - c) / w) ** 2, 0, 1)) + r.random() * .5)
    h[CX - 5:CX + 6] = 0
    top = SURF - np.round(h)
    m = INNER & (YY >= top[None, :]) & (YY < SURF[None, :] + 2) & (h[None, :] > .8)
    k = np.clip((YY - top[None, :]) / 5, 0, 1)
    return m, k


MOSS, MOSS_K = build_moss()


# ---------------------------------------------------------------- canvas

class Layer:
    def __init__(self):
        self.rgb = np.zeros((PH, PW, 3), np.float32)
        self.a = np.zeros((PH, PW), bool)

    def put(self, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < PW and 0 <= y < PH and SAFE[y, x]:
            self.rgb[y, x] = c
            self.a[y, x] = True

    def fill(self, box, m, c):
        ys, xs = box
        m = m & SAFE[ys, xs]
        self.rgb[ys, xs][m] = c[m] if c.ndim == 3 else c
        self.a[ys, xs] |= m


def box(cx, cy, r):
    return (slice(max(0, int(cy - r)), min(PH, int(cy + r) + 2)),
            slice(max(0, int(cx - r)), min(PW, int(cx + r) + 2)))


def leaf(L, x, y, ang, length, width, dark, mid, light, bend=0.0, shape=.8):
    """A pointed leaf in its own (along, across) coordinates.
    The width profile u**shape * (1-u) gives a rounded base and a sharp tip."""
    if length < 1.5:
        return
    b = box(x + math.cos(ang) * length / 2, y + math.sin(ang) * length / 2, length / 2 + width + 2)
    dx, dy = XX[b] - x, YY[b] - y
    ca, sa = math.cos(ang), math.sin(ang)
    u = (dx * ca + dy * sa) / length
    v = -dx * sa + dy * ca
    uc = np.clip(u, 0, 1)
    v = v - bend * length * uc * uc
    prof = np.maximum(np.sin(np.pi * uc ** shape), 0) ** .8 * width
    m = (u > 0) & (u < 1) & (np.abs(v) <= np.maximum(prof, .45))
    # The upper half catches the light; a midrib runs down the middle.
    side = v * (1 if ca >= 0 else -1)
    k = np.where(side < 0, .62, .25) + .35 * (uc - .4)
    L.fill(b, m, ramp3(dark, mid, light, k))


def stroke(L, pts, c0, c1, thick=1.0, upto=1.0):
    n = len(pts)
    for i in range(int(n * upto + .5)):
        x, y = pts[i]
        f = i / max(1, n - 1)
        c = mix(c0, c1, f)
        L.put(x, y, c)
        if thick * (1 - .5 * f) > 1.1:
            L.put(x + 1, y, c * .8)


# ---------------------------------------------------------------- roots

def grow_roots():
    """Hand-placed main roots, each following a curve, with seeded side forks."""
    r = random.Random(31)
    roots = []

    def curve(x0, y0, x1, y1, bend):
        n = int(math.hypot(x1 - x0, y1 - y0) * 2.4)
        qx, qy = x0 + (x1 - x0) * .75 + bend * .2, y0 + (y1 - y0) * .45
        ph = r.uniform(0, 6)
        pts = []
        for i in range(n):
            f = i / (n - 1)
            a, b, c = (1 - f) ** 2, 2 * f * (1 - f), f * f
            pts.append((a * x0 + b * qx + c * x1 + .7 * math.sin(f * 7 + ph) * f, a * y0 + b * qy + c * y1))
        return pts

    mains = [(1, 18, 2), (-10, 17, -6), (11, 17, 6), (-19, 15, -12), (20, 14, 12), (-27, 10, -8), (27, 9, 8)]
    for i, (ex, ey, bend) in enumerate(mains):
        t0 = S.LAND + .2 + i * .35
        pts = curve(CX, SOIL + 2, CX + ex, SOIL + ey, bend)
        roots.append((pts, t0, 4.6, 0))
        for f in (.4, .68):
            j = int(len(pts) * f)
            x, y = pts[j]
            s = (1 if ex > 0 else -1 if ex < 0 else (1 if f < .5 else -1)) * (1 if f < .5 else -1)
            fx = max(CX - 29, min(CX + 29, x + s * r.uniform(4, 7)))
            fy = min(GRAVEL - 2, y + r.uniform(4, 7))
            roots.append((curve(x, y, fx, fy, s * 2), t0 + j / 9.2 + .3, 3.5, 1))
    return roots


ROOTS = grow_roots()


def draw_roots(L, t):
    glow = S.life(t)
    for pts, t0, speed, depth in ROOTS:
        n = min(len(pts), int((t - t0) * speed * 2))
        for i in range(max(0, n)):
            x, y = pts[i]
            # Pulses of light run outward along the roots.
            dist = (t0 - S.LAND) * 5 + i * .5
            p = max(0.0, math.sin(dist * .28 - t * math.tau / (S.BEAT * 4))) ** 4
            base = (col(214, 176, 112), col(176, 138, 88), col(138, 106, 72))[depth]
            c = mix(base, IVORY, .15 + .6 * p * (.4 + glow))
            if n - i < 4 and n < len(pts):
                c = IVORY
            L.put(x, y, c)
            if depth == 0 and i < 14:
                L.put(x + 1, y, c * .85)


# ---------------------------------------------------------------- plant

def stem_xy(u):
    """S-curve: one full sine period, pinned at both ends."""
    y = SOIL + 1 - u * (SOIL + 1 - BLOOM_Y)
    x = CX + 7.5 * math.sin(math.tau * u) * math.sin(math.pi * u) ** .5
    return x, y


def sway(t, u):
    return .8 * u * u * S.wave(t, 12)


def branch_pts(b, t):
    x, y = stem_xy(b["at"])
    x += sway(t, b["at"])
    # Keep every branch tip well inside the glass.
    room = (HALF - 6) - b["side"] * (x - CX)
    reach = min(b["length"], room - 11)
    pts = []
    for i in range(40):
        f = i / 39
        pts.append((x + b["side"] * reach * f, y - 6 * f - 2.5 * math.sin(math.pi * f * .8)))
    return pts


def draw_plant(L, t):
    g = S.growth(t)
    if g <= 0:
        return
    life = S.life(t)
    bl = S.bloom(t)
    light = mix(LEAF_L, col(170, 240, 190), bl * .6)

    for b in S.BRANCHES:
        k = S.ease_out(S.ramp(t, b["t"], b["t"] + 2.4))
        if k <= 0:
            continue
        pts = branch_pts(b, t)
        s = b["side"]
        stroke(L, pts, LEAF_D * 1.3, LEAF_M, 1.4, k)
        for j, (f, off, ln) in enumerate(((.55, -.9, 8.5), (1.0, .3, 10))):
            kk = S.ease_out(S.ramp(t, b["t"] + .5 + j * .6, b["t"] + 2.6 + j * .6))
            if kk <= 0 or f > k + .02:
                continue
            x, y = pts[int(f * 39)]
            base = math.atan2(-.45, s)
            ang = base + s * off + .06 * S.wave(t, 16, b["i"] * .17 + j * .3)
            # Leaves unfurl: they start folded toward the branch.
            ang = base + (ang - base) * kk
            leaf(L, x, y, ang, ln * kk, 3.4 * (.4 + .6 * kk), LEAF_D, LEAF_M, light, bend=s * .1)

    draw_side_flower(L, t)

    # The stem, with sap pulses climbing on the beat.
    n = int(160 * g)
    for i in range(n + 1):
        u = i / 160
        x, y = stem_xy(u)
        x += sway(t, u)
        p = max(0.0, math.sin(math.tau * (u * 2.5 - t / (S.BEAT * 4)))) ** 6
        c = mix(mix(LEAF_D, LEAF_M, .7 + .3 * u), mix(LEAF_L, GOLD, .5), p * .8)
        L.put(x, y, mix(c, light, .25))
        L.put(x + 1, y, c * .72)
        if u < .35:
            L.put(x - 1, y, c * .85)

    # A small leaf clasps the stem.
    for u, s in ((.30, 1),):
        t0 = S.time_at(u) + .4
        kk = S.ease_out(S.ramp(t, t0, t0 + 2))
        x, y = stem_xy(u)
        leaf(L, x + sway(t, u), y, -math.pi / 2 + s * 1.1 * kk, 7 * kk, 2.6, LEAF_D, LEAF_M, light)

    # Seed leaves at the foot of the stem.
    kk = S.ease_out(S.ramp(t, S.SPROUT + 1.8, S.CLIMB))
    x, y = stem_xy(.06)
    for s in (-1, 1):
        leaf(L, x, y, -math.pi / 2 + s * (1.25 * kk), 7 * kk, 2.6, LEAF_D, LEAF_M, light)
    # A pair of small leaves rides the growing tip.
    if t < S.TOP - 1:
        x, y = stem_xy(g)
        x += sway(t, g)
        kk = S.ease(S.ramp(t, S.SPROUT, S.SPROUT + 1.5)) * (1 - S.ease(S.ramp(t, S.TOP - 4, S.TOP - 1)))
        for s in (-1, 1):
            leaf(L, x, y + 1, -math.pi / 2 + s * .8, 5.5 * kk, 2.0, LEAF_D, LEAF_M, light)


SIDE_AT = .52
SIDE_T = S.time_at(SIDE_AT)


def side_pos(t):
    x, y = stem_xy(SIDE_AT)
    return x + sway(t, SIDE_AT), y


def side_tip(t):
    x, y = side_pos(t)
    return CX - 19 + sway(t, SIDE_AT), 73.0


def draw_side_flower(L, t):
    """A second, smaller bud on the left that opens ahead of the big one."""
    k = S.ease(S.ramp(t, SIDE_T, S.SIDE_OPEN - 1.2))
    if k <= 0:
        return
    (x0, y0), (x1, y1) = side_pos(t), side_tip(t)
    pts = []
    for i in range(50):
        f = i / 49
        # Quadratic Bezier curve.
        qx, qy = x1, y0 + 4
        pts.append(((1 - f) ** 2 * x0 + 2 * f * (1 - f) * qx + f * f * x1,
                    (1 - f) ** 2 * y0 + 2 * f * (1 - f) * qy + f * f * y1))
    stroke(L, pts, LEAF_D * 1.3, LEAF_M, 1.4, k)
    if k < 1:
        return
    o = S.ease_out(S.ramp(t, S.SIDE_OPEN, S.SIDE_OPEN + 1.8))
    size = S.ease(S.ramp(t, S.SIDE_OPEN - 1.2, S.SIDE_OPEN))
    for j in (-2, 2, -1, 1, 0):
        ang = -math.pi / 2 + j * (.12 + .5 * o)
        leaf(L, x1, y1 + 2, ang, (5 + 3.5 * o) * size, 2.3, col(150, 60, 110), col(236, 120, 160), col(255, 206, 214))
    if o > .3:
        b = box(x1, y1, 3)
        L.fill(b, np.hypot(XX[b] - x1, YY[b] - y1) < 1.8, GOLD)


def petal(L, cx, cy, ang, length, width, c0, c1, c2):
    """One lotus petal: pointed, with a bright vein and darker edges."""
    b = box(cx, cy, length + 1)
    dx, dy = XX[b] - cx, YY[b] - cy
    ca, sa = math.cos(ang), math.sin(ang)
    u = (dx * ca + dy * sa) / length
    v = np.abs(-dx * sa + dy * ca)
    uc = np.clip(u, 0, 1)
    prof = width * np.maximum(np.sin(np.pi * (.08 + .92 * uc) ** .75), 0) ** .9
    m = (u > -.02) & (u < 1) & (v <= prof)
    e = v / np.maximum(prof, .5)
    k = .2 + .8 * uc - .5 * e ** 2 + np.where((v < .6) & (uc > .5), .15, 0)
    L.fill(b, m, ramp3(c0, c1, c2, k))


# Petals open in an order that alternates across the flower.
ORDER = [0, 4, 2, 6, 1, 5, 3, 7]


def draw_bloom(L, t):
    size = S.ease(S.ramp(t, S.TOP - 3.0, S.OPEN - .6))
    if size <= 0:
        return
    cx, cy = stem_xy(1.0)
    cx += sway(t, 1.0)
    breathe = 1 + .035 * S.wave(t, 20)
    # The closed bud, a teardrop that fades into the opening petals.
    bud = 1 - S.ease(S.ramp(t, S.OPEN + .6, S.OPEN + 2.4))
    if bud > 0:
        k = size * (.4 + .6 * bud)
        b = box(cx, cy, 14)
        # Teardrop profile: u runs from the tip (0) to the base (1).
        u = (YY[b] - (cy + 7 - 17 * k)) / (17 * k)
        uc = np.clip(u, 0, 1)
        half = 5.5 * k * np.maximum(np.sin(np.pi * uc ** 1.5), 0) ** .8
        v = (XX[b] - cx) / np.maximum(half, .3)
        m = (u > 0) & (u < 1) & (np.abs(v) < 1)
        seam = np.exp(-((np.abs(v) - .45) / .15) ** 2)
        c = ramp3(col(255, 232, 150), col(60, 200, 190), col(16, 100, 104), uc * .9 + .3 * np.abs(v) + .25 * seam - .2 * S.beat_pulse(t))
        L.fill(b, m, c)
        for s in (-1, 1):
            leaf(L, cx, cy + 8, -math.pi / 2 + s * .75, 9 * k, 2.2, LEAF_D, LEAF_M, LEAF_L)
    # The payoff: petals unfold one by one, each on its own note.
    for ring in (0, 1):
        for k in range(8):
            t0 = S.PETALS[ring * 8 + k]
            o = S.ease_out(S.ramp(t, t0, t0 + 1.0))
            if o <= 0:
                continue
            flash = math.exp(-max(0, t - t0) * 2.5)
            ang = -math.pi / 2 + (ORDER[k] + .5 * ring) * math.tau / 8 + .05 * S.wave(t, 6)
            if ring == 0:
                petal(L, cx, cy, ang, (5 + 14 * o) * breathe, 2.5 + 2.3 * o,
                      col(10, 90, 100), mix(col(30, 176, 160), CYAN, .5 + .5 * flash), mix(col(170, 255, 240), IVORY, flash))
            else:
                petal(L, cx, cy, ang, (4 + 8.5 * o) * breathe, 2 + 1.3 * o,
                      col(170, 70, 24), mix(col(250, 170, 50), IVORY, flash * .6), col(255, 226, 120))
    h = S.ease(S.ramp(t, S.PETALS[8], S.FULL))
    if h > 0:
        b = box(cx, cy, 7)
        d = np.hypot(XX[b] - cx, YY[b] - cy)
        p = S.beat_pulse(t)
        r = 4.0 * h + .6 * p
        L.fill(b, d < r + 1.3, col(150, 62, 24))
        L.fill(b, d < r, ramp3(IVORY, col(255, 250, 230), col(255, 214, 130), d / (r + .1) - .3 * p))


MUSH = [(19, 6, 4.2), (26, 3, 3.0), (69, 7, 4.6), (62, 3, 3.2), (33, 2, 2.4)]


def draw_mushrooms(L, t):
    for (x, h, r), t0 in zip(MUSH, S.MUSHROOMS):
        k = S.ease_out(S.ramp(t, t0, t0 + 1.8))
        if k <= 0:
            continue
        y0 = SURF[x]
        top = y0 - 2 - h * k
        glow = .55 + .45 * S.life(t) + .3 * math.exp(-(t - t0) * 1.5)
        for y in range(int(top), int(y0) + 1):
            L.put(x, y, col(200, 196, 170) * min(1, glow + .2))
            L.put(x + 1, y, col(150, 140, 130) * min(1, glow + .2))
        rr = r * k
        b = box(x, top, rr + 2)
        dx, dy = (XX[b] - x - .5) / (rr + .3), (YY[b] - top) / (rr * .8 + .3)
        cap = (dx ** 2 + dy ** 2 < 1) & (dy < .25)
        c = ramp3(col(190, 250, 255), col(70, 170, 240), col(60, 80, 190), (dy + 1) * .7 + np.abs(dx) * .3)
        L.fill(b, cap, np.minimum(255, c * glow))


# ---------------------------------------------------------------- dissolve

_rng = np.random.default_rng(77)
NOISE = _rng.random((H, W)).repeat(2, 0).astype(np.float32)
# Upper parts let go first, so the plant melts from the flower downward.
_core = np.clip(np.hypot(XX - CX, YY - BLOOM_Y) / 22, 0, 1)
DISSOLVE = (S.RELEASE + .3 + 3.4 * np.clip((YY - 40) / 90, 0, 1) * (.4 + .6 * _core)
            + 1.0 * _core * (YY < 75) + .8 * NOISE - .5 * (1 - _core))


def _motes():
    """Pick firefly starting points from the fully grown plant."""
    L = Layer()
    draw_all(L, S.RELEASE - .1)
    ys, xs = np.nonzero(L.a & (YY < SOIL))
    r = random.Random(9)
    out = []
    for i in r.sample(range(len(ys)), 110):
        x, y = int(xs[i]), int(ys[i])
        t0 = float(DISSOLVE[y, x])
        dur = min(r.uniform(2.2, 3.4), S.LOOP - .3 - t0)
        out.append((x, y, t0, dur, r.uniform(-6, 6), r.random(), r.choice("✦✦★✴✧+")))
    return out


def draw_all(L, t):
    draw_roots(L, t)
    draw_mushrooms(L, t)
    draw_plant(L, t)
    draw_bloom(L, t)


MOTES = _motes()


# ---------------------------------------------------------------- seed & visitors

def seed_pos(t):
    """Where the seed is, and how big. Returns None while it is underground."""
    bob = .8 * S.wave(t, 20)
    if t < S.DROP:
        return CX + .6 * math.sin(t * 40) * S.ramp(t, 0, S.DROP), SEED_HOME + bob, 1.0
    if t < S.LAND:
        u = S.ramp(t, S.DROP, S.LAND)
        f = u * u * (1.6 - .6 * u)          # accelerating fall
        return CX + 3 * math.sin(math.pi * u) , SEED_HOME + bob + (SOIL - 3 - SEED_HOME - bob) * f, 1.0
    if t < S.LAND + 1.2:
        u = S.ramp(t, S.LAND, S.LAND + 1.2)
        return CX, SOIL - 3 + 6 * S.ease(u), 1 - u * .8
    if t >= S.RELEASE - .6:
        u = S.ease(S.ramp(t, S.RELEASE, S.HOME))
        x0 = CX + sway(S.RELEASE, 1.0)
        x = x0 + (CX - x0) * u + 7 * math.sin(math.tau * u) * (1 - u)
        return x, BLOOM_Y + (SEED_HOME + bob - BLOOM_Y) * u, S.ease(S.ramp(t, S.RELEASE - .6, S.RELEASE + .6))
    return None


def draw_seed(L, x, y, k, t):
    if k <= .05:
        return
    b = box(x, y, 7)
    dx, dy = XX[b] - x, YY[b] - y
    # Teardrop: narrower toward the top.
    wdt = 3.3 * k * (1 + .1 * dy / max(k, .3))
    d = np.sqrt((dx / np.maximum(wdt, .3)) ** 2 + (dy / (4.6 * k)) ** 2)
    p = .5 + .5 * S.wave(t, 40)
    c = ramp3(IVORY, mix(GOLD, col(255, 220, 120), p), col(90, 200, 90), d * 1.05)
    L.fill(b, d < 1, c)


def moth_pos(t):
    """The moth drifts in beside the bloom, hovers, and drifts away again."""
    a, b = S.FULL - .5, S.RELEASE + 1.5
    if not a < t < b:
        return None
    u = t - S.FULL
    # A slow figure-eight (Lissajous curve) in the open air right of the flower.
    x = CX + 25.5 + .5 * math.sin(u * 1.3)
    y = BLOOM_Y - 2 + 9 * math.sin(u * .9) + .8 * math.sin(t * 6)
    i = S.ease(S.ramp(t, a, S.FULL + 1.5))
    o = S.ease(S.ramp(t, S.RELEASE - .5, b))
    y += 10 * (1 - i) - 8 * o
    return x, y, min(S.ramp(t, a, a + .8), 1 - S.ramp(t, b - 1, b))


MOTH_OPEN = ["ww.....ww", "wvw...wvw", "wvvw.wvvw", ".wwwbwww.", "..wwbww..", ".wvwbwvw.", ".ww.b.ww."]
MOTH_SHUT = ["...w.w...", "..ww.ww..", "..wv.vw..", "..wwbww..", "...wbw...", "...wbw...", "....b...."]


def draw_moth(L, t):
    m = moth_pos(t)
    if not m or m[2] <= 0:
        return
    x, y, k = m
    pal = {"w": col(240, 232, 255), "v": col(176, 140, 250), "b": col(255, 196, 110)}
    rows = MOTH_OPEN if (t * 4) % 1 < .6 else MOTH_SHUT
    x0, y0 = int(round(x)) - 4, int(y) // 2 * 2 - 4
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch in pal:
                L.put(x0 + i, y0 + j, mix(BGA, pal[ch], k))


# ---------------------------------------------------------------- sparkles

_r = random.Random(123)
POLLEN = [(_r.uniform(0, math.tau), _r.uniform(0, 1), _r.choice([0, 1]), _r.choice("✦✦✴★✧+"), _r.uniform(.6, 1))
          for _ in range(44)]
DUST = [(_r.uniform(18, 70), _r.uniform(40, 100), _r.random(), _r.choice([2, 3, 4])) for _ in range(10)]
DROPS = [(CX + 31, 66, 82, .1), (CX - 31, 84, 102, .5), (CX + 28, 84, 100, .8)]
LIME = col(150, 245, 120)


def sparkles(t):
    """List of (x, y, glyph, colour) in canvas pixels; later ones win.
    '+' is not a glyph: fold() turns it into a larger four-point glint."""
    out = []
    add = lambda x, y, g, c, k: out.append((x, y, g, mix(BGA, c, S.clamp(k)))) if k > .08 else None
    # A few idle motes drift in the bottle all the time.
    for x, y, ph, n in DUST:
        a = .5 + .5 * S.wave(t, n * 2, ph)
        add(x + 3 * S.wave(t, n, ph), y + 5 * S.wave(t, n - 1, ph + .3), "✧", col(170, 190, 140), .15 + .4 * a)

    sp = seed_pos(t)
    if sp:
        x, y, k = sp
        # Glints orbit the resting seed.
        rest = 1 - S.ramp(t, S.DROP, S.DROP + .3) if t < S.LAND + 2 else S.ramp(t, S.HOME - .8, S.HOME + .6)
        for i in range(4):
            a = math.tau * (8 * t / S.LOOP + i / 4)
            add(x + 8 * math.cos(a), y + 6.5 * math.sin(a), "+" if i % 2 == 0 else "✦", GOLD if i < 2 else LIME, rest)
        if S.DROP < t < S.LAND + 1.2 or S.RELEASE < t < S.HOME + 1.2:
            # Sparkle trail: glints left behind along the path.
            lo, hi = (S.DROP, S.LAND) if t < S.FULL else (S.RELEASE, S.HOME)
            rate = 24 if t < S.FULL else 12
            for j in range(int(rate * 1.3)):
                idx = math.floor(t * rate) - j
                q = idx / rate
                if not lo < q < hi:
                    continue
                p = seed_pos(q)
                hsh = (idx * 2654435761) % 1000 / 1000
                age = (t - q) / 1.3
                g = "+" if idx % 6 == 0 and age < .6 else "✦★✧"[idx % 3]
                add(p[0] + (hsh - .5) * (5 + 8 * age), p[1] + (hsh * 7 % 1 - .5) * 4, g,
                    GOLD if hsh < .6 else LIME, 1.3 - age * 1.3)

    # Landing: a ring of sparks thrown outward.
    dt = t - S.LAND
    if 0 <= dt < 1.8:
        for i in range(17):
            a = math.pi * (1.04 + .92 * i / 16)
            r = 4 + 26 * S.ease_out(dt / 1.8) * (.65 + .35 * ((i * 7) % 3) / 2)
            add(CX + r * math.cos(a) * 1.1, SOIL - 6 + r * math.sin(a), "+✦✴"[i % 3], GOLD if i % 2 else IVORY, 1.4 - dt / 1.3)

    # A glint rides above the growing tip.
    if S.SPROUT < t < S.TOP - 2:
        g = S.growth(t)
        x, y = stem_xy(g)
        add(x + sway(t, g), y - 8, "+", col(210, 255, 160), .6 + .4 * S.beat_pulse(t, 1))
    for b in S.BRANCHES:
        dt = t - b["t"]
        if 0 <= dt < 1.5:
            x, y = stem_xy(b["at"])
            for j in range(4):
                add(x - b["side"] * (4 + 2 * j), y - 2 - dt * 5 - (j % 2) * 4, "✦" if j else "+", LIME, 1.2 - dt / 1.25)

    # Anticipation: motes spiral into the bud.
    if S.TOP - 1 < t < S.OPEN + .5:
        env = S.ramp(t, S.TOP - 1, S.TOP) * (1 - S.ramp(t, S.OPEN, S.OPEN + .5))
        for a, ph, c, gph, _ in POLLEN[:24]:
            u = ((t - S.TOP) * .6 + ph) % 1
            r = 24 * (1 - u) + 7
            add(CX + r * math.cos(a + u), BLOOM_Y + r * .8 * math.sin(a + u), gph, CYAN if c else GOLD, min(1, u * 3) * env)

    # Each opening petal throws a spark.
    cx = CX + sway(t, 1.0)
    for i, t0 in enumerate(S.PETALS):
        dt = t - t0
        if 0 <= dt < 1.2:
            a = -math.pi / 2 + (ORDER[i % 8] + .5 * (i // 8)) * math.tau / 8
            r = 22 + 5 * dt
            add(cx + r * math.cos(a), BLOOM_Y + r * math.sin(a), "+", GOLD if i >= 8 else CYAN, 1.3 - dt)

    # Burst when the last petal opens.
    dt = t - S.FULL
    if 0 <= dt < 2.2:
        for i in range(28):
            a = i * math.tau / 28
            r = 21 + 14 * S.ease_out(dt / 2.2) - (i % 2) * 3
            add(CX + r * math.cos(a), BLOOM_Y + r * math.sin(a), "+★✦"[i % 3], IVORY if i % 2 else CYAN, 1.3 - dt / 1.7)

    # Pollen drifting out from the open flower.
    bl = S.bloom(t)
    if bl > .02:
        for i, (a, ph, c, gph, sp_) in enumerate(POLLEN):
            u = (t * .2 * sp_ + ph) % 1
            r = 22 + 14 * u
            aa = a + .6 * u
            x, y = CX + r * math.cos(aa), BLOOM_Y + r * math.sin(aa) * .85 + 18 * u * u
            tw = .8 + .2 * math.sin(t * 6 + i)
            add(x, y, gph, CYAN if c else GOLD, bl * 1.6 * math.sin(math.pi * u) * tw)
        # Highlights sitting between the petal tips.
        if t > S.FULL - .3:
            for k in range(8):
                a = -math.pi / 2 + (k + .5) * math.tau / 8 + .05 * S.wave(t, 6)
                tw = .5 + .5 * math.sin(t * math.tau / (S.BEAT * 4) + k * 1.6)
                add(cx + 20.5 * math.cos(a), BLOOM_Y + 20.5 * math.sin(a), "❖☆"[k % 2], GOLD if k % 2 == 0 else IVORY, bl * (.6 + .4 * tw))

    # Fireflies released by the dissolving plant sink into the soil.
    for x, y, t0, dur, drift, h, gph in MOTES:
        u = (t - t0) / dur
        if 0 <= u < 1:
            f = S.ease(u) * .6 + u * .4
            yy = y - 5 * math.sin(math.pi * min(1, u * 2.5)) * (1 - u) + (SOIL - 4 - y) * f
            xx = x + drift * math.sin(math.pi * u) + 1.5 * math.sin(u * 9 + h * 6)
            add(xx, yy, gph, mix(GOLD, LIME, h), min(1, .5 + u * 5) * (1 - max(0, u - .7) / .3))
    return out


# ---------------------------------------------------------------- frame

def render(n):
    t = (n % S.FRAMES) / S.FPS
    life, bl = S.life(t), S.bloom(t)
    flick = 1 + .03 * S.wave(t, 53) + .02 * S.wave(t, 131, .3)
    pulse = S.beat_pulse(t) * bl

    glow_c = mix(col(30, 120, 70), col(40, 150, 150), bl)
    land = math.exp(-(t - S.LAND) * 1.8) if t >= S.LAND else 0.0
    rgb = ROOM * flick
    rgb += (WALL_GLOW * life * .55)[..., None] * glow_c
    rgb += (DESK_GLOW * STREAK * (life * .75 + .12 * pulse))[..., None] * mix(glow_c, col(200, 150, 60), .35 * bl)
    if land > .01:
        rgb += (DESK_GLOW * land * .5)[..., None] * col(200, 140, 50)

    # Glass picks up the plant's light.
    g = GLASS_RGB.copy()
    lit = GLASS_MASK & ~CORK
    g[lit] += glow_c * (.36 * life + .1 * pulse) + col(90, 70, 30) * land
    rgb[GLASS_MASK] = g[GLASS_MASK]

    rgb[INNER] = BGA
    soil = EARTH_RGB.copy()
    near = np.exp(-(((XX - CX) / 22) ** 2 + ((YY - SOIL - 8) / 12) ** 2))
    soil += (near * (.35 * life + .9 * land))[..., None] * col(120, 80, 30)
    rgb[EARTH] = soil[EARTH]

    # Warm ripple running out through the soil and along the surface.
    dt = t - S.LAND
    if 0 <= dt < 2.2:
        d = np.hypot(XX - CX, (YY - SOIL) * 1.3)
        ring = np.exp(-((d - dt * 20) / 2.5) ** 2) * (1 - dt / 2.2)
        add = ring[..., None] * col(230, 160, 60)
        rgb[EARTH] += add[EARTH]

    solid = ~AIR

    moss_c = ramp3(mix(col(84, 120, 60), col(150, 240, 120), life), mix(col(52, 86, 48), col(60, 170, 90), life), col(30, 60, 40), MOSS_K)
    rgb[MOSS] = moss_c[MOSS]
    solid = solid | MOSS

    # Faint sheen and condensation beads on the glass.
    rgb[SHINE] = mix(col(40, 66, 72), col(70, 140, 140), life)
    solid = solid | SHINE
    for x, y0, y1, ph in DROPS:
        u = (t / S.LOOP * 3 + ph) % 1
        # Stick-slip: the bead pauses, then slides.
        f = u - math.sin(math.tau * 3 * u) / (math.tau * 3) * .9
        y = int(y0 + f * (y1 - y0))
        a = min(1, u * 6, (1 - u) * 6)
        for j in range(8):
            yy = y - j
            if AIR[yy, x]:
                rgb[yy, x] = mix(BGA, col(130, 190, 200) if j < 2 else col(44, 80, 90), a * (1 - j / 9))
                solid[yy, x] = True

    L = Layer()
    if S.LAND < t < S.LOOP - .2:
        draw_all(L, t)
        if t > S.RELEASE:
            # Just before letting go, each pixel warms to gold.
            left = DISSOLVE - t
            warm = L.a & (left < .6)
            k = np.clip(1 - left[warm] / .6, 0, 1)[:, None]
            L.rgb[warm] = L.rgb[warm] + (col(230, 220, 110) - L.rgb[warm]) * k * .8
            L.a &= left > 0
    sp = seed_pos(t)
    if sp:
        if t > S.FULL:      # clear a little air around the newborn seed
            L.a &= np.hypot(XX - sp[0], (YY - sp[1]) * .8) > 5.5 * sp[2]
        draw_seed(L, *sp, t)
    draw_moth(L, t)
    rgb[L.a] = L.rgb[L.a]
    solid = solid | L.a
    return fold(rgb, solid, sparkles(t))


def fold(rgb, solid, sparks):
    """Turn each vertical pixel pair into one cell."""
    top, bot = rgb[0::2], rgb[1::2]
    st, sb = solid[0::2], solid[1::2]
    both = st & sb
    ch = np.full((H, W), 32, np.uint16)
    ch[both] = FULL
    ch[st & ~sb] = UPPER
    ch[sb & ~st] = LOWER
    # Where both halves are filled, lean toward the brighter one so thin
    # bright lines such as roots stay crisp.
    lt, lb = top.sum(-1, keepdims=True), bot.sum(-1, keepdims=True)
    w = np.where(np.abs(lt - lb) > 150, np.where(lt > lb, .8, .2), .5)
    c = np.where(both[..., None], top * w + bot * (1 - w), np.where(st[..., None], top, bot))

    free = ~(st | sb) & SAFE[0::2] & SAFE[1::2]

    def stamp(cx, cy, g, colr):
        if 0 <= cx < W and 0 <= cy < H and free[cy, cx]:
            ch[cy, cx] = g
            c[cy, cx] = colr

    for x, y, gph, colr in sparks:
        cx, cy = int(round(x)), int(y // 2)
        if gph != "+":
            stamp(cx, cy, ord(gph), colr)
        elif 2 <= cx < W - 2 and 1 <= cy < H - 1 and free[cy - 1:cy + 2, cx - 2:cx + 3].all():
            # A larger glint built from blocks, for accents that read at a glance.
            near, far = mix(BGA, colr, .7), mix(BGA, colr, .35)
            for s in (-1, 1):
                stamp(cx + s, cy, UPPER, near)
                stamp(cx + 2 * s, cy, UPPER, far)
            stamp(cx, cy - 1, FULL, far)
            stamp(cx, cy + 1, UPPER, far)
            stamp(cx, cy, FULL, colr)
        else:
            stamp(cx, cy, ord("✦"), colr)
    # Round colours to steps of 2; it keeps the package small.
    q = (np.clip(np.rint(c), 0, 255).astype(np.uint8)) & 0xFE
    q[ch == 32] = 0
    return ch, q


def frame(n):
    ch, q = render(n)
    out = np.empty((H, W, 5), np.uint8)
    out[..., 0] = ch & 255
    out[..., 1] = ch >> 8
    out[..., 2:] = q
    return out


if __name__ == "__main__":
    ch, _ = render(int(sys.argv[1]) if len(sys.argv) > 1 else 1100)
    print("\n".join("".join(map(chr, row)) for row in ch))
