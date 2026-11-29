"""Holiday Carousel — spinning Victorian Christmas carousel in Braille and glowing bulbs.

Techniques demonstrated for learners:
- 3D cylindrical-projection rotating candy-cane canopy stripes
- Depth-sorted elliptical carousel orbit (back horses -> mirrored column -> front horses)
- Parametric prancing horse silhouette flipped smoothly along the travel direction
- Beat-locked chasing fairy lights and periodic festive snowfall
"""
import math
import sys
import numpy as np

from score import FPS, FRAMES, beat_pulse

W, H = 122, 44
DOT_W, DOT_H = W * 2, H * 4         # 244 x 176 square-aspect Braille dot plane
CX = 122.0
BG_HEX = "#10172c"
BG = np.array([16, 23, 44], dtype=np.uint8)
BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)

YY, XX = np.mgrid[:DOT_H, :DOT_W].astype(np.float64)
RNG = np.random.default_rng(1224)
NOISE = RNG.random((DOT_H, DOT_W))

# Twinkling stars across the crisp cobalt winter-evening sky.
STAR_X = RNG.uniform(4.0, DOT_W - 4.0, 72)
STAR_Y = RNG.uniform(4.0, 96.0, 72)
STAR_PH = RNG.uniform(0.0, 2.0 * math.pi, 72)

# 180 cheerful snowflakes drifting diagonally across the plaza, looping seamlessly.
N_SNOW = 180
SN_X0 = RNG.uniform(0.0, DOT_W, N_SNOW)
SN_Y0 = RNG.uniform(0.0, 164.0, N_SNOW)
SN_VX = RNG.choice([1, 2], size=N_SNOW, p=[0.65, 0.35])
SN_VY = RNG.choice([1, 2, 3], size=N_SNOW, p=[0.45, 0.40, 0.15])
SN_PH = RNG.uniform(0.0, 2.0 * math.pi, N_SNOW)

# Festive fairground fairy-light palette: warm gold, ruby red, emerald, icy cyan, berry pink.
BULB_PALETTE = (
    (255, 214, 92),
    (252, 74, 82),
    (96, 232, 134),
    (102, 224, 252),
    (252, 124, 198),
)

# Four painted wooden carousel horses: (phase_offset, body_rgb, saddle_rgb, mane_rgb)
HORSES = (
    (0.0 * math.pi, (248, 242, 230), (232, 48, 60),  (242, 194, 86)),   # Ivory & Crimson
    (0.5 * math.pi, (246, 198, 118), (42, 174, 96),  (252, 238, 198)),  # Palomino & Emerald
    (1.0 * math.pi, (192, 224, 248), (64, 118, 236), (255, 214, 108)),  # Dapple Silver & Royal Blue
    (1.5 * math.pi, (238, 102, 86),  (252, 206, 86), (252, 244, 224)),  # Chestnut & Gold
)


def _paint(field, color, mask, rgb, alpha=1.0):
    if not np.any(mask):
        return
    c = np.asarray(rgb, dtype=np.float64)
    if alpha >= 0.999:
        field |= mask
        color[mask] = c
    else:
        ex = field & mask
        fr = (~field) & mask
        if np.any(ex):
            color[ex] = (1.0 - alpha) * color[ex] + alpha * c
        if np.any(fr):
            field |= fr
            color[fr] = c


def _glow(field, color, mask, rgb, strength=1.0):
    if not np.any(mask):
        return
    c = np.asarray(rgb, dtype=np.float64) * strength
    ex = field & mask
    fr = (~field) & mask
    if np.any(ex):
        color[ex] = np.clip(color[ex] + c, 0.0, 255.0)
    if np.any(fr):
        field |= fr
        color[fr] = np.clip(c, 0.0, 255.0)


def _disc(field, color, cx, cy, rad, rgb):
    m = ((XX - cx) ** 2 + (YY - cy) ** 2) <= (rad * rad)
    _paint(field, color, m, rgb)


