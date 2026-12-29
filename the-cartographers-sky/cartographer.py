"""The Cartographer's Sky: the picture.

Every frame is a 160 x 45 grid of cells. A cell holds one character and one
ink colour over a single background colour shared by the whole piece. Any
star glyph shows that background around it, so the night sky and the chart's
star field share the same deep indigo: the chart is a night-washed plate
set in a vellum scroll.

    python cartographer.py 1400     # print one frame as text
"""
import math
import random
import sys

import numpy as np

import score as S

W, H = 160, 45
BG = (12, 14, 32)
BGA = np.array(BG, np.float32)
FW, FH = S.FIELD_W, S.FIELD_H

WX0, WX1, WY0, WY1 = 27, 133, 2, 21
DESK_TOP = 22

FULL, UPPER, LOWER = 0x2588, 0x2580, 0x2584
WHITE = (255, 252, 240)


def mix(a, b, k):
    k = S.clamp(k)
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def dim(c, k):
    return mix(BG, c, k)


class Canvas:
    def __init__(self):
        self.ch = np.full((H, W), 32, np.uint16)
        self.rgb = np.zeros((H, W, 3), np.float32)

    def copy(self):
        c = Canvas.__new__(Canvas)
        c.ch, c.rgb = self.ch.copy(), self.rgb.copy()
        return c

    def put(self, x, y, g, col):
        if 0 <= x < W and 0 <= y < H:
            self.ch[y, x] = ord(g) if isinstance(g, str) else g
            self.rgb[y, x] = col

    def rect(self, x0, y0, x1, y1, col):
        self.ch[y0:y1, x0:x1] = FULL
        self.rgb[y0:y1, x0:x1] = col

    def sprite(self, x0, y0, rows, pal):
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c in pal:
                    self.put(x0 + i, y0 + j, FULL, pal[c])

    def tobytes(self):
        out = np.empty((H, W, 5), np.uint8)
        out[..., 0] = self.ch & 255
        out[..., 1] = self.ch >> 8
        out[..., 2:] = np.clip(np.rint(self.rgb), 0, 255).astype(np.uint8)
        out[self.ch == 32, 2:] = 0
        return out.tobytes()


YY, XX = np.mgrid[0:H, 0:W]


def flicker(t):
    """Lamp flicker: sines whose cycle counts divide the loop exactly."""
    w = 2 * math.pi * t / S.LOOP
    return 0.5 * math.sin(w * 37) + 0.3 * math.sin(w * 91 + 1.3) + 0.2 * math.sin(w * 173 + 0.4)


def window_mask():
    """A broad window with arched shoulders."""
    m = np.zeros((H, W), bool)
    for y in range(WY0, WY1):
        r = y - WY0
        inset = [10, 6, 3, 2, 1][r] if r < 5 else 0
        m[y, WX0 + inset:WX1 - inset] = True
    return m


WIN = window_mask()


def dilate(m, rx, ry):
    out = m.copy()
    p = np.pad(m, ((ry, ry), (rx, rx)))
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            if (dx / (rx + .5)) ** 2 + (dy / (ry + .5)) ** 2 <= 1.1:
                out |= p[ry + dy:ry + dy + H, rx + dx:rx + dx + W]
    return out


LAMP_X, LAMP_Y = 12, 28   # centre of the flame
POT = (147, 35)
BRASS = {'h': (252, 220, 140), 'b': (204, 152, 66), 'd': (132, 88, 38), 'k': (84, 54, 26)}


