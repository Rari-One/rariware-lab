"""The Christmas Snowglobe — enchanted Victorian snowglobe rendered in Braille and blocks.

Techniques demonstrated for learners:
- Spherical glass Fresnel rim and curved specular highlight
- Periodic 3D helical snow-vortex advection inside a sphere
- Depth-sorted elliptical miniature railway track (behind/in front of the village)
- Flickering hearth candlelight, curling chimney smoke, and ice-pond light reflections
"""
import math
import sys
import numpy as np

from score import BARS, FPS, FRAMES, melody_pulse

W, H = 122, 44
DOT_W, DOT_H = W * 2, H * 4         # 244 x 176 square-aspect Braille dot plane
CX, CY, R_DOME = 122.0, 77.0, 72.5
BASE_Y = 134.0
BG_HEX = "#0b0912"
BG = np.array([11, 9, 18], dtype=np.uint8)
BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)

YY, XX = np.mgrid[:DOT_H, :DOT_W].astype(np.float64)
DX, DY = XX - CX, YY - CY
DIST = np.hypot(DX, DY)
ANG = np.arctan2(DY, DX)
IN_DOME = (DIST < R_DOME - 1.2) & (YY < BASE_Y + 1.0)

# Fixed seeds make every snowflake, star, and bough deterministic across rebuilds.
RNG = np.random.default_rng(1225)
NOISE = RNG.random((DOT_H, DOT_W))

# 75 twinkling winter stars inside the upper dome.
_st_r = (R_DOME - 5.0) * np.sqrt(RNG.random(75))
_st_a = RNG.uniform(-math.pi + 0.25, -0.25, 75)
STAR_X = CX + _st_r * np.cos(_st_a)
STAR_Y = CY + _st_r * np.sin(_st_a)
STAR_PH = RNG.uniform(0.0, 2.0 * math.pi, 75)

# 340 swirling snowflakes parameterized in cylindrical sphere coordinates for seamless loops.
N_FLAKES = 340
FL_R = RNG.uniform(6.0, R_DOME - 4.5, N_FLAKES)
FL_TH = RNG.uniform(0.0, 2.0 * math.pi, N_FLAKES)
FL_Y0 = RNG.uniform(0.0, 1.0, N_FLAKES)
FL_SPD = RNG.choice([1, 2, 3], size=N_FLAKES, p=[0.45, 0.38, 0.17])
FL_TURNS = RNG.choice([1, 2], size=N_FLAKES, p=[0.65, 0.35])
FL_PH = RNG.uniform(0.0, 2.0 * math.pi, N_FLAKES)