def _segment(field, color, x0, y0, x1, y1, thick, rgb):
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy
    if l2 < 1e-6:
        return
    pad = thick + 2.0
    bx0 = max(0, int(math.floor(min(x0, x1) - pad)))
    bx1 = min(DOT_W, int(math.ceil(max(x0, x1) + pad)))
    by0 = max(0, int(math.floor(min(y0, y1) - pad)))
    by1 = min(DOT_H, int(math.ceil(max(y0, y1) + pad)))
    if bx0 >= bx1 or by0 >= by1:
        return
    gx = XX[by0:by1, bx0:bx1]
    gy = YY[by0:by1, bx0:bx1]
    t = np.clip(((gx - x0) * vx + (gy - y0) * vy) / l2, 0.0, 1.0)
    m = ((gx - (x0 + t * vx)) ** 2 + (gy - (y0 + t * vy)) ** 2) <= (thick * thick)
    if np.any(m):
        field[by0:by1, bx0:bx1] |= m
        color[by0:by1, bx0:bx1][m] = np.asarray(rgb, dtype=np.float64)


def _draw_lamppost(field, color, lx, ground_y, t, phase_off):
    """Draw a Victorian square lamppost wrapped in festive evergreen garland and warm lantern."""
    post_top = 64.0
    # Fluted dark iron post with brass trim rings.
    post = (np.abs(XX - lx) <= 1.8) & (YY >= post_top) & (YY <= ground_y)
    base = (np.abs(XX - lx) <= 4.2) & (YY >= ground_y - 9.0) & (YY <= ground_y)
    _paint(field, color, post | base, (64, 76, 98))
    _paint(field, color, (np.abs(XX - lx) <= 3.0) & (np.abs(YY - post_top) <= 1.5), (226, 186, 96))

    # Spiral evergreen garland and crimson ribbon bow wrapped around the post.
    gy = np.linspace(post_top + 8.0, ground_y - 12.0, 38)
    gx = lx + 2.4 * np.sin(gy * 0.28)
    for x_p, y_p in zip(gx, gy):
        _disc(field, color, x_p, y_p, 1.4, (46, 174, 88))
    _disc(field, color, lx, post_top + 7.5, 2.3, (238, 56, 68))

    # Glowing amber glass lantern cage & warm snow-pool halo.
    ly = post_top - 7.5
    flick = 0.92 + 0.08 * math.sin(t * 6.0 + phase_off)
    d_l = np.hypot(XX - lx, YY - ly)
    halo = (d_l < 24.0) & (NOISE < 0.095 * flick * (1.0 - d_l / 24.0))
    _glow(field, color, halo, (255, 206, 108), 0.9)
    glass = (np.abs(XX - lx) <= 4.2) & (YY >= ly - 4.5) & (YY <= ly + 5.0)
    _paint(field, color, glass, (255 * flick, 224 * flick, 134 * flick))
    # Pointed brass lantern cap.
    cap_y = ly - 10.0 + np.abs(XX - lx) * 0.95
    cap = (np.abs(XX - lx) <= 5.8) & (YY >= cap_y) & (YY <= ly - 4.2)
    _paint(field, color, cap, (216, 174, 88))