def build_room():
    cv = Canvas()
    cv.ch[:] = FULL
    # Exponential light falloff from the lamp.
    d = np.hypot(XX - LAMP_X, (YY - LAMP_Y) * 2.0)
    light = np.exp(-(d / 44.0) ** 1.3)
    wall = np.array([27, 21, 30.0]) + light[..., None] * np.array([130, 70, 28.0])
    wall[(XX % 10) == 5] *= 0.86
    cv.rgb[:] = wall

    outer, mid, inner = dilate(WIN, 4, 2), dilate(WIN, 3, 2), dilate(WIN, 1, 1)
    frame = np.array([72, 46, 36.0]) + light[..., None] * np.array([120, 70, 30.0])
    cv.rgb[outer] = frame[outer] * 0.7
    cv.rgb[mid] = frame[mid] * 1.1
    cv.rgb[inner] = frame[inner] * 0.6
    cv.ch[WIN] = 32

    rng = random.Random(7)
    grain = np.ones((H, W))
    for y in range(DESK_TOP, H):
        x = 0
        while x < W:
            n = rng.randint(14, 40)
            grain[y, x:x + n] = rng.uniform(0.965, 1.03)
            x += n
        if (y - DESK_TOP) % 6 == 5:
            grain[y] *= 0.87
    dl = np.exp(-(np.hypot(XX - 14, (YY - 36) * 2.4) / 72.0) ** 1.2)
    desk = (np.array([60, 35, 25.0]) + dl[..., None] * np.array([122, 70, 30.0])) * grain[..., None]
    cv.rgb[DESK_TOP:] = desk[DESK_TOP:]
    cv.rgb[DESK_TOP] = desk[DESK_TOP] * 0.68
    cv.rgb[H - 1] = desk[H - 1] * 0.55
    for x in range(WX0 - 6, WX1 + 6):
        cv.rgb[WY1, x] = np.array([118, 78, 50.0]) + light[WY1, x] * np.array([120, 70, 30.0])

    draw_shelf(cv)
    draw_telescope(cv)
    draw_inkpot(cv)
    draw_lamp(cv)
    return cv, light.astype(np.float32)


def draw_shelf(cv):
    """A shelf of star atlases on the left wall."""
    x = 3
    for wdt, hgt, c in [(3, 7, (128, 48, 44)), (2, 8, (54, 96, 88)), (3, 6, (160, 118, 56)),
                        (2, 7, (84, 70, 128)), (3, 8, (140, 76, 44)), (2, 6, (70, 96, 64))]:
        cv.rect(x, 13 - hgt, x + wdt, 13, c)
        cv.rect(x + wdt - 1, 13 - hgt, x + wdt, 13, mix(c, (0, 0, 0), .3))
        cv.rect(x, 14 - hgt, x + wdt - 1, 15 - hgt, mix(c, (235, 195, 120), .55))
        x += wdt
    cv.rect(2, 13, 20, 14, (120, 78, 46))
    cv.rect(4, 14, 6, 15, (80, 50, 32))
    cv.rect(16, 14, 18, 15, (80, 50, 32))


def draw_telescope(cv):
    """Brass refractor on a wooden tripod, aimed up at the window."""
    px, py = 148, 13
    for y in range(py, 26):
        s = int(round((y - py) * .42))
        cv.put(px, y, FULL, (58, 38, 30))
        for x, c in ((px - s, (122, 80, 48)), (px + s, (92, 60, 38))):
            cv.put(x, y, FULL, c)
            cv.put(x + 1, y, FULL, mix(c, (0, 0, 0), .3))
    # The tube is a tapered capsule around the segment A-B, in square units.
    ax, ay, bx, by = 140.5, 9.0, 155.0, 32.0
    vx, vy = bx - ax, by - ay
    L = math.hypot(vx, vy)
    for y in range(2, 21):
        for x in range(136, 160):
            qx, qy = x + .5 - ax, y * 2 + 1 - ay
            u = (qx * vx + qy * vy) / (L * L)
            v = (qx * vy - qy * vx) / L
            if not 0 <= u <= 1:
                continue
            r = 3.1 if u < .5 else 2.4 if u < .86 else 1.4
            if abs(v) <= r:
                c = BRASS['h'] if v < -r * .3 else BRASS['d'] if v > r * .45 else BRASS['b']
                if u < .08 or abs(u - .5) < .035 or abs(u - .86) < .035:
                    c = BRASS['k'] if v > 0 else BRASS['d']
                cv.put(x, y, FULL, c)


def draw_inkpot(cv):
    pal = {'g': (42, 62, 112), 'h': (124, 160, 218), 'd': (28, 38, 74), 'b': BRASS['b'],
           'l': (226, 204, 156), 's': (34, 20, 16), 'k': BRASS['d']}
    cv.sprite(POT[0] - 6, POT[1], [
        "....bbbbbk....",
        ".....gggd.....",
        "...gggggggd...",
        "..ghgggggggd..",
        ".ghggllllgggd.",
        ".ghggllllgggd.",
        ".ggggggggggdd.",
        "..ssssssssssss",
    ], pal)