# Festive ornament palette: ruby, warm gold, icy cyan, berry pink, bright emerald.
BULB_COLORS = (
    (252, 72, 78),
    (255, 206, 86),
    (96, 224, 246),
    (246, 114, 194),
    (118, 236, 134),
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


def _disc(field, color, cx, cy, rad, rgb, clip_mask=None):
    m = ((XX - cx) ** 2 + (YY - cy) ** 2) <= (rad * rad)
    if clip_mask is not None:
        m &= clip_mask
    _paint(field, color, m, rgb)


def _segment(field, color, x0, y0, x1, y1, thick, rgb, clip_mask=None):
    vx, vy = x1 - x0, y1 - y0
    l2 = vx * vx + vy * vy
    if l2 < 1e-6:
        return
    t = np.clip(((XX - x0) * vx + (YY - y0) * vy) / l2, 0.0, 1.0)
    m = ((XX - (x0 + t * vx)) ** 2 + (YY - (y0 + t * vy)) ** 2) <= (thick * thick)
    if clip_mask is not None:
        m &= clip_mask
    _paint(field, color, m, rgb)


def _draw_train_segment(field, color, t_loop, front_pass, pulse):
    """Draw the circling Snowglobe Express locomotive and two glowing passenger cars."""
    # Two complete circuits around the village tree every 24-second loop.
    base_ang = 2.0 * math.pi * (2.0 * t_loop) + 0.65
    rx, ry = 52.0, 11.5
    ty_center = 114.0

    # Three linked elements: crimson steam engine + two lit festive coaches along the oval.
    cars = [
        (0.00,  True,  (248, 52, 62)),   # crimson steam engine
        (-0.24, False, (36, 162, 92)),   # emerald holiday coach
        (-0.46, False, (238, 64, 78)),   # ruby holiday coach
    ]

    for offset, is_engine, body_rgb in cars:
        a = base_ang + offset
        sin_a = math.sin(a)
        # Positive sin(a) is the nearer front half of the oval; negative passes behind the tree.
        if (sin_a >= 0.0) != front_pass:
            continue
        tx = CX + rx * math.cos(a)
        ty = ty_center + ry * sin_a
        scale = 0.82 + 0.28 * (0.5 + 0.5 * sin_a)
        half_w = (6.4 if is_engine else 5.4) * scale
        car_h = (5.8 if is_engine else 5.2) * scale

        # Dark outline halo under the train so it pops crisply against the bright snowbank.
        shadow = IN_DOME & (np.abs(XX - tx) <= half_w + 1.4) & (YY >= ty - car_h - 1.2) & (YY <= ty + 2.0)
        _paint(field, color, shadow, (24, 28, 46))

        body = IN_DOME & (np.abs(XX - tx) <= half_w) & (YY >= ty - car_h) & (YY <= ty)
        _paint(field, color, body, body_rgb)
        # Burnished brass roof trim & wheels.
        roof = IN_DOME & (np.abs(XX - tx) <= half_w + 0.8) & (YY >= ty - car_h - 1.3) & (YY < ty - car_h + 0.3)
        _paint(field, color, roof, (252, 212, 112))
        wheels = IN_DOME & (np.abs(YY - (ty + 0.9)) <= 1.3) & (np.abs(np.abs(XX - tx) - half_w * 0.55) <= 1.5)
        _paint(field, color, wheels, (244, 198, 102))

        if is_engine:
            # Brass smokestack & sweeping warm golden headlamp cone ahead of the locomotive.
            dir_x = -1.0 if sin_a >= 0.0 else 1.0
            stack_x = tx + dir_x * half_w * 0.55
            stack = IN_DOME & (np.abs(XX - stack_x) <= 1.5) & (YY >= ty - car_h - 4.2) & (YY <= ty - car_h)
            _paint(field, color, stack, (255, 216, 118))
            # Glowing engineer cab window.
            cab_x = tx - dir_x * half_w * 0.38
            cab = IN_DOME & (np.abs(XX - cab_x) <= 1.8) & (YY >= ty - car_h * 0.78) & (YY <= ty - car_h * 0.30)
            _paint(field, color, cab, (255, 236, 148))
            lamp_x = tx + dir_x * (half_w + 1.0)
            lamp_y = ty - car_h * 0.45
            _disc(field, color, lamp_x, lamp_y, 1.9, (255, 252, 214), IN_DOME)
            # Warm golden headlamp cone illuminating the snowy track ahead.
            if front_pass:
                dx_l = (XX - lamp_x) * dir_x
                dy_l = np.abs(YY - lamp_y)
                cone = IN_DOME & (dx_l > 0.0) & (dx_l < 26.0) & (dy_l < 1.5 + 0.28 * dx_l) & (NOISE < 0.34 * (1.0 - dx_l / 26.0))
                _glow(field, color, cone, (255, 224, 126), 0.85)
            # Curling white steam puffs drifting up from the miniature smokestack.
            for k in range(6):
                age = (t_loop * 14.0 + k / 6.0) % 1.0
                px = stack_x - dir_x * age * 11.0 + math.sin(age * 7.0 + k) * 1.8
                py = ty - car_h - 4.6 - age * 15.0
                pr = 1.2 + age * 2.4
                puff = IN_DOME & (((XX - px) ** 2 + (YY - py) ** 2) <= pr * pr) & (NOISE < (1.0 - age) * 0.72)
                _paint(field, color, puff, (238, 246, 255), alpha=0.82)
        else:
            # Cozy lit golden passenger windows inside each festive coach.
            win = IN_DOME & (YY >= ty - car_h * 0.78) & (YY <= ty - car_h * 0.26) & (
                (np.abs(XX - (tx - half_w * 0.38)) <= 1.5) | (np.abs(XX - (tx + half_w * 0.38)) <= 1.5)
            )
            _paint(field, color, win, (255, 236, 146))


def _draw_candle(field, color, cx, base_y, t, phase_off):
    """Draw a warm mantlepiece taper candle beside the snowglobe with flickering flame halo."""
    wax = (np.abs(XX - cx) <= 3.6) & (YY >= base_y - 26.0) & (YY <= base_y)
    shade = 0.65 + 0.35 * np.clip(1.0 - np.abs(XX - (cx - 1.0)) / 4.2, 0.0, 1.0)
    if np.any(wax):
        field |= wax
        color[wax, 0] = 228.0 * shade[wax]
        color[wax, 1] = 204.0 * shade[wax]
        color[wax, 2] = 172.0 * shade[wax]
    # Brass saucer holder beneath the candle.
    holder = (np.abs(XX - cx) <= 8.5) & (YY >= base_y) & (YY <= base_y + 3.2)
    _paint(field, color, holder, (186, 142, 68))

    # Gently flickering teardrop candle flame and warm radial hearth glow.
    sway = 1.1 * math.sin(t * 5.2 + phase_off) + 0.5 * math.sin(t * 11.7 + phase_off)
    fx = cx + sway * 0.6
    fy = base_y - 31.5
    flick = 0.88 + 0.12 * math.sin(t * 9.4 + phase_off)
    d_fl = np.hypot((XX - fx) * 1.45, YY - fy)
    halo = (d_fl < 26.0) & (~IN_DOME) & (NOISE < 0.085 * flick * (1.0 - d_fl / 26.0))
    _glow(field, color, halo, (255, 168, 72), 0.90)
    outer_fl = np.hypot((XX - fx) * 1.7, (YY - fy) * 0.85) <= 4.3 * flick
    inner_fl = np.hypot((XX - fx) * 1.9, (YY - (fy + 1.0)) * 0.9) <= 2.2 * flick
    _paint(field, color, outer_fl, (255, 164, 58))
    _paint(field, color, inner_fl, (255, 248, 206))


def image(frame):
    """Render one complete 122 x 44 frame as a 5-byte-per-cell Lab Player byte buffer."""
    t = frame / FPS
    t_loop = frame / FRAMES
    cycle = 2.0 * math.pi * t_loop
    pulse = melody_pulse(frame)

    field = np.zeros((DOT_H, DOT_W), dtype=bool)
    color = np.zeros((DOT_H, DOT_W, 3), dtype=np.float64)

    # 1. Warm candlelit mantlepiece outside the snowglobe.
    mantle = (YY >= 166.0) & (YY <= 173.0)
    _paint(field, color, mantle, (54, 30, 22))
    _paint(field, color, (YY >= 165.0) & (YY < 166.5), (104, 62, 40))
    _draw_candle(field, color, 22.0, 164.0, t, 0.0)
    _draw_candle(field, color, 222.0, 164.0, t, 2.3)

    # 2. Twinkling starry winter sky and soft emerald-gold aurora inside the upper glass dome.
    for sx, sy, sph in zip(STAR_X, STAR_Y, STAR_PH):
        ix, iy = int(round(sx)), int(round(sy))
        if 0 <= ix < DOT_W and 0 <= iy < DOT_H and IN_DOME[iy, ix]:
            tw = 0.55 + 0.45 * math.sin(cycle * 3.0 + sph)
            field[iy, ix] = True
            color[iy, ix] = (182 * tw, 206 * tw, 248 * tw)

    # Delicate winter aurora curtain breathing softly behind the Alpine ridge.
    aur_y = 46.0 + 9.0 * np.sin(XX * 0.045 + cycle * 2.0) + 4.0 * np.cos(XX * 0.09 - cycle)
    aur_d = np.abs(YY - aur_y)
    aurora = IN_DOME & (YY < 76.0) & (aur_d < 13.0) & (NOISE < 0.14 * (1.0 - aur_d / 13.0))
    aur_mix = 0.5 + 0.5 * np.sin(XX * 0.06 + cycle)
    if np.any(aurora):
        field |= aurora
        color[aurora, 0] = 68.0 + 132.0 * aur_mix[aurora]
        color[aurora, 1] = 188.0 + 36.0 * aur_mix[aurora]
        color[aurora, 2] = 148.0 - 44.0 * aur_mix[aurora]

    # Radiant eight-pointed golden Christmas Star hovering high inside the dome apex.
    stx, sty = CX, 23.0
    sdx, sdy = np.abs(XX - stx), np.abs(YY - sty)
    d_st = np.hypot(sdx, sdy)
    # Tapered diamond main rays plus crisp diagonal star glints.
    r_main = 8.0 + 3.2 * pulse
    r_diag = 5.2 + 2.0 * pulse
    st_main = IN_DOME & (
        ((sdx < np.maximum(0.6, 1.5 * (1.0 - sdy / r_main))) & (sdy < r_main))
        | ((sdy < np.maximum(0.6, 1.5 * (1.0 - sdx / r_main))) & (sdx < r_main))
    )
    st_diag = IN_DOME & (np.abs(sdx - sdy) < 0.85) & (d_st < r_diag)
    st_halo = IN_DOME & (d_st < 14.0) & (NOISE < 0.12 * (1.0 - d_st / 14.0) * (0.7 + 0.5 * pulse))
    _glow(field, color, st_halo, (255, 210, 108), 0.7)
    _glow(field, color, st_main | st_diag, (255, 228, 142), 0.85 + 0.15 * pulse)
    _disc(field, color, stx, sty, 2.2 + 0.5 * pulse, (255, 252, 224), IN_DOME)

    # 3. Distant snowy mountains and sculpted moonlit foreground snowbanks.
    mtn_y = 84.0 - 14.0 * np.exp(-((XX - 84.0) / 24.0) ** 2) - 16.0 * np.exp(-((XX - 158.0) / 26.0) ** 2)
    mtn = IN_DOME & (YY >= mtn_y) & (YY < 104.0)
    mtn_cap = mtn & (YY <= mtn_y + 4.2)
    _paint(field, color, mtn, (40, 54, 84))
    _paint(field, color, mtn_cap, (176, 198, 232))

    # Sculpted twilight snowbanks with bright moonlight crests and cool blue troughs.
    hill_y = 98.0 - 5.5 * np.cos((XX - CX) / 36.0)
    snow_ground = IN_DOME & (YY >= hill_y)
    crest = np.exp(-((YY - hill_y) / 7.0) ** 2) * 0.55 + 0.45 * np.clip(1.0 - (YY - hill_y) / 40.0, 0.15, 1.0)
    # Soft stippled lower shadow keeps the foreground snow sculptural so the train & gifts pop!
    snow_dots = snow_ground & ((YY < hill_y + 6.5) | (NOISE < 0.58 + 0.25 * crest))
    if np.any(snow_dots):
        field |= snow_dots
        color[snow_dots, 0] = 112.0 + 132.0 * crest[snow_dots]
        color[snow_dots, 1] = 138.0 + 112.0 * crest[snow_dots]
        color[snow_dots, 2] = 178.0 + 76.0 * crest[snow_dots]

    # Curved railway track rails circling the snowbank in warm dark iron & brass sheen.
    tr_d = np.abs(np.hypot((XX - CX) / 52.0, (YY - 114.5) / 11.5) - 1.0)
    track = IN_DOME & (tr_d < 0.055) & (YY >= 106.0)
    _paint(field, color, track, (78, 86, 108))

    # Back pass of the Snowglobe Express (passing behind the village & Christmas tree).
    _draw_train_segment(field, color, t_loop, front_pass=False, pulse=pulse)

    # 4. Cozy Alpine cottage on the left with glowing hearth windows and curling smoke.
    cot_x0, cot_x1, cot_y0, cot_y1 = 74.0, 99.0, 88.0, 104.0
    walls = IN_DOME & (XX >= cot_x0) & (XX <= cot_x1) & (YY >= cot_y0) & (YY <= cot_y1)
    _paint(field, color, walls, (162, 102, 62))
    # Steep gabled roof blanketed in fresh white snow.
    roof_mid = 0.5 * (cot_x0 + cot_x1)
    roof_y = 76.0 + np.abs(XX - roof_mid) * 0.92
    roof = IN_DOME & (XX >= cot_x0 - 3.0) & (XX <= cot_x1 + 3.0) & (YY >= roof_y) & (YY <= cot_y0 + 1.0)
    roof_snow = roof & (YY <= roof_y + 3.4)
    _paint(field, color, roof, (152, 46, 52))
    _paint(field, color, roof_snow, (246, 250, 255))
    # Brick chimney and curling translucent wisps of warm hearth smoke.
    chim = IN_DOME & (XX >= 79.0) & (XX <= 83.5) & (YY >= 73.0) & (YY <= 84.0)
    _paint(field, color, chim, (176, 72, 58))
    for k in range(7):
        age = (t_loop * 3.0 + k / 7.0) % 1.0
        sm_x = 81.2 + 7.5 * math.sin(age * 4.5 + cycle) + 6.0 * age
        sm_y = 72.0 - age * 28.0
        sm_r = 1.4 + age * 2.8
        wisp = IN_DOME & (((XX - sm_x) ** 2 + (YY - sm_y) ** 2) <= sm_r * sm_r) & (NOISE < (1.0 - age) * 0.55)
        _paint(field, color, wisp, (216, 224, 238), alpha=0.65)
    # Warm flickering cottage windows & doorway wreath.
    hearth_fl = 0.90 + 0.10 * math.sin(t * 7.5)
    win_rgb = (255 * hearth_fl, 218 * hearth_fl, 104 * hearth_fl)
    c_wins = IN_DOME & (YY >= 91.5) & (YY <= 98.5) & (
        ((XX >= 77.5) & (XX <= 83.5)) | ((XX >= 89.5) & (XX <= 95.5))
    )
    _paint(field, color, c_wins, win_rgb)
    door = IN_DOME & (XX >= 85.0) & (XX <= 88.5) & (YY >= 96.0) & (YY <= 104.0)
    _paint(field, color, door, (132, 44, 42))
    _disc(field, color, 86.7, 99.0, 1.6, (78, 206, 102), IN_DOME)

    # 5. Village chapel & clocktower on the right with stained-glass rose window.
    ch_x0, ch_x1, ch_y0, ch_y1 = 148.0, 169.0, 84.0, 104.0
    ch_body = IN_DOME & (XX >= ch_x0) & (XX <= ch_x1) & (YY >= ch_y0) & (YY <= ch_y1)
    _paint(field, color, ch_body, (194, 182, 160))
    # Tall snow-trimmed spire reaching into the winter stars.
    ch_mid = 0.5 * (ch_x0 + ch_x1)
    spire_y = 58.0 + np.abs(XX - ch_mid) * 2.25
    spire = IN_DOME & (XX >= ch_x0 - 2.0) & (XX <= ch_x1 + 2.0) & (YY >= spire_y) & (YY <= ch_y0 + 1.0)
    spire_snow = spire & (YY <= spire_y + 3.2)
    _paint(field, color, spire, (88, 98, 126))
    _paint(field, color, spire_snow, (242, 248, 255))
    # Glowing stained-glass rose window pulsing warmly with the melody.
    _disc(field, color, ch_mid, 90.0, 4.0, (255, 114 + 78 * pulse, 142), IN_DOME)
    _disc(field, color, ch_mid, 90.0, 2.0, (255, 236, 134), IN_DOME)
    ch_door = IN_DOME & (np.abs(XX - ch_mid) <= 2.6) & (YY >= 97.0) & (YY <= 104.0)
    _paint(field, color, ch_door, (252, 204, 104))

    # 6. Grand village Christmas tree in center square with garlands, twinkling bulbs, and gifts.
    # Five overlapping evergreen bough tiers with subtle frost highlights on the outer tips.
    tree_tiers = ((48.0, 62.0, 1.05), (56.0, 74.0, 1.25), (65.0, 85.0, 1.38), (75.0, 95.0, 1.48), (84.0, 105.0, 1.62))
    tree_mask = np.zeros((DOT_H, DOT_W), dtype=bool)
    tree_edge = np.zeros((DOT_H, DOT_W), dtype=bool)
    for y0, y1, slope in tree_tiers:
        span = np.maximum(0.0, 2.0 + (YY - y0) * slope)
        tier = IN_DOME & (YY >= y0) & (YY <= y1) & (np.abs(XX - CX) <= span)
        tree_mask |= tier
        tree_edge |= tier & (np.abs(XX - CX) >= span - 2.0)
    trunk = IN_DOME & (np.abs(XX - CX) <= 3.5) & (YY >= 103.0) & (YY <= 109.0)
    _paint(field, color, trunk, (118, 68, 38))
    needle = 0.5 + 0.5 * np.sin(YY * 0.75 + np.abs(XX - CX) * 0.45)
    if np.any(tree_mask):
        field |= tree_mask
        color[tree_mask, 0] = 18.0 + 24.0 * needle[tree_mask]
        color[tree_mask, 1] = 88.0 + 76.0 * needle[tree_mask]
        color[tree_mask, 2] = 52.0 + 34.0 * needle[tree_mask]
    _paint(field, color, tree_edge & (NOISE > 0.45), (196, 228, 238), alpha=0.68)

    # Sweeping golden tinsel garlands and 28 vivid multicolored fairy lights.
    garlands = ((59.0, 10.0), (70.0, 16.0), (81.0, 21.0), (92.0, 27.0), (101.0, 32.0))
    bulb_overlays = []
    for g_idx, (gy, gspan) in enumerate(garlands):
        gx_pts = np.linspace(-gspan, gspan, int(gspan * 2.4))
        gy_pts = gy + 3.2 * np.cos((gx_pts / gspan) * math.pi * 0.5)
        for p_i, (ox, py) in enumerate(zip(gx_pts, gy_pts)):
            ix, iy = int(round(CX + ox)), int(round(py))
            if 0 <= ix < DOT_W and 0 <= iy < DOT_H and IN_DOME[iy, ix]:
                field[iy, ix] = True
                color[iy, ix] = (242, 198, 92)
            if p_i % 9 == 4:
                bcol = BULB_COLORS[(p_i // 9 + g_idx) % len(BULB_COLORS)]
                tw = 0.72 + 0.22 * math.sin(cycle * 6.0 + g_idx * 1.4 + p_i * 0.8) + 0.20 * pulse
                rgb_b = tuple(int(min(255.0, c * tw)) for c in bcol)
                _disc(field, color, CX + ox, py, 2.0, rgb_b, IN_DOME)
                # Place a crisp glowing bauble glyph on its cell so the color shines unblended.
                bulb_overlays.append((int(round(py)) // 4, int(round(CX + ox)) // 2, "●", rgb_b))

    # Glowing golden star topper crowning the village tree.
    _disc(field, color, CX, 45.5, 3.2 + 0.8 * pulse, (255, 228 + 24 * pulse, 118), IN_DOME)
    _segment(field, color, CX - 6.0, 45.5, CX + 6.0, 45.5, 0.8, (255, 242, 176), IN_DOME)
    _segment(field, color, CX, 40.5, CX, 50.5, 0.8, (255, 242, 176), IN_DOME)

    # Brightly wrapped Christmas gift boxes clustered beneath the tree.
    gifts = ((103, 104, 7, 6, (246, 56, 64), (255, 220, 104)),
             (112, 105, 7, 5, (64, 206, 232), (255, 244, 184)),
             (125, 105, 7, 5, (252, 184, 58), (236, 52, 62)),
             (134, 104, 7, 6, (196, 84, 228), (255, 228, 128)))
    for gx, gy, gw, gh, gcol, rib in gifts:
        box = IN_DOME & (XX >= gx) & (XX <= gx + gw) & (YY >= gy) & (YY <= gy + gh)
        _paint(field, color, box, gcol)
        ribbon = box & ((np.abs(XX - (gx + gw * 0.5)) < 1.0) | (np.abs(YY - (gy + gh * 0.45)) < 1.0))
        _paint(field, color, ribbon, rib)

    # 7. Frozen skating pond in front of the tree reflecting dancing fairy-light glints.
    pond = IN_DOME & (((XX - CX) / 29.0) ** 2 + ((YY - 119.0) / 6.5) ** 2 <= 1.0)
    _paint(field, color, pond, (78, 126, 182))
    pond_hi = pond & (np.sin(XX * 0.28 + YY * 0.5 + cycle * 2.0) > 0.62)
    _paint(field, color, pond_hi, (164, 208, 244))
    for k in range(5):
        rx_g = CX - 18.0 + k * 9.0 + 2.0 * math.sin(cycle * 4.0 + k)
        glint = pond & (np.abs(XX - rx_g) < 1.8) & (NOISE < 0.55 + 0.35 * pulse)
        _paint(field, color, glint, BULB_COLORS[k], alpha=0.80)

    # Front pass of the Snowglobe Express (sweeping in front of the frozen pond!).
    _draw_train_segment(field, color, t_loop, front_pass=True, pulse=pulse)

    # 8. Swirling 3D snowglobe vortex: two gentle lifts per 24s loop, seamlessly periodic.
    # Upward vortex burst lifts snowflakes around bars 0 and 6 before they drift lazily down.
    swirl = 0.5 + 0.5 * math.cos(cycle * 2.0 - 0.5)
    for i in range(N_FLAKES):
        # Periodic vertical drift plus gentle vortex lift inside the glass sphere.
        y_frac = (FL_Y0[i] + FL_SPD[i] * t_loop - 0.14 * swirl * math.sin(cycle * 2.0 + FL_PH[i])) % 1.0
        sy = 12.0 + y_frac * (BASE_Y - 16.0)
        # Keep every snowflake inside the true circular cross-section at height sy.
        dy_s = sy - CY
        max_r = math.sqrt(max(4.0, (R_DOME - 3.5) ** 2 - dy_s * dy_s))
        rad = min(FL_R[i], max_r * 0.96)
        ang_s = FL_TH[i] + FL_TURNS[i] * cycle + 0.45 * swirl * math.sin(cycle * 2.0 + FL_PH[i])
        sx = CX + rad * math.cos(ang_s)
        depth = 0.5 + 0.5 * math.sin(ang_s)  # 1.0 in front of glass, 0.0 toward the back
        ix, iy = int(round(sx)), int(round(sy))
        if 0 <= ix < DOT_W and 0 <= iy < DOT_H and IN_DOME[iy, ix]:
            # Flakes near the tree catch a warm golden glow; distant flakes read cool ice-blue.
            near_tree = math.hypot(sx - CX, sy - 80.0) < 28.0
            if near_tree:
                col = (232 + 23 * depth, 224 + 28 * depth, 204 + 42 * depth)
            else:
                col = (168 + 87 * depth, 198 + 57 * depth, 228 + 27 * depth)
            field[iy, ix] = True
            color[iy, ix] = col
            if depth > 0.78 and ix + 1 < DOT_W and IN_DOME[iy, ix + 1]:
                field[iy, ix + 1] = True
                color[iy, ix + 1] = col

    # 9. Blown-glass dome rim with Fresnel edge glow and upper-left curved specular highlight.
    glass_rim = (DIST >= R_DOME - 1.4) & (DIST <= R_DOME + 1.0) & (YY <= BASE_Y + 2.0)
    # Left & right edges catch warm amber firelight from the mantle candles.
    warm_side = np.clip((YY - 75.0) / 60.0, 0.0, 1.0) * (np.abs(DX) / R_DOME)
    if np.any(glass_rim):
        field |= glass_rim
        color[glass_rim, 0] = 148.0 + 96.0 * warm_side[glass_rim]
        color[glass_rim, 1] = 186.0 + 18.0 * warm_side[glass_rim]
        color[glass_rim, 2] = 228.0 - 94.0 * warm_side[glass_rim]

    # Curved white-cyan glass reflection arc gleaming on the upper-left dome surface.
    spec_arc = (DIST >= R_DOME - 7.5) & (DIST <= R_DOME - 4.2) & (ANG >= -2.62) & (ANG <= -1.96)
    _paint(field, color, spec_arc, (226, 244, 255), alpha=0.88)
    spec_dot = ((XX - (CX - 55.0)) ** 2 + (YY - (CY - 31.0)) ** 2) <= 3.2
    _paint(field, color, spec_dot, (248, 252, 255))

    # 10. Turned mahogany wooden pedestal, burnished brass collar, and corner holly sprigs.
    collar = (YY >= BASE_Y - 1.0) & (YY <= BASE_Y + 3.5) & (np.abs(DX) <= 49.0)
    collar_lit = 0.55 + 0.45 * np.clip(1.0 - np.abs(DX + 14.0) / 52.0, 0.0, 1.0)
    if np.any(collar):
        field |= collar
        color[collar, 0] = 142.0 + 108.0 * collar_lit[collar]
        color[collar, 1] = 104.0 + 94.0 * collar_lit[collar]
        color[collar, 2] = 44.0 + 58.0 * collar_lit[collar]

    # Stepped wooden plinth flaring gracefully down to the mantlepiece.
    plinth_half = 48.0 + 12.0 * np.clip((YY - (BASE_Y + 3.5)) / 30.0, 0.0, 1.0) ** 0.75
    plinth = (YY > BASE_Y + 3.5) & (YY <= 167.0) & (np.abs(DX) <= plinth_half)
    wood_lit = 0.45 + 0.55 * np.clip(1.0 - np.abs(DX + 18.0) / 68.0, 0.0, 1.0)
    if np.any(plinth):
        field |= plinth
        color[plinth, 0] = 62.0 + 104.0 * wood_lit[plinth]
        color[plinth, 1] = 28.0 + 48.0 * wood_lit[plinth]
        color[plinth, 2] = 18.0 + 26.0 * wood_lit[plinth]
    # Dark recessed brass plaque panel centered on the wooden base.
    plaque = (YY >= 146.0) & (YY <= 161.0) & (np.abs(DX) <= 35.0)
    plaque_border = (YY >= 145.0) & (YY <= 162.0) & (np.abs(DX) <= 36.5) & (~plaque)
    field &= ~plaque
    _paint(field, color, plaque_border, (224, 182, 96))

    # Festive holly leaves and clusters of three ruby berries flanking the brass plaque.
    for side in (-1.0, 1.0):
        hx, hy = CX + side * 44.0, 153.5
        _segment(field, color, hx - side * 5.0, hy - 3.5, hx + side * 5.0, hy + 2.5, 2.0, (44, 166, 78))
        _segment(field, color, hx - side * 4.5, hy + 3.5, hx + side * 5.5, hy - 2.5, 2.0, (56, 188, 92))
        for bx, by in ((hx, hy - 1.5), (hx - 2.0, hy + 1.5), (hx + 2.0, hy + 1.5)):
            _disc(field, color, bx, by, 1.6, (246, 54, 62))

    # Pack the 244 x 176 Braille dot plane into 44 x 122 Lab Player cells.
    dots = field.reshape(H, 4, W, 2)
    masks = (dots * BITS[None, :, None, :]).sum(axis=(1, 3))
    sums = (color * field[:, :, None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3))
    counts = np.maximum(1, dots.sum(axis=(1, 3)))[:, :, None]
    rgb = np.clip(np.rint(sums / counts), 0, 255).astype(np.uint8)

    cells = np.zeros((H, W), dtype=[("glyph", "<u2"), ("ink", "u1", 3)])
    cells["glyph"] = np.where(masks > 0, 0x2800 + masks, 32)
    cells["ink"] = np.where(masks[:, :, None] > 0, rgb, BG)

    # Stamp crisp glowing baubles onto the tree cells so every ornament color shines brightly.
    for br, bc, bch, brgb in bulb_overlays:
        if 0 <= br < H and 0 <= bc < W:
            cells[br, bc]["glyph"] = ord(bch)
            cells[br, bc]["ink"] = brgb

    # Engraved brass nameplate text centered inside the wooden pedestal plaque.
    label = "MERRY CHRISTMAS"
    start_c = (W - len(label)) // 2
    for i, ch in enumerate(label):
        cells[38, start_c + i]["glyph"] = ord(ch)
        cells[38, start_c + i]["ink"] = (248, 214, 128)

    return cells.tobytes()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    raw = image(max(0, min(FRAMES - 1, n)))
    grid = np.frombuffer(raw, dtype=[("glyph", "<u2"), ("ink", "u1", 3)]).reshape(H, W)
    for r in range(H):
        line = "".join(f"\x1b[38;2;{int(rv)};{int(gv)};{int(bv)}m{chr(int(g))}" for g, (rv, gv, bv) in grid[r])
        print(line + "\x1b[0m")