def _draw_horse(field, color, hx, hy, scale, facing, body_rgb, saddle_rgb, mane_rgb, stride, pole_top, pole_bot):
    """Draw a painted carousel horse on a spiraling golden brass pole."""
    # Spiraling brass pole spanning from canopy underside down to the wooden deck.
    pole = (np.abs(XX - hx) <= 1.15 * scale) & (YY >= pole_top) & (YY <= pole_bot)
    if np.any(pole):
        spiral = 0.65 + 0.35 * np.sin(YY[pole] * 0.55)
        field |= pole
        color[pole, 0] = 248.0 * spiral
        color[pole, 1] = 204.0 * spiral
        color[pole, 2] = 98.0 * spiral

    s = scale
    f = facing  # +1 faces right, -1 faces left

    # Flowing tail streaming behind the horse.
    _segment(field, color, hx - f * 9.5 * s, hy - 1.5 * s, hx - f * 14.5 * s, hy + 4.5 * s, 1.8 * s, mane_rgb)
    _segment(field, color, hx - f * 12.0 * s, hy + 1.5 * s, hx - f * 15.5 * s, hy + 7.5 * s, 1.3 * s, mane_rgb)

    # Prancing hind and fore legs animated gently with the bobbing stride!
    kick = 2.6 * math.sin(stride)
    # Hind legs
    _segment(field, color, hx - f * 7.0 * s, hy + 2.5 * s, hx - f * (10.0 + kick * 0.4) * s, hy + 11.5 * s, 1.6 * s, body_rgb)
    _segment(field, color, hx - f * 4.8 * s, hy + 2.5 * s, hx - f * (6.2 - kick * 0.4) * s, hy + 12.0 * s, 1.5 * s, body_rgb)
    # Fore legs (proudly lifted carousel prance)
    _segment(field, color, hx + f * 6.5 * s, hy + 1.5 * s, hx + f * (10.5 + kick * 0.5) * s, hy + 7.0 * s, 1.6 * s, body_rgb)
    _segment(field, color, hx + f * (10.5 + kick * 0.5) * s, hy + 7.0 * s, hx + f * (9.0 + kick * 0.6) * s, hy + 12.0 * s, 1.4 * s, body_rgb)
    _segment(field, color, hx + f * 4.5 * s, hy + 2.2 * s, hx + f * (6.2 - kick * 0.4) * s, hy + 11.8 * s, 1.4 * s, body_rgb)

    # Sculpted barrel torso (smooth horizontal ellipse).
    torso = (((XX - hx) / (10.2 * s)) ** 2 + ((YY - hy) / (4.8 * s)) ** 2) <= 1.0
    _paint(field, color, torso, body_rgb)

    # Bright festive saddle blanket & golden trim centered on the horse's back.
    saddle = (np.abs(XX - hx) <= 4.6 * s) & (YY >= hy - 5.2 * s) & (YY <= hy + 2.2 * s) & torso
    _paint(field, color, saddle, saddle_rgb)
    trim = (np.abs(XX - hx) <= 4.6 * s) & (np.abs(YY - (hy + 1.8 * s)) <= 1.0 * s) & torso
    _paint(field, color, trim, (255, 218, 108))

    # Proud arched neck, sculpted head, ears, and flowing mane.
    neck_x, neck_y = hx + f * 8.2 * s, hy - 2.0 * s
    head_x, head_y = hx + f * 11.5 * s, hy - 9.8 * s
    snout_x, snout_y = hx + f * 15.2 * s, hy - 7.8 * s
    _segment(field, color, neck_x, neck_y, head_x, head_y, 3.0 * s, body_rgb)
    _segment(field, color, head_x, head_y, snout_x, snout_y, 2.2 * s, body_rgb)
    # Perked ear + flowing golden mane along the back of the neck.
    _segment(field, color, head_x - f * 1.2 * s, head_y - 1.5 * s, head_x - f * 0.2 * s, head_y - 4.8 * s, 1.0 * s, body_rgb)
    _segment(field, color, neck_x - f * 2.4 * s, neck_y - 1.2 * s, head_x - f * 2.6 * s, head_y - 0.5 * s, 1.5 * s, mane_rgb)
    # Golden bridle & bright eye dot.
    _segment(field, color, head_x, head_y + 0.6 * s, snout_x, snout_y + 0.4 * s, 0.75 * s, (255, 216, 102))
    _disc(field, color, head_x + f * 1.2 * s, head_y - 0.3 * s, 0.85 * s, (22, 26, 42))