def draw_lamp(cv):
    cv.sprite(LAMP_X - 7, LAMP_Y + 4, [
        ".....kbbbk.....",
        "....dhbbbdd....",
        "..bbhhbbbbbdd..",
        ".bbhhbbbbbbbdd.",
        ".bbhhbbbbbbbdd.",
        "..bbbbbbbbbdd..",
        "....dbbbbdd....",
        "......hbd......",
        "......hbd......",
        "....bhbbbdd....",
        "..bhhbbbbbbdd..",
        ".kkkkkkkkkkkkk.",
    ], BRASS)


def draw_flame(cv, t):
    """Glowing glass chimney around a teardrop flame."""
    f = flicker(t)
    x, y = LAMP_X, LAMP_Y
    for i, half in enumerate([2, 2, 2, 2, 3, 4, 5, 5, 5, 5, 4, 3]):
        row = y - 8 + i
        for j in range(-half, half + 1):
            g = S.clamp(1.05 - math.hypot(j, (row - y) * 1.6) / 11 + .08 * f)
            col = mix((128, 70, 40), (255, 178, 84), g)
            if j == -half and half > 2:
                col = mix(col, (255, 236, 190), .45)
            cv.put(x + j, row, FULL, col)
    sway = 1 if f > .4 else -1 if f < -.4 else 0
    for k in range(4 if f > .2 else 3, -3, -1):
        half = {4: 0, 3: 0, 2: 1, 1: 1, 0: 2, -1: 2, -2: 1}[k]
        cx = x + (sway if k >= 2 else 0)
        for j in range(-half, half + 1):
            core = abs(j) < half or (half == 0 and k < 3)
            cv.put(cx + j, y - k, FULL, (255, 250, 225) if core else (255, 214, 120))


# ------------------------------------------------------------------ stars
def sparkle(cv, x, y, g, col, k=1.0, rays=0.0, clip=None, jewel=0.0):
    """A star glyph. Diffraction rays help the brightest stars carry on a phone."""
    if k <= 0.03:
        return

    def ok(a, b):
        return 0 <= a < W and 0 <= b < H and (clip is None or clip(a, b))
    if rays > 0.05:
        n = min(5, 1 + int(rays * 3.5))
        for i in range(1, n + 1):
            s = k * min(1, .5 + rays) * (1.1 - i / (n + .6))
            gch = '━' if rays > .45 and i <= 1 + rays * 1.5 else '─'
            for sg in (-1, 1):
                if ok(x + sg * i, y):
                    cv.put(x + sg * i, y, gch, dim(col, s))
        if rays > .3:
            for sg in (-1, 1):
                if ok(x, y + sg):
                    cv.put(x, y + sg, '┃' if rays > .6 else '│', dim(col, k * min(1, rays + .25) * .85))
                if rays > 1.0 and ok(x, y + 2 * sg):
                    cv.put(x, y + 2 * sg, '│', dim(col, k * .4))
    if jewel > .05:
        for dx in (-2, 2):
            for dy in (-1, 1):
                if ok(x + dx, y + dy):
                    cv.put(x + dx, y + dy, '✦', dim(col, k * jewel))
    if ok(x, y):
        cv.put(x, y, g, dim(mix(col, WHITE, .35), k))