def image(frame):
    """Render one complete 122 x 44 frame as a 5-byte-per-cell Lab Player byte buffer."""
    t = frame / FPS
    t_loop = frame / FRAMES
    cycle = 2.0 * math.pi * t_loop
    spin = 2.0 * cycle              # Two joyful full rotations per 20-second loop
    pulse = beat_pulse(frame)

    field = np.zeros((DOT_H, DOT_W), dtype=bool)
    color = np.zeros((DOT_H, DOT_W, 3), dtype=np.float64)
    bulb_overlays = []

    # 1. Crisp cobalt holiday sky with twinkling stars and warm glow behind the carousel.
    d_warm = np.hypot((XX - CX) * 0.85, YY - 102.0)
    warm_aura = (d_warm < 86.0) & (NOISE < 0.048 * (1.0 - d_warm / 86.0))
    _glow(field, color, warm_aura, (255, 198, 98), 0.7)

    for sx, sy, sph in zip(STAR_X, STAR_Y, STAR_PH):
        ix, iy = int(round(sx)), int(round(sy))
        if 0 <= ix < DOT_W and 0 <= iy < DOT_H:
            tw = 0.55 + 0.45 * math.sin(cycle * 4.0 + sph)
            field[iy, ix] = True
            color[iy, ix] = (212 * tw, 226 * tw, 255 * tw)

    # 2. Festive evergreen holly bunting draped across both upper corners with fairy bulbs.
    for side in (-1.0, 1.0):
        bx0 = 0.0 if side < 0 else DOT_W - 64.0
        bx1 = 64.0 if side < 0 else DOT_W - 1.0
        xs = np.linspace(bx0, bx1, 44)
        u = np.linspace(0.0, 1.0, 44)
        # Graceful catenary swag sagging gently from the corner toward the roof peak.
        ys = (6.0 + 18.0 * u * (1.0 - u) * 3.0) if side < 0 else (6.0 + 18.0 * u * (1.0 - u) * 3.0)
        for idx_b, (x_b, y_b) in enumerate(zip(xs, ys)):
            _disc(field, color, x_b, y_b, 2.0, (44, 168, 86))
            if idx_b % 8 == 4:
                col_b = BULB_PALETTE[(idx_b // 8 + (0 if side < 0 else 2)) % len(BULB_PALETTE)]
                tw = 0.72 + 0.28 * math.sin(cycle * 8.0 + idx_b)
                bulb_overlays.append((int(round(y_b + 2.5)) // 4, int(round(x_b)) // 2, "●",
                                      tuple(int(min(255, c * tw)) for c in col_b)))

    # 3. Moonlit snowy town plaza with warm golden lamplight pools and flanking lampposts.
    plaza_y = 148.0
    plaza = YY >= plaza_y
    p_shade = np.clip(1.0 - (YY - plaza_y) / 30.0, 0.55, 1.0)
    # Warm golden light pool reflected onto the snow directly beneath the carousel & lamps.
    pool = (
        np.exp(-((XX - CX) / 68.0) ** 2) * 0.75
        + np.exp(-((XX - 20.0) / 22.0) ** 2) * 0.55
        + np.exp(-((XX - 224.0) / 22.0) ** 2) * 0.55
    )
    plaza_dots = plaza & ((YY < plaza_y + 3.0) | (NOISE < 0.72))
    if np.any(plaza_dots):
        field |= plaza_dots
        w_p = np.clip(pool[plaza_dots], 0.0, 1.0)
        s_p = p_shade[plaza_dots]
        color[plaza_dots, 0] = np.clip((144.0 + 82.0 * s_p) + 48.0 * w_p, 0.0, 255.0)
        color[plaza_dots, 1] = np.clip((166.0 + 68.0 * s_p) + 28.0 * w_p, 0.0, 255.0)
        color[plaza_dots, 2] = np.clip((206.0 + 44.0 * s_p) - 42.0 * w_p, 0.0, 255.0)

    _draw_lamppost(field, color, 20.0, 160.0, t, 0.0)
    _draw_lamppost(field, color, 224.0, 160.0, t, 2.4)

    # 4. Rotating red-and-gold carousel platform deck at the base.
    deck_top = 136.0
    deck_bot = 152.0
    deck_half = 72.0
    deck = (YY >= deck_top) & (YY <= deck_bot) & (np.abs(XX - CX) <= deck_half)
    if np.any(deck):
        # Rotating vertical crimson-and-gold skirt panels around the circular base!
        nx_d = np.clip((XX[deck] - CX) / deck_half, -0.999, 0.999)
        az_d = np.arcsin(nx_d) + spin
        stripe_d = np.sin(az_d * 8.0) >= 0.0
        lit_d = 0.58 + 0.42 * np.sqrt(1.0 - nx_d * nx_d)
        field |= deck
        color[deck, 0] = np.where(stripe_d, 218.0, 182.0) * lit_d
        color[deck, 1] = np.where(stripe_d, 46.0, 134.0) * lit_d
        color[deck, 2] = np.where(stripe_d, 56.0, 56.0) * lit_d
    # Burnished brass deck rails top and bottom.
    _paint(field, color, (np.abs(YY - deck_top) <= 1.5) & (np.abs(XX - CX) <= deck_half + 1.5), (252, 214, 112))
    _paint(field, color, (np.abs(YY - deck_bot) <= 1.5) & (np.abs(XX - CX) <= deck_half + 2.5), (228, 186, 94))

    # 5. Depth-sorted carousel interior: back horses -> gilded center column -> front horses.
    pole_top, pole_bot = 68.0, deck_top - 1.0
    orbit_rx, orbit_ry = 51.0, 7.5
    horse_items = []
    for idx_h, (ph, body_rgb, sad_rgb, mane_rgb) in enumerate(HORSES):
        a = spin + ph
        sin_a = math.sin(a)
        cos_a = math.cos(a)
        hx = CX + orbit_rx * cos_a
        # Joyful vertical bobbing wave synced to the 144 BPM waltz!
        bob = 7.5 * math.sin(cycle * 8.0 + idx_h * math.pi)
        hy = 109.0 + orbit_ry * sin_a + bob
        scale = 0.80 + 0.24 * (0.5 + 0.5 * sin_a)
        # Moving left on the near front half (sin_a > 0), right on the back half.
        facing = -1.0 if sin_a >= 0.0 else 1.0
        stride = cycle * 16.0 + idx_h * 1.5
        horse_items.append((sin_a, hx, hy, scale, facing, body_rgb, sad_rgb, mane_rgb, stride))

    # Back-half horses passing behind the mirrored center column.
    for item in sorted([h for h in horse_items if h[0] < 0.0], key=lambda x: x[0]):
        _, hx, hy, sc, fac, br, sr, mr, st = item
        _draw_horse(field, color, hx, hy, sc, fac, br, sr, mr, st, pole_top, pole_bot)

    # Gilded mirrored center column with rotating diamond brass moldings.
    col_half = 13.5
    column = (np.abs(XX - CX) <= col_half) & (YY >= pole_top) & (YY <= deck_top)
    if np.any(column):
        nx_c = np.clip((XX[column] - CX) / col_half, -0.999, 0.999)
        az_c = np.arcsin(nx_c) + spin
        panel = np.cos(az_c * 4.0)
        diamond = np.abs(np.sin(az_c * 4.0)) + np.abs(np.sin(YY[column] * 0.14))
        is_trim = (np.abs(panel) < 0.18) | (np.abs(diamond - 1.0) < 0.12)
        lit_c = 0.55 + 0.45 * np.sqrt(1.0 - nx_c * nx_c)
        field |= column
        color[column, 0] = np.where(is_trim, 252.0, 212.0) * lit_c
        color[column, 1] = np.where(is_trim, 212.0, 152.0) * lit_c
        color[column, 2] = np.where(is_trim, 114.0, 74.0) * lit_c

    # Front-half horses prancing across the foreground in full festive color!
    for item in sorted([h for h in horse_items if h[0] >= 0.0], key=lambda x: x[0]):
        _, hx, hy, sc, fac, br, sr, mr, st = item
        _draw_horse(field, color, hx, hy, sc, fac, br, sr, mr, st, pole_top, pole_bot)

    # 6. Rotating 3D candy-cane striped conical canopy, golden spire, and fluttering pennant.
    apex_y = 20.0
    eave_y = 58.0
    canopy_max_w = 78.0
    h_frac = np.clip((YY - apex_y) / (eave_y - apex_y), 0.0, 1.0)
    # Gently concave Victorian tent flare (h_frac ** 0.88).
    canopy_w = 2.0 + (canopy_max_w - 2.0) * (h_frac ** 0.88)
    canopy = (YY >= apex_y) & (YY <= eave_y) & (np.abs(XX - CX) <= canopy_w)
    if np.any(canopy):
        nx_k = np.clip((XX[canopy] - CX) / np.maximum(canopy_w[canopy], 1.0), -0.999, 0.999)
        az_k = np.arcsin(nx_k) + spin
        is_red = np.sin(az_k * 6.0) >= 0.0
        lit_k = 0.58 + 0.42 * np.sqrt(1.0 - nx_k * nx_k)
        field |= canopy
        color[canopy, 0] = np.where(is_red, 238.0, 255.0) * lit_k
        color[canopy, 1] = np.where(is_red, 44.0, 244.0) * lit_k
        color[canopy, 2] = np.where(is_red, 56.0, 222.0) * lit_k

    # Golden finial spire and lively fluttering crimson holiday pennant at the peak.
    _segment(field, color, CX, 7.0, CX, apex_y + 1.0, 1.2, (255, 220, 108))
    _disc(field, color, CX, apex_y, 2.8, (255, 226, 124))
    _disc(field, color, CX, 7.5, 2.0, (255, 242, 168))
    # Waving triangular crimson pennant fluttering to the right of the spire.
    fx = XX - (CX + 1.0)
    wave_y = 11.5 + 1.4 * np.sin(fx * 0.35 - cycle * 8.0)
    pennant = (fx >= 0.0) & (fx <= 18.0) & (np.abs(YY - wave_y) <= 3.6 * (1.0 - fx / 19.0))
    _paint(field, color, pennant, (248, 56, 68))

    # 7. Scalloped golden frieze with 16 chasing multicolored fairy lights synced to the waltz!
    frieze_bot = 68.5 + 2.6 * np.abs(np.sin((XX - CX) * 0.19 + spin * 2.0))
    frieze = (YY >= eave_y) & (YY <= frieze_bot) & (np.abs(XX - CX) <= canopy_max_w)
    _paint(field, color, frieze, (198, 146, 56))
    _paint(field, color, (np.abs(YY - eave_y) <= 1.2) & (np.abs(XX - CX) <= canopy_max_w), (255, 228, 128))
    _paint(field, color, (np.abs(YY - frieze_bot) <= 1.2) & (np.abs(XX - CX) <= canopy_max_w), (255, 220, 114))

    # 16 chasing fairy bulbs racing around the scalloped canopy frieze!
    chase_step = frame // 4
    for b_i in range(16):
        bx = CX - 72.0 + b_i * (144.0 / 15.0)
        by = 63.5
        is_bright = ((b_i - chase_step) % 4 == 0)
        base_c = BULB_PALETTE[b_i % len(BULB_PALETTE)]
        boost = (1.15 if is_bright else 0.72) + 0.18 * pulse
        rgb_b = tuple(int(min(255, c * boost)) for c in base_c)
        bulb_overlays.append((int(round(by)) // 4, int(round(bx)) // 2, "●", rgb_b))

    # Recessed dark wooden nameplate panel centered on the front carousel base.
    plaque = (YY >= 153.0) & (YY <= 169.0) & (np.abs(XX - CX) <= 37.0)
    plaque_rim = (YY >= 152.0) & (YY <= 170.0) & (np.abs(XX - CX) <= 38.5) & (~plaque)
    field &= ~plaque
    _paint(field, color, plaque_rim, (244, 204, 108))

    # 8. Crisp festive snowfall drifting diagonally across the carousel and town square.
    for i in range(N_SNOW):
        sx = (SN_X0[i] + SN_VX[i] * DOT_W * t_loop + 3.5 * math.sin(cycle * 3.0 + SN_PH[i])) % DOT_W
        sy = (SN_Y0[i] + SN_VY[i] * 164.0 * t_loop) % 164.0
        ix, iy = int(round(sx)), int(round(sy))
        if 0 <= ix < DOT_W and 0 <= iy < DOT_H and not plaque[iy, ix]:
            field[iy, ix] = True
            color[iy, ix] = (232, 242, 255)

    # Pack the 244 x 176 Braille dot plane into 44 x 122 Lab Player cells.
    dots = field.reshape(H, 4, W, 2)
    masks = (dots * BITS[None, :, None, :]).sum(axis=(1, 3))
    sums = (color * field[:, :, None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3))
    counts = np.maximum(1, dots.sum(axis=(1, 3)))[:, :, None]
    rgb = np.clip(np.rint(sums / counts), 0, 255).astype(np.uint8)

    cells = np.zeros((H, W), dtype=[("glyph", "<u2"), ("ink", "u1", 3)])
    cells["glyph"] = np.where(masks > 0, 0x2800 + masks, 32)
    cells["ink"] = np.where(masks[:, :, None] > 0, rgb, BG)

    # Stamp crisp glowing fairy-light baubles onto the canopy frieze and corner bunting.
    for br, bc, bch, brgb in bulb_overlays:
        if 0 <= br < H and 0 <= bc < W:
            cells[br, bc]["glyph"] = ord(bch)
            cells[br, bc]["ink"] = brgb

    # Engraved holiday brass nameplate centered on the lower deck apron.
    label = "HOLIDAY CAROUSEL"
    start_c = (W - len(label)) // 2
    for i, ch in enumerate(label):
        cells[40, start_c + i]["glyph"] = ord(ch)
        cells[40, start_c + i]["ink"] = (255, 224, 128)

    return cells.tobytes()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    raw = image(max(0, min(FRAMES - 1, n)))
    grid = np.frombuffer(raw, dtype=[("glyph", "<u2"), ("ink", "u1", 3)]).reshape(H, W)
    for r in range(H):
        line = "".join(f"\x1b[38;2;{int(rv)};{int(gv)};{int(bv)}m{chr(int(g))}" for g, (rv, gv, bv) in grid[r])
        print(line + "\x1b[0m")