def stroke_cells(a, b, gap=2.6):
    """Rasterise a segment on a grid of half rows (the DDA line algorithm).

    The half blocks ▀ and ▄ double the vertical resolution, so a (2, 1)
    step becomes an even 45 degree staircase.
    """
    (x0, y0), (x1, y1) = a, b
    X0, Y0, X1, Y1 = x0, 2 * y0 + .5, x1, 2 * y1 + .5
    n = int(max(abs(X1 - X0), abs(Y1 - Y0)) * 4)
    L = S.seg_len(a, b)
    cells = {}
    for i in range(n + 1):
        u = i / n
        if u * L < gap or (1 - u) * L < gap:
            continue
        X = int(math.floor(X0 + (X1 - X0) * u + .5))
        Y = int(math.floor(Y0 + (Y1 - Y0) * u + .01))
        cells.setdefault((X, Y // 2), [set(), u])[0].add(Y % 2)
    return [(x, y, FULL if len(s) == 2 else LOWER if 1 in s else UPPER, u) for (x, y), (s, u) in cells.items()]


for _st in S.STROKES:
    _st["cells"] = stroke_cells(_st["a"], _st["b"])


def build_field_stars():
    """Faint stars in one tile that repeats every SKY_TRAVEL columns."""
    rng = random.Random(1229)
    P, stars = S.SKY_TRAVEL, []
    for _ in range(4000):
        if len(stars) == 8:
            break
        x, y = rng.randrange(P), rng.randrange(WY0, WY1)
        if all(min(abs(x - a), P - abs(x - a)) + 2 * abs(y - b) > 8 for a, b, *_ in stars):
            stars.append((x, y, rng.choice("✦✧✦☆"), rng.uniform(.4, .7), rng.randrange(8, 24),
                          rng.uniform(0, 6.28), rng.random()))
    return stars


FIELD_STARS = build_field_stars()


def in_win(x, y):
    return 0 <= x < W and 0 <= y < H and bool(WIN[y, x])


def sky_copies(t):
    """After the payoff the charted stars melt back into the sky while the
    same figures gather again one loop of travel upstream. This closes the
    loop without ever running the sky backwards."""
    sh = S.sky_shift(t)
    h = S.ease_io(S.ramp(t, S.HOLD_END + 1.0, S.FADE_END - .5))
    return [(o, w, live) for o, w, live in ((-sh, 1 - h, True), (S.SKY_TRAVEL - sh, h, False)) if w > 0]


def sky_cell(s, off):
    # Each star has its own sub-cell phase so the field never steps all at
    # once. The phase shrinks to nothing at alignment: every star is exact.
    jit = (((s["x"] * 7 + s["y"] * 13) % 10) / 10 - .45) * S.clamp(abs(off) / 3)
    return S.SKY[0] + s["x"] + int(math.floor(off + jit + .5)), S.SKY[1] + s["y"]


def draw_sky(cv, t, clip=in_win):
    # The turning sky.
    sh, g, P = S.sky_shift(t), S.glow(t), S.SKY_TRAVEL
    w = 2 * math.pi * t / S.LOOP
    for x, y, gl, b, f, ph, jit in FIELD_STARS:
        tw = .72 + .28 * math.sin(w * f + ph)
        for X in range(WX0 + int(math.floor(x - sh + jit)) % P, WX1, P):
            if clip(X, y):
                cv.put(X, y, gl, dim((165, 185, 255), b * tw * (1 - .5 * g)))
    for off, wt, live in sky_copies(t):
        if live and S.ALIGN <= t < S.HOLD_END + .75:
            continue    # each twin is covered exactly by its charted star
        for s in S.STARS:
            X, Y = sky_cell(s, off)
            age = t - s["t"] + .4
            k, col, rays = (.9, (205, 218, 255), .4) if s["lead"] else (.75, (205, 218, 255), 0)
            if live and age >= 0:
                # The star outside answers just before its twin is plotted.
                pulse = math.exp(-age * 1.4)
                k = 1.0
                col = mix(col, S.CONSTELLATIONS[s["c"]]["color"], .45 + .5 * pulse)
                rays = (.45 if s["lead"] else .12) + .8 * pulse
            sparkle(cv, X, Y, '★' if s["lead"] else '✦', col, k * wt, rays, clip)


# ------------------------------------------------------------------ chart
VELLUM = (234, 206, 152)
VELLUM_D = (178, 138, 88)
VELLUM_DD = (118, 82, 50)


def sheet_cells(ox, oy, g):
    """Cells of the vellum scroll around a field at (ox, oy)."""
    edge = mix(VELLUM, (255, 240, 190), g)
    edge_d = mix(VELLUM_D, (250, 200, 110), g)
    out = {}
    x0, x1 = ox - 3, ox + FW + 3
    for x in range(x0, x1):
        tick = ox <= x < ox + FW and (x - ox) // 6 % 2
        out[x, oy - 1] = mix(edge, edge_d, .35 if tick else 0)
        out[x, oy + FH] = mix(edge, edge_d, .8 if tick else .45)
    for y in range(oy, oy + FH):
        for i in range(3):
            out[x0 + i, y] = edge
            out[x1 - 1 - i, y] = mix(edge, edge_d, .4)
    for cx in (x0 - 4, x1):
        for i in range(4):
            c = mix(mix((252, 232, 186), WHITE, g * .5), VELLUM_DD, abs(i / 3 - .3) * 1.2)
            for y in range(oy - 1, oy + FH + 1):
                out[cx + i, y] = c
        for y in (oy - 2, oy + FH + 1):
            out[cx + 1, y], out[cx + 2, y] = BRASS['b'], BRASS['d']
    return out


def draw_sheet(cv, t, ox, oy):
    v, g = S.clamp(S.veil(t)), S.glow(t)
    if v <= .01:
        return
    if (ox, oy) == S.DESK:
        cv.rgb[oy:oy + FH + 2, ox - 5:ox + FW + 9] *= .72
    # The plate is opaque over the desk but lets the sky show through.
    for y in range(oy, oy + FH):
        for x in range(ox, ox + FW):
            if not WIN[y, x]:
                if v > .5:
                    cv.ch[y, x] = 32
    if v > .5:
        for y in range(2, FH - 1, 4):
            for x in range(4, FW - 2, 8):
                if not WIN[oy + y, ox + x]:
                    cv.put(ox + x, oy + y, '·', dim((210, 170, 120), .5))
        for cx, cy, gl in ((0, 0, '╭'), (FW - 1, 0, '╮'), (0, FH - 1, '╰'), (FW - 1, FH - 1, '╯')):
            cv.put(ox + cx, oy + cy, gl, dim(VELLUM, .8))
    for (x, y), c in sheet_cells(ox, oy, g).items():
        if 0 <= y < H:
            cv.put(x, y, FULL, mix((150, 96, 40), c, 1 - (1 - v) * 1.3))


def draw_threads(cv, t, ox, oy):
    """Faint guide threads from each charted star up to its twin."""
    if not S.LIFT_START < t < S.ALIGN:
        return
    k = .5 * math.sin(math.pi * S.ramp(t, S.LIFT_START + 1, S.ALIGN))
    off = -S.sky_shift(t)
    for s in S.STARS:
        if not s["lead"]:
            continue
        X, Y = sky_cell(s, off)
        for y in range(Y + 1, oy + s["y"]):
            if in_win(X, y) and y < oy - 1:
                cv.put(X, y, '┊', dim(S.CONSTELLATIONS[s["c"]]["color"], k))


def draw_ink(cv, t, ox, oy):
    left = S.ink_left(t)
    if left <= .02:
        return
    g = S.glow(t)
    shining = S.ALIGN <= t < S.HOLD_END + .75
    burst = math.exp(-(t - S.ALIGN) * 1.1) if t >= S.ALIGN else 0.0
    home = (ox, oy) == S.DESK

    def clip(x, y):
        if home:
            return ox <= x < ox + FW and oy <= y < oy + FH
        return in_win(x, y) or (ox <= x < ox + FW and oy <= y < oy + FH and cv.ch[y, x] != FULL) \
            or (ox <= x < ox + FW and oy <= y < oy + FH and S.veil(t) > .5)

    for st in S.STROKES:
        if t < st["t0"]:
            continue
        c = S.CONSTELLATIONS[st["c"]]
        prog = S.ramp(t, st["t0"], st["t1"])
        fl = math.exp(-(t - c["done"]) * 2.0) if t >= c["done"] else 0
        col = mix((222, 182, 126), c["color"], .6 + .4 * g)
        for x, y, gl, u in st["cells"]:
            if u <= prog and clip(ox + x, oy + y):
                wet = math.exp(-(prog - u) * 5) if prog < 1 else 0
                wave = .5 + .5 * math.sin(x * .15 + y * .3 - t * 3.2) if shining else 0
                k = .68 + .15 * g + .35 * fl + .4 * wet + .15 * wave + .3 * burst
                cv.put(ox + x, oy + y, gl, dim(mix(col, WHITE, .6 * max(wet, fl * .6, burst * .7)), k * left))
    for s in S.STARS:
        age = t - s["t"]
        if age < 0:
            continue
        c = S.CONSTELLATIONS[s["c"]]
        pop = math.exp(-age * 2.2)
        fl = math.exp(-(t - c["done"]) * 2.0) if t >= c["done"] else 0
        col = mix((255, 226, 170), c["color"], .3 + .45 * g)
        gl, jewel = s["plot"], 0
        rays = (.65 if s["lead"] else .46) + .8 * pop + .5 * fl + .2 * g
        if shining:
            # The payoff: every star opens into its filled form.
            gl = s["shine"]
            tw = .5 + .5 * math.sin(t * 4.2 + s["x"] * .7)
            rays = (.9 if s["lead"] else .4) + .2 * tw + .5 * burst
            col = mix(c["color"], WHITE, .4 + .6 * burst)
            jewel = .7 if s["lead"] else 0
        sparkle(cv, ox + s["x"], oy + s["y"], gl, col, left, min(rays, 1.3), clip, jewel)


def draw_burst(cv, t):
    """A ring of starlight spreads through the window when the chart locks in."""
    age = t - S.ALIGN
    if not 0 <= age < 3.0:
        return
    cx, cy = 80, 11
    R = age * 34
    k = (1 - age / 3.0)
    for y in range(WY0, WY1):
        for x in range(WX0, WX1):
            if WIN[y, x] and cv.ch[y, x] == 32 and (x * 7 + y * 13) % 5 == 0:
                d = abs(math.hypot(x - cx, (y - cy) * 2) - R)
                if d < 3:
                    cv.put(x, y, '✦' if d < 1.5 else '✧', dim((255, 230, 180), k * (1 - d / 3)))


# ------------------------------------------------------------------ quill
HOME = (POT[0], POT[1])


def quill_pos(t):
    def F(p):
        return (S.DESK[0] + p[0], S.DESK[1] + p[1])

    def at(s):
        return F((s["x"], s["y"]))

    def glide(a, b, u, hop=1.5):
        e = S.ease_io(u)
        return (a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e - hop * math.sin(math.pi * S.clamp(u)))
    stars = S.STARS
    if t < S.QUILL_OUT:
        return HOME
    if t < stars[0]["t"]:
        return glide(HOME, at(stars[0]), S.ramp(t, S.QUILL_OUT, stars[0]["t"]), 6)
    if t < stars[-1]["t"]:
        i = max(j for j, s in enumerate(stars) if s["t"] <= t)
        a, b = stars[i], stars[i + 1]
        return glide(at(a), at(b), S.ramp(t, a["t"] + .2, b["t"]), 1.0 if a["c"] == b["c"] else 3)
    s0 = S.STROKES[0]
    if t < s0["t0"]:
        return glide(at(stars[-1]), F(s0["a"]), S.ramp(t, stars[-1]["t"] + .2, s0["t0"]), 4)
    prev = None
    for st in S.STROKES:
        if t < st["t0"]:
            return glide(F(prev["b"]), F(st["a"]), S.ramp(t, prev["t1"] + .3, st["t0"]), 3)
        if t <= st["t1"]:
            u = S.ramp(t, st["t0"], st["t1"])
            a, b = F(st["a"]), F(st["b"])
            return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
        prev = st
    return glide(F(prev["b"]), HOME, S.ramp(t, prev["t1"] + .3, S.LIFT_START - .3), 4)


QUILL = [
    ".......www",
    ".....wwwws",
    "....wwwwss",
    "...wwwss..",
    "..wwws....",
    "..qws.....",
    ".q........",
    "n.........",
]


def draw_quill(cv, t):
    x, y = quill_pos(t)
    pal = {'w': (246, 240, 230), 's': (188, 178, 182), 'q': (214, 196, 160), 'n': (255, 214, 120)}
    cv.sprite(int(round(x)), int(round(y)) - len(QUILL) + 1, QUILL, pal)


ROOM, LIGHT = build_room()
# Coloured starlight that falls on the desk and frame at the payoff.
SPILL = np.zeros((H, W, 3), np.float32)
for _c in S.CONSTELLATIONS:
    _cx = S.SKY[0] + _c["stars"][0][0]
    _m = np.exp(-(((XX - _cx) / 22.0) ** 2) - (((YY - 24) / 12.0) ** 2))
    SPILL += (_m[..., None] * np.array(_c["color"]) * .13).astype(np.float32)


def frame(n):
    t = n / S.FPS
    cv = ROOM.copy()
    # Lamplight breathing, quantised so still cells compress well.
    f = round(flicker(t) * 3) / 3
    cv.rgb *= (1 + 0.07 * f * LIGHT)[..., None]
    g = round(S.glow(t) * 24) / 24
    if g > 0:
        cv.rgb += SPILL * g
    draw_flame(cv, t)
    draw_sky(cv, t)
    ox, oy = (int(round(v)) for v in S.chart_origin(t))
    draw_sheet(cv, t, ox, oy)
    draw_threads(cv, t, ox, oy)
    draw_burst(cv, t)
    draw_ink(cv, t, ox, oy)
    draw_quill(cv, t)
    return cv


if __name__ == "__main__":
    cv = frame(int(sys.argv[1]) if len(sys.argv) > 1 else 1400)
    for row in cv.ch:
        print("".join(chr(c) for c in row))
