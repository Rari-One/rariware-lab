"""HD vertical renderer for Worldseed (90 x 80 cells, 30 fps, 60 s, Lab Player v0.4).

    python worldseed.py 420          # preview Act II mythic world-tree in a terminal
    python worldseed.py 1080         # preview Act IV Cosmic Bloom crown star-blossoms
    python worldseed.py 1410         # preview Act V Golden Withering
    python worldseed.py 1545         # preview Act VI Final Rebirth Pulse

Requires NumPy (tested with numpy==2.5.5) and Pillow (tested with pillow==13.0.0).
Renders every frame onto a 2x supersampled 360 x 640 RGBA canvas with Pillow
antialiased Bezier geometry and two-scale Gaussian optical bloom, composited
over a vectorized NumPy volumetric sky, cloud sea, aurora curtains and 3D spiral
galaxy, then quantized into Lab Player v0.4's exact 9:16 HD 90 x 80 cell grid
(810 x 1440 px native -> zero-letterbox 1080 x 1920 export) using Braille dots,
fractional blocks, and v0.4 procedural celestial glyphs (✦ ✧ ✴ ❖ ★ ☆).
"""
import argparse
import math
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import score

# Exact 9:16 HD vertical resolution in Lab Player v0.4: 90 x 80 = 810 x 1440 px.
W, H = 90, 80
PW, PH = W * 2, H * 4         # 180 x 320 exact 1:1 square Braille sub-pixels
SW, SH = PW * 2, PH * 2       # 360 x 640 2x supersampled Pillow vector canvas
SCALE = SW / 272.0            # stroke/radius scale relative to 272-wide geometry
BACKGROUND = (6, 8, 18)       # #060812 deep cosmic obsidian
CX_NORM = 0.46                # focal center inside the 9:16 Shorts safe zone

_GX = np.linspace(0.0, 1.0, PW, dtype=np.float32)[None, :]
_GY = np.linspace(0.0, 1.0, PH, dtype=np.float32)[:, None]

_BAYER4 = np.array([
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5],
], dtype=np.float32) / 16.0
_BAYER_TILE = np.tile(_BAYER4, (PH // 4, PW // 4))

_BRAILLE_WEIGHTS = np.array([
    [0x01, 0x08],
    [0x02, 0x10],
    [0x04, 0x20],
    [0x40, 0x80],
], dtype=np.uint16)

HEARTBEATS = score.heartbeats()


def _lerp_rgb(c0, c1, u):
    u = max(0.0, min(1.0, u))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * u)),
        int(round(c0[1] + (c1[1] - c0[1]) * u)),
        int(round(c0[2] + (c1[2] - c0[2]) * u)),
    )


def wither_tint(rgb, w):
    """Shift living emerald/gold tones through autumn amber -> rose-ember -> silver-ash."""
    if w <= 0.001:
        return rgb
    amber = (242, 168, 72)
    rose = (206, 108, 96)
    ash = (164, 174, 198)
    if w < 0.45:
        return _lerp_rgb(rgb, amber, w / 0.45 * 0.78)
    if w < 0.78:
        t0 = _lerp_rgb(rgb, amber, 0.78)
        return _lerp_rgb(t0, rose, (w - 0.45) / 0.33 * 0.75)
    t1 = _lerp_rgb(_lerp_rgb(rgb, amber, 0.78), rose, 0.75)
    return _lerp_rgb(t1, ash, (w - 0.78) / 0.22 * 0.86)


def _build_starfield(seed=101, count=260):
    """Precompute parallax starfield: (x, y_world, depth, bright, freq, phase, rgb, glyph)."""
    rng = random.Random(seed)
    palette = [
        (238, 246, 255),
        (255, 238, 192),
        (158, 224, 255),
        (255, 198, 172),
        (220, 194, 255),
    ]
    hero_glyphs = (0x2726, 0x2727, 0x2605, 0x2606)  # ✦ ✧ ★ ☆
    stars = []
    for i in range(count):
        stars.append((
            rng.uniform(0.02, 0.98),
            rng.uniform(0.18, 4.65),
            rng.choice([0.35, 0.65, 1.0]),
            rng.uniform(0.48, 1.0),
            rng.choice([1, 2, 3]),
            rng.uniform(0.0, math.tau),
            palette[i % len(palette)],
            hero_glyphs[i % len(hero_glyphs)],
        ))
    return stars


def _build_spirit_moths(seed=419, count=18):
    """Precompute luminous spirit-moths spiraling upward around the world-tree trunk."""
    rng = random.Random(seed)
    moths = []
    for i in range(count):
        moths.append((
            rng.uniform(0.15, 2.65),
            rng.uniform(0.09, 0.25),
            rng.uniform(0.0, math.tau),
            rng.choice([-2, -1, 1, 2]),
            (255, 234, 146) if (i % 2 == 0) else (132, 252, 226),
        ))
    return moths


def _sample_cubic_bezier(p0, p1, p2, p3, steps=8):
    """Sample a cubic Bezier S-curve into a polyline for organic boughs."""
    pts = []
    for i in range(steps + 1):
        u = i / steps
        inv = 1.0 - u
        x = (inv ** 3) * p0[0] + 3 * (inv ** 2) * u * p1[0] + 3 * inv * (u ** 2) * p2[0] + (u ** 3) * p3[0]
        y = (inv ** 3) * p0[1] + 3 * (inv ** 2) * u * p1[1] + 3 * inv * (u ** 2) * p2[1] + (u ** 3) * p3[1]
        pts.append((x, y))
    return pts


def trunk_spine(u):
    """Center x and world y along the organic swaying world-tree spine for u in [0, 1]."""
    wy = u * 3.12
    x = CX_NORM + 0.044 * math.sin(u * math.tau * 1.15 - 0.3) * (1.0 - 0.35 * u) \
                + 0.014 * math.cos(u * math.tau * 2.4)
    return x, wy


def _build_worldtree(seed=73):
    """Build braided trunk, buttress roots, asymmetric cathedral boughs, hanging vines,
    scalloped foliage clouds, perched lantern shrines, galaxy-cradling chalice arches,
    blooming cosmic crown tips, and detaching autumn stardust embers.
    """
    rng = random.Random(seed)
    curves = []        # (pts, width, g0, g1, kind)
    canopies = []      # (lobes_list, g_appear, tone)
    vines = []         # (anchor_x, anchor_wy, length, g_appear, phase, color_idx)
    shrines = []       # (x, wy, g_appear)
    crown_tips = []    # (tip_x, tip_wy, dir_x, dir_y, glyph_code, tone_idx)
    wither_embers = [] # (x0, wy0, detach_w, vx, vy, phase, glyph_code, rgb)

    # 1. Powerful flared buttress roots curling into the mossy sanctuary floor.
    root_specs = [
        (-0.25, -0.15, 7.6, 0.004),
        (-0.15, -0.13, 6.2, 0.010),
        (-0.04, -0.11, 5.2, 0.014),
        (0.08,  -0.12, 5.6, 0.012),
        (0.18,  -0.14, 6.6, 0.008),
        (0.27,  -0.16, 7.4, 0.005),
    ]
    for dx, dy, w, g0 in root_specs:
        p0 = (CX_NORM + dx * 0.14, 0.03)
        p1 = (CX_NORM + dx * 0.40, -0.02)
        p2 = (CX_NORM + dx * 0.78, dy * 0.65)
        p3 = (CX_NORM + dx, dy)
        curves.append((_sample_cubic_bezier(p0, p1, p2, p3, 6), w, g0, g0 + 0.06, "root"))

    # 2. Braided double-helix trunk: 38 spine samples from wy = 0.0 to 3.12.
    n_trunk = 38
    trunk_samples = []
    for i in range(n_trunk + 1):
        u = i / n_trunk
        sx, wy = trunk_spine(u)
        base_flare = 1.0 + 0.86 * math.exp(-u * 14.0)
        width = 11.6 * base_flare * ((1.0 - u * 0.78) ** 1.05)
        g = 0.025 + u * 0.86
        trunk_samples.append((sx, wy, width, g, u))

    # 3. Fourteen asymmetric staggered cathedral boughs.
    bough_specs = [
        (0.12, -1, 0.30, 0.13, False),
        (0.17,  1, 0.33, 0.14, True),   # Lower-right giant bough holds lantern shrine #1
        (0.24, -1, 0.35, 0.16, False),
        (0.30,  1, 0.29, 0.15, False),
        (0.37, -1, 0.34, 0.18, True),   # Mid-left bough holds lantern shrine #2
        (0.43,  1, 0.36, 0.17, False),
        (0.50, -1, 0.32, 0.17, False),
        (0.56,  1, 0.32, 0.19, False),
        (0.63, -1, 0.29, 0.18, False),
        (0.69,  1, 0.30, 0.19, False),
        (0.75, -1, 0.27, 0.18, False),
        (0.81,  1, 0.26, 0.19, False),
        (0.86, -1, 0.23, 0.18, False),
        (0.90,  1, 0.22, 0.18, False),
    ]
    for b_idx, (u, side, span, rise, has_shrine) in enumerate(bough_specs):
        bx, by = trunk_spine(u)
        bg = 0.025 + u * 0.86
        g1 = min(0.95, bg + 0.070)
        p0 = (bx, by)
        p1 = (bx + side * span * 0.38, by + rise * 0.05)
        p2 = (bx + side * span * 0.72, by + rise * 0.42)
        p3 = (bx + side * span,        by + rise)
        pts = _sample_cubic_bezier(p0, p1, p2, p3, 8)
        bw = max(2.5, 8.2 * (1.0 - 0.65 * u))
        curves.append((pts, bw, bg, g1, "bough"))

        if has_shrine:
            sx_s, sy_s = pts[3]
            shrines.append((sx_s, sy_s + 0.015, g1 - 0.01))

        for v_k, frac in enumerate((0.36, 0.62, 0.86)):
            vx, vy = pts[int(frac * (len(pts) - 1))]
            vlen = rng.uniform(0.08, 0.15) * (1.0 - 0.25 * u)
            vines.append((vx, vy - 0.005, vlen, g1 - 0.01, rng.uniform(0.0, math.tau), (b_idx + v_k) % 2))

        for t_idx, frac in enumerate((0.56, 0.96)):
            tx0, ty0 = pts[int(frac * (len(pts) - 1))]
            tdx = side * span * (0.22 if t_idx == 1 else -0.10)
            tdy = rise * rng.uniform(0.45, 0.72)
            tpts = _sample_cubic_bezier(
                (tx0, ty0),
                (tx0 + tdx * 0.4, ty0 + tdy * 0.35),
                (tx0 + tdx * 0.8, ty0 + tdy * 0.75),
                (tx0 + tdx, ty0 + tdy),
                5,
            )
            g2 = min(0.97, g1 + 0.045)
            curves.append((tpts, max(1.6, bw * 0.48), g1 - 0.015, g2, "twig"))

            cx_c, cy_c = tpts[-1]
            scale_c = 1.0 - 0.28 * u
            lobes = []
            for lx_off, ly_off, lrx, lry in (
                (0.000,  0.004, 0.056, 0.025),
                (-0.044, -0.006, 0.044, 0.020),
                (0.046,  -0.004, 0.044, 0.020),
                (-0.022,  0.018, 0.042, 0.019),
                (0.024,   0.016, 0.040, 0.018),
            ):
                lobes.append((
                    cx_c + lx_off * scale_c,
                    cy_c + ly_off * scale_c,
                    lrx * scale_c,
                    lry * scale_c,
                ))
            canopies.append((lobes, g2 - 0.02, (b_idx + t_idx) % 3))

            # Upper boughs (wy > 2.4) shed drifting golden embers during Act V's Withering!
            if cy_c > 2.35:
                for _ in range(2):
                    wither_embers.append((
                        cx_c + rng.uniform(-0.04, 0.04),
                        cy_c + rng.uniform(-0.02, 0.03),
                        rng.uniform(0.05, 0.62),
                        rng.uniform(-0.05, 0.05) + side * 0.025,
                        rng.uniform(0.14, 0.30),
                        rng.uniform(0.0, math.tau),
                        rng.choice([0x2726, 0x2727, 0xB7]),
                        rng.choice([(255, 206, 108), (242, 146, 118), (186, 232, 255)]),
                    ))

    # 4. Six galaxy-cradling cosmic chalice crown arches whose tips burst into
    # star-blossoms at the Act IV Cosmic Bloom (34.50 s) reaching into the spiral arms!
    top_x, top_y = trunk_spine(0.95)
    crown_specs = [
        ((-0.26, 0.13), (-0.37, 0.28), (-0.30, 0.45), (-0.07, 0.09), 0x2756, 0),  # outer left chalice
        ((0.26,  0.13), (0.37,  0.28), (0.30,  0.45), (0.07,  0.09), 0x2756, 1),  # outer right chalice
        ((-0.16, 0.17), (-0.25, 0.34), (-0.17, 0.49), (-0.05, 0.10), 0x2726, 2),  # mid left arch
        ((0.16,  0.17), (0.25,  0.34), (0.17,  0.49), (0.05,  0.10), 0x2726, 0),  # mid right arch
        ((-0.09, 0.19), (-0.13, 0.35), (-0.06, 0.47), (-0.03, 0.08), 0x2734, 1),  # inner left finger
        ((0.09,  0.19), (0.13,  0.35), (0.06,  0.47), (0.03,  0.08), 0x2734, 2),  # inner right finger
    ]
    for c_i, ((c1x, c1y), (c2x, c2y), (ex, ey), (dx, dy), glyph, tone) in enumerate(crown_specs):
        cpts = _sample_cubic_bezier(
            (top_x, top_y),
            (top_x + c1x, top_y + c1y),
            (top_x + c2x, top_y + c2y),
            (top_x + ex,  top_y + ey),
            10,
        )
        curves.append((cpts, 3.0 if c_i < 4 else 2.2, 0.82, 0.96, "crown"))
        tip_x, tip_y = cpts[-1]
        crown_tips.append((tip_x, tip_y, dx, dy, glyph, tone))

        # Secondary blossom buds along the upper arch reaching toward the spiral galaxy.
        mx, my = cpts[7]
        crown_tips.append((mx, my, dx * 0.75, dy * 0.65, 0x2727 if c_i % 2 == 0 else 0x2726, (tone + 1) % 3))

        # Each crown tip releases a delicate cluster of glowing stardust embers in Act V!
        for k in range(7):
            wither_embers.append((
                tip_x + rng.uniform(-0.045, 0.045),
                tip_y + rng.uniform(-0.035, 0.045),
                0.04 + 0.10 * (k % 6) + (0.0 if c_i < 2 else 0.14),
                dx * rng.uniform(0.4, 1.5) + rng.uniform(-0.06, 0.06),
                rng.uniform(0.16, 0.36),
                rng.uniform(0.0, math.tau),
                (0x2756, 0x2726, 0x2727, 0xB7)[k % 4],
                ((255, 226, 134), (255, 168, 128), (156, 240, 255), (236, 178, 255))[k % 4],
            ))

    return trunk_samples, curves, canopies, vines, shrines, crown_tips, wither_embers


def _build_spiral_galaxy(seed=2026, count=640):
    """Precompute 3D logarithmic 3-arm spiral galaxy star particles."""
    rng = random.Random(seed)
    r_arr = np.empty(count, dtype=np.float32)
    theta0 = np.empty(count, dtype=np.float32)
    z_arr = np.empty(count, dtype=np.float32)
    colors = np.empty((count, 3), dtype=np.float32)

    for i in range(count):
        arm = i % 3
        u = rng.random() ** 0.78
        r = 0.055 + 0.37 * u
        twist = arm * (math.tau / 3.0) + u * 4.9 + rng.gauss(0.0, 0.14 + 0.14 * u)
        z = rng.gauss(0.0, 0.018 * (1.0 - 0.5 * u))
        r_arr[i] = r
        theta0[i] = twist
        z_arr[i] = z
        if u < 0.18:
            colors[i] = (255.0, 226.0, 148.0)
        elif arm == 0:
            colors[i] = (92.0, 234.0, 255.0)
        elif arm == 1:
            colors[i] = (234.0, 134.0, 255.0)
        else:
            colors[i] = (255.0, 194.0, 106.0)
    return r_arr, theta0, z_arr, colors


STARS = _build_starfield()
MOTHS = _build_spirit_moths()
TRUNK_SAMPLES, TREE_CURVES, CANOPIES, VINES, SHRINES, CROWN_TIPS, WITHER_EMBERS = _build_worldtree()
GALAXY = _build_spiral_galaxy()


def world_to_y(wy, cam_y):
    """Convert vertical world altitude wy into normalized screen y in [0, 1]."""
    return 0.72 - (wy - cam_y)


def breath_contraction(t):
    """Anticipation contraction in [0, 1] during the 34.05..34.50 s musical breath."""
    if score.BREATH_START <= t < score.BLOOM_TIME:
        u = (t - score.BREATH_START) / (score.BLOOM_TIME - score.BREATH_START)
        return math.sin(math.pi * u)
    return 0.0


def rebirth_inhale(t):
    """Quiet inward draw in [0, 1] during the 50.65..51.00 s hush on the final ember."""
    if score.REBIRTH_HUSH_START <= t < score.REBIRTH_PULSE_TIME:
        u = (t - score.REBIRTH_HUSH_START) / (score.REBIRTH_PULSE_TIME - score.REBIRTH_HUSH_START)
        return math.sin(math.pi * u)
    return 0.0


def render_sky_and_atmosphere(t, alt, cam_y):
    """Vectorized NumPy sky gradient, cloud sea, gossamer aurora, and spiral nebula."""
    phase = math.tau * (t / score.LOOP)
    wither = score.wither_progress(t)
    buf = np.zeros((PH, PW, 3), dtype=np.float32)

    low_top = np.array([12.0, 22.0, 52.0], dtype=np.float32)
    low_bot = np.array([28.0, 54.0, 74.0], dtype=np.float32)
    hi_top = np.array([6.0, 8.0, 18.0], dtype=np.float32)
    hi_bot = np.array([14.0, 12.0, 34.0], dtype=np.float32)
    c_top = low_top * (1.0 - alt) + hi_top * alt
    c_bot = low_bot * (1.0 - alt) + hi_bot * alt
    buf += c_top[None, None, :] * (1.0 - _GY[:, :, None]) + c_bot[None, None, :] * _GY[:, :, None]

    # Volumetric silver-violet cloud sea pierced by warm golden light at wy = 1.90.
    cloud_y = world_to_y(1.90, cam_y)
    if -0.35 < cloud_y < 1.35:
        dy = (_GY - cloud_y) / 0.13
        band = np.exp(-dy * dy * 1.55)
        w1 = np.sin(_GX * math.tau * 2.0 + phase * 2.0)
        w2 = np.cos(_GX * math.tau * 3.0 - phase * 3.0 + _GY * 10.0)
        w3 = np.sin(_GX * math.tau * 5.0 + phase * 1.0 - _GY * 6.0)
        cloud = band * np.clip(0.48 + 0.28 * w1 + 0.16 * w2 + 0.10 * w3, 0.0, 1.0)
        pierce = np.exp(-(((_GX - CX_NORM) / 0.18) ** 2 + ((_GY - cloud_y) / 0.12) ** 2))
        growth = score.growth_progress(t) * (1.0 - 0.55 * wither)
        base_cloud = np.array([86.0, 98.0, 146.0], dtype=np.float32)
        lit_cloud = np.array([252.0, 192.0, 108.0], dtype=np.float32)
        c_rgb = base_cloud[None, None, :] * (1.0 - pierce[:, :, None] * 0.86 * growth) \
              + lit_cloud[None, None, :] * (pierce[:, :, None] * 0.86 * growth)
        buf += cloud[:, :, None] * c_rgb * 0.72

    # Gossamer emerald-cyan-magenta aurora curtains (cooling softly during Act V-VI).
    aurora_vis = score.smoothstep((alt - 0.42) / 0.24) * (1.0 - 0.35 * score.smoothstep((alt - 0.88) / 0.12))
    aurora_vis *= (1.0 - 0.40 * wither)
    if aurora_vis > 0.01:
        au_y = world_to_y(2.75, cam_y)
        curtain_x = _GX * math.tau * 1.8 + 0.75 * np.sin(_GY * 5.5 + phase * 2.0)
        fold = np.sin(curtain_x + phase * 3.0) * 0.5 + 0.5
        fold2 = np.sin(curtain_x * 1.7 - phase * 2.0 + 1.2) * 0.5 + 0.5
        v_env = np.exp(-((_GY - np.clip(au_y, 0.18, 0.74)) / 0.26) ** 2)
        ribbon = (fold ** 2.4) * v_env * aurora_vis
        ribbon2 = (fold2 ** 2.6) * v_env * aurora_vis
        buf[:, :, 0] += ribbon * 34.0 + ribbon2 * 136.0
        buf[:, :, 1] += ribbon * 148.0 + ribbon2 * 56.0
        buf[:, :, 2] += ribbon * 126.0 + ribbon2 * 168.0

    # Sculpted volumetric spiral nebula & golden core (wy = 3.50).
    neb_vis = score.smoothstep((alt - 0.58) / 0.26)
    if neb_vis > 0.01:
        ny0 = world_to_y(3.50, cam_y)
        pull = 1.0 + 0.24 * breath_contraction(t)
        dx = (_GX - CX_NORM) * pull
        dy = (_GY - ny0) * (PH / PW) / 0.58 * pull
        r = np.sqrt(dx * dx + dy * dy + 1e-4)
        ang = np.arctan2(dy, dx)
        swirl = np.clip(0.5 + 0.5 * np.sin(ang * 3.0 - r * 14.5 - phase * 3.0), 0.0, 1.0) ** 1.6
        arm_band = np.exp(-((r - 0.16) / 0.17) ** 2) * swirl * neb_vis
        core = np.exp(-(r * r) * 145.0) * neb_vis

        bloom_dt = t - score.BLOOM_TIME
        flare = math.exp(-max(0.0, bloom_dt) * 0.65) if bloom_dt >= 0.0 else (0.35 * breath_contraction(t))
        # During Act V withering, the galactic nebula mellows into deep indigo-gold twilight.
        calm = 1.0 - 0.35 * wither
        buf[:, :, 0] += (arm_band * (96.0 + 68.0 * flare) + core * (232.0 + 22.0 * flare)) * calm
        buf[:, :, 1] += (arm_band * (84.0 + 54.0 * flare) + core * (186.0 + 48.0 * flare)) * calm
        buf[:, :, 2] += (arm_band * (158.0 + 44.0 * flare) + core * (96.0 + 84.0 * flare)) * (0.85 + 0.15 * calm)

    return buf


def render_cosmic_particles(buf, t, alt, cam_y):
    """Draw parallax stars, spirit-moths, 3D spiral galaxy, and return celestial glyph overlays."""
    phase = math.tau * (t / score.LOOP)
    wither = score.wither_progress(t)
    celestial_glyphs = []  # (cell_x, cell_y, unicode_codepoint, rgb, priority)

    # 1. Parallax background starfield with v0.4 procedural celestial hero stars (✦ ✧ ★ ☆).
    for x, wy, depth, bright, freq, p0, rgb, glyph in STARS:
        sy = world_to_y(wy, cam_y * depth + (1.0 - depth) * 0.5)
        if sy < 0.02 or sy > 0.94:
            continue
        vis = score.smoothstep((alt + (0.68 - sy) * 0.85) / 0.48)
        if vis < 0.12:
            continue
        tw = 0.48 + 0.52 * math.sin(phase * freq + p0)
        inten = bright * tw * vis
        px = int(x * (PW - 1))
        py = int(sy * (PH - 1))
        buf[py, px, 0] += rgb[0] * inten
        buf[py, px, 1] += rgb[1] * inten
        buf[py, px, 2] += rgb[2] * inten
        if inten > 0.82 and depth > 0.6:
            cx, cy = px // 2, py // 4
            if 1 <= cx < W - 1 and 1 <= cy < H - 1:
                celestial_glyphs.append((cx, cy, glyph, rgb, 1))

    # 2. Luminous spirit-moths spiraling upward around the braided trunk.
    growth = score.growth_progress(t)
    moth_vis = growth * (1.0 - 0.75 * wither)
    if moth_vis > 0.05:
        for base_wy, rad, p0, revs, col in MOTHS:
            wy = base_wy + 0.08 * math.sin(phase * 2.0 + p0)
            sy = world_to_y(wy, cam_y)
            if sy < 0.04 or sy > 0.90:
                continue
            u_tr = max(0.0, min(1.0, wy / 3.12))
            tx, _ = trunk_spine(u_tr)
            ang = phase * revs + p0
            sx = tx + rad * math.cos(ang)
            wing = (0.55 + 0.45 * math.sin(t * 14.0 + p0)) * moth_vis
            px = int(max(2, min(PW - 3, sx * (PW - 1))))
            py = int(max(2, min(PH - 3, sy * (PH - 1))))
            c_arr = np.array(wither_tint(col, wither), dtype=np.float32) * wing
            buf[py, px] += c_arr
            wy_wing = py - (1 if wing > 0.55 else 0)
            buf[wy_wing, px - 1] += c_arr * 0.65
            buf[wy_wing, px + 1] += c_arr * 0.65

    # 3. 3D tilted rotating spiral galaxy centered at (CX_NORM, wy = 3.50).
    gal_vis = score.smoothstep((alt - 0.56) / 0.26)
    if gal_vis > 0.01:
        r_arr, theta0, z_arr, colors = GALAXY
        ny0 = world_to_y(3.50, cam_y)
        contract = 1.0 - 0.14 * breath_contraction(t)
        ang = theta0 + phase * 1.0
        x3 = r_arr * contract * np.cos(ang)
        y3 = r_arr * contract * np.sin(ang) * 0.58 + z_arr
        depth3 = r_arr * contract * np.sin(ang) * 0.81
        persp = 1.0 / (1.0 + 0.42 * depth3)

        bloom_dt = t - score.BLOOM_TIME
        boost = 1.0 + (0.55 * math.exp(-max(0.0, bloom_dt) * 0.65) if bloom_dt >= 0.0 else 0.0)
        boost *= (1.0 - 0.28 * wither)

        sx = CX_NORM + x3 * persp
        sy = ny0 + y3 * persp * (PW / PH)
        pxs = np.rint(sx * (PW - 1)).astype(np.int32)
        pys = np.rint(sy * (PH - 1)).astype(np.int32)
        valid = (pxs >= 1) & (pxs < PW - 1) & (pys >= 1) & (pys < PH - 1)
        scale = gal_vis * boost * np.clip(0.55 + 0.45 * persp, 0.35, 1.08)

        # Vectorized accumulation into the 180x320 sub-pixel buffer.
        np.add.at(buf, (pys[valid], pxs[valid]), colors[valid] * scale[valid, None])

    return celestial_glyphs


def draw_vector_and_bloom(t, alt, cam_y, events, celestial_glyphs):
    """Draw antialiased Pillow geometry (sanctuary, braided tree, vines, shrines,
    blooming crown star-blossoms, withering embers, final rebirth pulse, planet, seed) + bloom.
    """
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    glow_src = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_src)

    phase = math.tau * (t / score.LOOP)
    growth = score.growth_progress(t)
    bloom = score.bloom_progress(t)
    wither = score.wither_progress(t)

    def add_glyph(x_norm, y_norm, code, rgb, priority=2):
        cx = int(round(x_norm * (W - 1)))
        cy = int(round(y_norm * (H - 1)))
        if 1 <= cx < W - 1 and 1 <= cy < H - 1:
            celestial_glyphs.append((cx, cy, code, rgb, priority))

    # 1. Earthly mossy stone sanctuary with rune-carved monoliths.
    ground_y = world_to_y(0.0, cam_y)
    if ground_y < 1.25:
        gy_px = int(ground_y * SH)
        pts_far = [(0, SH), (0, gy_px + int(4 * SCALE))]
        for k in range(17):
            x = int(k * SW / 16)
            pts_far.append((x, gy_px - int(6 * SCALE) + int((18 * math.sin(k * 0.36 + 0.7) + 6 * math.cos(k * 0.85)) * SCALE)))
        pts_far.append((SW, SH))
        draw.polygon(pts_far, fill=(18, 42, 46, 255))

        pts_near = [(0, SH), (0, gy_px + int(20 * SCALE))]
        for k in range(17):
            x = int(k * SW / 16)
            pts_near.append((x, gy_px + int((12 + 12 * math.sin(k * 0.45) + 6 * math.cos(k * 1.1)) * SCALE)))
        pts_near.append((SW, SH))
        draw.polygon(pts_near, fill=(24, 62, 56, 255))
        draw.line(pts_near[1:-1], fill=(74, 174, 144, 210), width=max(2, int(round(3 * SCALE))))

        cx_px = int(CX_NORM * SW)
        s = SCALE
        left_stone = [(cx_px - int(82 * s), gy_px + int(34 * s)), (cx_px - int(70 * s), gy_px - int(46 * s)),
                      (cx_px - int(48 * s), gy_px - int(38 * s)), (cx_px - int(42 * s), gy_px + int(34 * s))]
        right_stone = [(cx_px + int(44 * s), gy_px + int(34 * s)), (cx_px + int(52 * s), gy_px - int(52 * s)),
                       (cx_px + int(74 * s), gy_px - int(42 * s)), (cx_px + int(84 * s), gy_px + int(34 * s))]
        draw.polygon(left_stone, fill=(36, 52, 74, 255))
        draw.polygon(right_stone, fill=(36, 52, 74, 255))
        draw.line([(cx_px - int(48 * s), gy_px - int(38 * s)), (cx_px - int(42 * s), gy_px + int(20 * s))],
                  fill=(148, 240, 222, 235), width=max(2, int(round(3 * s))))
        draw.line([(cx_px + int(52 * s), gy_px - int(52 * s)), (cx_px + int(44 * s), gy_px + int(20 * s))],
                  fill=(148, 240, 222, 235), width=max(2, int(round(3 * s))))
        rune_pulse = int(150 + 85 * math.sin(phase * 3.0))
        for rx, ry in ((cx_px - int(59 * s), gy_px - int(18 * s)), (cx_px + int(63 * s), gy_px - int(22 * s))):
            draw.line([(rx, ry - int(12 * s)), (rx, ry + int(12 * s))], fill=(116, 248, 224, rune_pulse), width=max(2, int(round(2 * s))))
            draw.line([(rx - int(5 * s), ry - int(4 * s)), (rx + int(5 * s), ry - int(4 * s))], fill=(116, 248, 224, rune_pulse), width=max(2, int(round(2 * s))))
            draw.line([(rx - int(4 * s), ry + int(5 * s)), (rx + int(4 * s), ry + int(5 * s))], fill=(116, 248, 224, rune_pulse), width=max(2, int(round(2 * s))))
            gdraw.ellipse([rx - 12 * s, ry - 15 * s, rx + 12 * s, ry + 15 * s], fill=(92, 236, 212, rune_pulse // 2))

    # 2. Mythic World-Tree: braided trunk, sap pulses, hanging vines, scalloped canopies,
    # perched shrines, galaxy-cradling chalice arches, Act IV Cosmic Bloom, and Act V Withering!
    if growth > 0.002:
        # During Act V, the tree grows gently more translucent/frail; after the 51.0 s
        # Rebirth Pulse it dissolves swiftly into stardust as the new seed plunges.
        if t <= score.REBIRTH_PULSE_TIME:
            tree_alpha = 1.0 - 0.42 * (wither ** 1.4)
        else:
            tree_alpha = 0.58 * max(0.0, 1.0 - score.smoothstep((t - score.REBIRTH_PULSE_TIME) / 3.2))
        a_int = int(255 * tree_alpha)
        if a_int > 4:
            # 2a. Swaying bioluminescent willow-light vines (receding gently in Act V).
            vine_life = max(0.0, 1.0 - wither * 1.15)
            if vine_life > 0.04:
                for vx, vy, vlen, g_app, vp, c_idx in VINES:
                    if growth <= g_app:
                        continue
                    vu = score.smoothstep((growth - g_app) / 0.07) * vine_life
                    sy0 = world_to_y(vy, cam_y)
                    sy1 = world_to_y(vy - vlen * vu, cam_y)
                    if sy1 < -0.15 or sy0 > 1.15:
                        continue
                    sway = 0.018 * math.sin(phase * 3.0 + vp)
                    vpts = []
                    for k in range(6):
                        f = k / 5.0
                        px_v = (vx + sway * (f * f)) * SW
                        py_v = (sy0 + (sy1 - sy0) * f) * SH
                        vpts.append((px_v, py_v))
                    base_c = (98, 244, 218) if c_idx == 0 else (255, 224, 128)
                    vc = wither_tint(base_c, wither)
                    vcol = (vc[0], vc[1], vc[2], int(a_int * 0.56 * vine_life))
                    draw.line(vpts, fill=vcol, width=max(2, int(round(2 * SCALE))), joint="curve")
                    tx, ty = vpts[-1]
                    r_tip = 3.8 * SCALE
                    gdraw.ellipse([tx - r_tip, ty - r_tip, tx + r_tip, ty + r_tip], fill=vcol)

            # 2b. Scalloped 5-lobe canopies (shifting emerald -> autumn amber -> ash lace in Act V!).
            canopy_life = max(0.0, 1.0 - 0.85 * (wither ** 1.15))
            if canopy_life > 0.05:
                for lobes, g_app, tone in CANOPIES:
                    if growth <= g_app:
                        continue
                    cu = score.smoothstep((growth - g_app) / 0.08) * (0.45 + 0.55 * canopy_life)
                    top_base = ((40, 184, 140), (52, 208, 182), (156, 204, 92))[tone]
                    glow_base = ((82, 242, 192), (124, 250, 222), (246, 228, 124))[tone]
                    top_c = wither_tint(top_base, wither)
                    glow_c = wither_tint(glow_base, wither)
                    bot_c = wither_tint((228, 188, 92), wither)
                    bot_g = wither_tint((255, 212, 112), wither)
                    for l_idx, (lx, lwy, lrx, lry) in enumerate(lobes):
                        sy_l = world_to_y(lwy, cam_y)
                        if sy_l < -0.15 or sy_l > 1.15:
                            continue
                        px_l, py_l = lx * SW, sy_l * SH
                        rx_p, ry_p = lrx * SW * cu, lry * SH * cu
                        if l_idx in (1, 2):
                            fc = (*bot_c, int(a_int * 0.55 * canopy_life))
                            gc = (*bot_g, int(a_int * 0.44 * canopy_life))
                        else:
                            fc = (*top_c, int(a_int * 0.58 * canopy_life))
                            gc = (*glow_c, int(a_int * 0.48 * canopy_life))
                        bbox = [px_l - rx_p, py_l - ry_p, px_l + rx_p, py_l + ry_p]
                        draw.ellipse(bbox, fill=fc)
                        gdraw.ellipse(bbox, fill=gc)

            # 2c. Flared roots, sweeping boughs, twigs, and galaxy-cradling chalice crown arches.
            for pts, width, g0, g1, kind in TREE_CURVES:
                if growth <= g0:
                    continue
                seg_u = min(1.0, (growth - g0) / max(1e-4, g1 - g0))
                n_show = max(2, int(math.ceil(seg_u * (len(pts) - 1))) + 1)
                spts = [(p[0] * SW, world_to_y(p[1], cam_y) * SH) for p in pts[:n_show]]
                ys = [p[1] for p in spts]
                if max(ys) < -50 or min(ys) > SH + 50:
                    continue
                w_px = max(2, int(round(width * SCALE * (0.45 + 0.55 * seg_u))))
                if kind == "root":
                    draw.line(spts, fill=(*wither_tint((138, 92, 42), wither), int(a_int * 0.88)), width=w_px + 2, joint="curve")
                    draw.line(spts, fill=(*wither_tint((96, 236, 218), wither), int(a_int * 0.72)), width=max(2, w_px // 2), joint="curve")
                    gdraw.line(spts, fill=(*wither_tint((84, 224, 204), wither), int(a_int * 0.50)), width=w_px + 2)
                elif kind == "bough":
                    draw.line(spts, fill=(*wither_tint((176, 116, 48), wither), int(a_int * 0.80)), width=w_px + 1, joint="curve")
                    draw.line(spts, fill=(*wither_tint((252, 218, 126), wither), int(a_int * 0.72)), width=max(1, w_px // 2), joint="curve")
                    gdraw.line(spts, fill=(*wither_tint((238, 188, 92), wither), int(a_int * 0.42)), width=w_px + 2)
                elif kind == "crown":
                    # Chalice arches brighten brilliantly at Bloom, then pale to silver-ash filigree in Act V!
                    c_main = wither_tint((255, 224, 142) if bloom > 0.1 else (246, 210, 128), wither)
                    c_glow = wither_tint((214, 168, 255), wither)
                    w_cr = max(2, int(round(w_px * (1.0 - 0.30 * wither))))
                    draw.line(spts, fill=(*c_main, int(a_int * (0.68 + 0.18 * bloom))), width=w_cr, joint="curve")
                    gdraw.line(spts, fill=(*c_glow, int(a_int * (0.52 + 0.25 * bloom) * (1.0 - 0.50 * wither))), width=w_cr + int(4 * SCALE))
                else:
                    draw.line(spts, fill=(*wither_tint((138, 226, 174), wither), int(a_int * 0.68)), width=w_px, joint="curve")

            # 2d. Braided double-helix gnarled central trunk.
            for i in range(len(TRUNK_SAMPLES) - 1):
                x0, wy0, w0, g0, u0 = TRUNK_SAMPLES[i]
                x1, wy1, w1, g1, u1 = TRUNK_SAMPLES[i + 1]
                if growth <= g0:
                    continue
                u = min(1.0, (growth - g0) / max(1e-4, g1 - g0))
                sy0 = world_to_y(wy0, cam_y)
                sy1 = world_to_y(wy0 + (wy1 - wy0) * u, cam_y)
                if (sy0 < -0.15 and sy1 < -0.15) or (sy0 > 1.15 and sy1 > 1.15):
                    continue
                twist0 = math.sin(u0 * math.tau * 3.5) * (w0 * SCALE * 0.46)
                twist1 = math.sin((u0 + (u1 - u0) * u) * math.tau * 3.5) * (w1 * SCALE * 0.46)
                sx0, sx1 = x0 * SW, (x0 + (x1 - x0) * u) * SW
                py0, py1 = sy0 * SH, sy1 * SH
                w_strand = max(2, int(round(w0 * SCALE * 0.58 * (0.5 + 0.5 * u))))

                c_dark = wither_tint((134, 82, 34), wither)
                c_gold = wither_tint((212, 152, 66), wither)
                c_vein = wither_tint((255, 232, 148), wither)
                draw.line([(sx0 - twist0, py0), (sx1 - twist1, py1)], fill=(*c_dark, a_int), width=w_strand + 2)
                draw.line([(sx0 + twist0, py0), (sx1 + twist1, py1)], fill=(*c_gold, a_int), width=w_strand + 1)
                draw.line([(sx0 + twist0 * 0.35, py0), (sx1 + twist1 * 0.35, py1)],
                          fill=(*c_vein, int(a_int * (1.0 - 0.35 * wither))), width=max(2, w_strand // 2))
                gdraw.line([(sx0, py0), (sx1, py1)],
                           fill=(*wither_tint((255, 194, 92), wither), int(a_int * 0.46 * (1.0 - 0.50 * wither))),
                           width=w_strand + int(5 * SCALE))

            # 2e. Beat-synced glowing cyan-gold sap pulses visibly climbing the braided trunk.
            for t_hb, strength in HEARTBEATS:
                dt_p = (t - t_hb) % score.LOOP
                if dt_p > 3.6:
                    continue
                u_p = (dt_p / 3.6) * min(1.0, growth)
                px_n, wy_p = trunk_spine(u_p)
                sy_p = world_to_y(wy_p, cam_y)
                if sy_p < -0.05 or sy_p > 1.05:
                    continue
                fade = math.sin(math.pi * (dt_p / 3.6)) * strength * tree_alpha
                px_p, py_p = px_n * SW, sy_p * SH
                pr = (5.5 + 3.0 * fade) * SCALE
                sc_glow = wither_tint((110, 248, 228), wither)
                gdraw.ellipse([px_p - pr * 1.9, py_p - pr * 1.9, px_p + pr * 1.9, py_p + pr * 1.9],
                              fill=(*sc_glow, int(190 * fade)))
                draw.ellipse([px_p - pr * 0.7, py_p - pr * 0.7, px_p + pr * 0.7, py_p + pr * 0.7],
                             fill=(255, 252, 226, int(245 * fade)))

            # 2f. Tiny perched lantern shrines tucked into giant bough forks (scale cue!).
            for sh_x, sh_wy, g_app in SHRINES:
                if growth <= g_app:
                    continue
                su = score.smoothstep((growth - g_app) / 0.06) * tree_alpha
                sy_s = world_to_y(sh_wy, cam_y)
                if sy_s < -0.08 or sy_s > 1.08:
                    continue
                sx_p, sy_p = sh_x * SW, sy_s * SH
                sa = int(255 * su)
                s = SCALE
                draw.polygon([(sx_p - 12 * s, sy_p - 2 * s), (sx_p, sy_p - 9 * s), (sx_p + 12 * s, sy_p - 2 * s)],
                             fill=(46, 56, 78, sa))
                draw.rectangle([sx_p - 5 * s, sy_p - 2 * s, sx_p + 5 * s, sy_p + 6 * s], fill=(255, 214, 108, sa))
                gdraw.ellipse([sx_p - 14 * s, sy_p - 10 * s, sx_p + 14 * s, sy_p + 14 * s],
                              fill=(255, 186, 74, int(165 * su)))

            # 2g. ACT IV COSMIC BLOOM: Crown-tip filigree tendrils & star-blossoms reaching into the galaxy!
            if bloom > 0.01:
                blossom_palettes = (
                    ((255, 234, 148), (255, 198, 96)),   # radiant solar gold
                    ((128, 248, 255), (96, 214, 255)),   # cosmic nebula cyan
                    ((246, 178, 255), (214, 128, 255)),  # starlight orchid
                )
                for tip_x, tip_y, dx, dy, glyph, tone in CROWN_TIPS:
                    sy0 = world_to_y(tip_y, cam_y)
                    if sy0 < -0.10 or sy0 > 1.10:
                        continue
                    # Delicate blooming filigree tendrils reaching further into the spiral arms!
                    end_x = tip_x + dx * bloom
                    end_y = tip_y + dy * bloom
                    sy1 = world_to_y(end_y, cam_y)
                    c_core, c_petal = blossom_palettes[tone]
                    c_core = wither_tint(c_core, wither)
                    c_petal = wither_tint(c_petal, wither)
                    tpts = _sample_cubic_bezier(
                        (tip_x * SW, sy0 * SH),
                        ((tip_x + dx * 0.45 * bloom) * SW, world_to_y(tip_y + dy * 0.25 * bloom, cam_y) * SH),
                        ((tip_x + dx * 0.80 * bloom) * SW, world_to_y(tip_y + dy * 0.72 * bloom, cam_y) * SH),
                        (end_x * SW, sy1 * SH),
                        6,
                    )
                    draw.line(tpts, fill=(*c_petal, int(185 * bloom * tree_alpha)), width=max(2, int(round(2.2 * SCALE))), joint="curve")
                    gdraw.line(tpts, fill=(*c_core, int(175 * bloom * tree_alpha)), width=max(3, int(round(5.0 * SCALE))))

                    # Star-blossom halo bursting at the tip + crisp procedural celestial glyph (❖ / ✦ / ✴)!
                    bx, by = end_x * SW, sy1 * SH
                    pulse = 0.88 + 0.14 * math.sin(t * 6.5 + tip_x * 12.0)
                    br = (10.5 * bloom * pulse) * SCALE
                    gdraw.ellipse([bx - br * 1.9, by - br * 1.9, bx + br * 1.9, by + br * 1.9],
                                  fill=(*c_petal, int(180 * bloom * tree_alpha)))
                    draw.ellipse([bx - br * 0.55, by - br * 0.55, bx + br * 0.55, by + br * 0.55],
                                 fill=(*c_core, int(200 * bloom * tree_alpha)))
                    if bloom > 0.25 and 0.08 < sy1 < 0.86:
                        add_glyph(end_x, sy1, glyph, c_core, priority=4)

    # 3. ACT V GOLDEN WITHERING: Detaching autumn star-petals & drifting embers rising into stardust!
    if t >= score.WITHER_START:
        for x0, wy0, detach_w, vx, vy, ep, glyph, rgb in WITHER_EMBERS:
            if t < score.REBIRTH_PULSE_TIME:
                if wither <= detach_w:
                    continue
                age = (wither - detach_w) / max(0.15, 1.0 - detach_w)
            else:
                # After the 51.0 s rebirth pulse, remaining embers float out swiftly and dissolve.
                age = 1.0 + (t - score.REBIRTH_PULSE_TIME) * 0.55
            if age > 1.6:
                continue
            life = math.sin(min(1.0, age) * math.pi) if age < 1.0 else max(0.0, 1.0 - (age - 1.0) / 0.6)
            drift_t = age * 2.2
            ex = x0 + vx * drift_t + 0.022 * math.sin(drift_t * 3.8 + ep)
            ewy = wy0 + vy * drift_t
            sy_e = world_to_y(ewy, cam_y)
            if sy_e < 0.04 or sy_e > 0.92 or ex < 0.04 or ex > 0.96:
                continue
            ec = wither_tint(rgb, min(1.0, 0.35 + 0.65 * age))
            ex_p, ey_p = ex * SW, sy_e * SH
            er = (3.4 + 2.2 * life) * SCALE
            gdraw.ellipse([ex_p - er * 1.8, ey_p - er * 1.8, ex_p + er * 1.8, ey_p + er * 1.8],
                          fill=(*ec, int(175 * life)))
            if life > 0.35:
                add_glyph(ex, sy_e, glyph, ec, priority=3)

    # 4. ACT V -> VI CHALICE HEART EMBER: As the outer crown turns silver-ash (45..51 s),
    # one last glowing ember gathers at the chalice center before the 51.0 s Rebirth Pulse!
    if 44.5 <= t <= score.REBIRTH_PULSE_TIME + 0.4:
        heart_x, heart_wy = CX_NORM, 3.24
        hy_n = world_to_y(heart_wy, cam_y)
        if 0.06 < hy_n < 0.90:
            gather = score.smoothstep((t - 44.5) / 4.5)
            inhale = rebirth_inhale(t)
            ember_fade = gather * (1.0 if t <= score.REBIRTH_PULSE_TIME else max(0.0, 1.0 - (t - score.REBIRTH_PULSE_TIME) / 0.4))
            hp_x, hp_y = heart_x * SW, hy_n * SH
            hr = (10.5 * (1.0 - 0.38 * inhale) + 2.2 * math.sin(t * 7.0)) * SCALE * ember_fade
            gdraw.ellipse([hp_x - hr * 2.8, hp_y - hr * 2.8, hp_x + hr * 2.8, hp_y + hr * 2.8],
                          fill=(255, 194, 96, int(185 * ember_fade)))
            draw.ellipse([hp_x - hr * 0.75, hp_y - hr * 0.75, hp_x + hr * 0.75, hp_y + hr * 0.75],
                         fill=(255, 250, 224, int(205 * ember_fade)))
            if ember_fade > 0.35:
                add_glyph(heart_x, hy_n, 0x2734 if inhale > 0.3 else 0x2726, (255, 240, 186), priority=5)

    # 5. Orbiting ringed sapphire planet (upper-left Shorts safe zone).
    gal_vis = score.smoothstep((alt - 0.60) / 0.25)
    if gal_vis > 0.02:
        py_n = world_to_y(3.60, cam_y) + 0.012 * math.cos(phase)
        edge_fade = score.smoothstep((py_n - 0.05) / 0.09)
        if edge_fade > 0.02:
            pa = int(205 * gal_vis * edge_fade)
            px_c = (0.24 + 0.032 * math.sin(phase)) * SW
            py_c = py_n * SH
            pr = 18.0 * SCALE * (0.72 + 0.28 * gal_vis)
            ring_box = [px_c - pr * 2.2, py_c - pr * 0.55, px_c + pr * 2.2, py_c + pr * 0.55]
            draw.arc(ring_box, 180, 360, fill=(248, 206, 128, int(pa * 0.78)), width=max(3, int(round(4 * SCALE))))
            pbox = [px_c - pr, py_c - pr, px_c + pr, py_c + pr]
            draw.ellipse(pbox, fill=(38, 86, 162, pa))
            draw.ellipse([px_c - pr * 0.80, py_c - pr * 0.82, px_c + pr * 0.52, py_c + pr * 0.42],
                         fill=(114, 202, 255, pa))
            gdraw.ellipse(pbox, fill=(96, 188, 255, int(pa * 0.48)))
            draw.arc(ring_box, 0, 180, fill=(255, 228, 158, int(pa * 0.78)), width=max(3, int(round(4 * SCALE))))

    # 6. CLIMAX 1 — Double golden + cyan Cosmic Bloom shockwaves expanding at 34.50 s!
    bloom_dt = t - score.BLOOM_TIME
    if 0.0 <= bloom_dt <= 4.4:
        ny_px = world_to_y(3.50, cam_y) * SH
        cx_px = CX_NORM * SW
        u1 = bloom_dt / 4.4
        f1 = (1.0 - u1) ** 1.35
        r1 = (14.0 + (u1 ** 0.70) * 156.0) * SCALE
        draw.ellipse([cx_px - r1, ny_px - r1, cx_px + r1, ny_px + r1],
                     outline=(255, 240, 178, int(195 * f1)), width=max(2, int(5 * SCALE * f1)))
        gdraw.ellipse([cx_px - r1, ny_px - r1, cx_px + r1, ny_px + r1],
                      outline=(255, 204, 108, int(185 * f1)), width=max(2, int(9 * SCALE * f1)))
        if bloom_dt >= 0.35:
            u2 = (bloom_dt - 0.35) / 4.05
            f2 = (1.0 - u2) ** 1.4
            r2 = (10.0 + (u2 ** 0.72) * 130.0) * SCALE
            draw.ellipse([cx_px - r2, ny_px - r2, cx_px + r2, ny_px + r2],
                         outline=(128, 242, 255, int(175 * f2)), width=max(1, int(4 * SCALE * f2)))
            gdraw.ellipse([cx_px - r2, ny_px - r2, cx_px + r2, ny_px + r2],
                          outline=(98, 226, 255, int(160 * f2)), width=max(2, int(7 * SCALE * f2)))
        if bloom_dt < 1.2:
            add_glyph(CX_NORM, world_to_y(3.50, cam_y), 0x2734, (255, 246, 204), priority=5)

    # 7. CLIMAX 2 — Final Rebirth Pulse shockwave at 51.00 s birthing the new Worldseed!
    rb_dt = t - score.REBIRTH_PULSE_TIME
    if 0.0 <= rb_dt <= 3.6:
        rx_px = CX_NORM * SW
        ry_n = world_to_y(3.24, cam_y)
        ry_px = ry_n * SH
        ur = rb_dt / 3.6
        fr = (1.0 - ur) ** 1.3
        rr = (12.0 + (ur ** 0.68) * 158.0) * SCALE
        draw.ellipse([rx_px - rr, ry_px - rr, rx_px + rr, ry_px + rr],
                     outline=(255, 246, 212, int(215 * fr)), width=max(2, int(5 * SCALE * fr)))
        gdraw.ellipse([rx_px - rr, ry_px - rr, rx_px + rr, ry_px + rr],
                      outline=(140, 248, 232, int(195 * fr)), width=max(2, int(10 * SCALE * fr)))
        # Ring of dispersing celestial rebirth sparks shattering the last ash crown.
        if rb_dt < 2.2:
            for k in range(8):
                ang = k * (math.tau / 8.0) + rb_dt * 0.45
                sx_r = CX_NORM + (rr / SW) * 0.92 * math.cos(ang)
                sy_r = ry_n + (rr / SH) * 0.92 * math.sin(ang)
                if 0.06 < sx_r < 0.88 and 0.08 < sy_r < 0.86:
                    add_glyph(sx_r, sy_r, 0x2726 if k % 2 == 0 else 0x2727, (255, 236, 178), priority=4)

    # 8. Synchronized musical spark flares.
    for ev in events:
        dt = (t - ev.time) % score.LOOP
        if dt > 0.65:
            continue
        fade = (1.0 - dt / 0.65) ** 1.4
        ex, ey = ev.x_norm * SW, ev.y_norm * SH
        rad = (2.5 + 8.0 * (dt / 0.65)) * SCALE
        if ev.kind == "seed":
            col = (255, 228, 138, int(215 * fade))
        elif ev.kind == "blossom":
            col = (128, 255, 206, int(215 * fade))
        elif ev.kind == "aurora":
            col = (176, 224, 255, int(205 * fade))
        elif ev.kind == "ember":
            col = (255, 176, 114, int(195 * fade))
        else:
            col = (255, 236, 172, int(215 * fade))
        gdraw.ellipse([ex - rad, ey - rad, ex + rad, ey + rad], fill=col)
        if dt < 0.24:
            add_glyph(ev.x_norm, ev.y_norm, 0x2726 if ev.kind in ("star", "comet") else 0x2727, col[:3], priority=2)

    # 9. The luminous Worldseed (resting at 0..2.6 s, sleek comet plunging at 51.0..60.0 s).
    if t < 2.6 or t >= score.SEED_DROP_START:
        if t < 2.6:
            sx, sy = CX_NORM, 0.72
            pulse = 0.88 + 0.14 * math.sin(t * 7.5)
            seed_fade = 1.0 - score.smoothstep((t - 1.5) / 1.1)
            sr = 6.5 * SCALE * pulse
        else:
            sx, sy = score.star_seed_pos(t)
            pulse = 0.95 + 0.12 * math.sin(t * 11.0)
            seed_fade = 1.0
            sr = 5.5 * SCALE * pulse
            tail_pts = []
            for k in range(24, -1, -1):
                tp = max(score.SEED_DROP_START, t - k * 0.065)
                tx_n, ty_n = score.star_seed_pos(tp)
                trail_lift = (k / 24.0) * 0.25 * (1.0 - score.smoothstep((t - 58.2) / 1.2))
                tail_pts.append((tx_n * SW, (ty_n - trail_lift) * SH))
            for k in range(len(tail_pts) - 1):
                u_t = (k + 1) / len(tail_pts)
                tf = u_t ** 1.5
                c_line = (255, int(192 + 56 * tf), int(106 + 124 * tf), int(155 * tf))
                draw.line([tail_pts[k], tail_pts[k + 1]], fill=c_line, width=max(1, int(round(5.0 * SCALE * tf))))
                gdraw.line([tail_pts[k], tail_pts[k + 1]], fill=(120, 234, 224, int(165 * tf)), width=max(2, int(round(11.0 * SCALE * tf))))
            # Delicate sparkling tail flecks (✦ ✧) behind the falling seed.
            if t < 58.6:
                for k_s in (6, 13, 19):
                    tx_p, ty_p = tail_pts[max(0, len(tail_pts) - 1 - k_s)]
                    add_glyph(tx_p / SW, ty_p / SH, 0x2726 if k_s == 6 else 0x2727, (255, 232, 168), priority=3)

        sxp, syp = sx * SW, sy * SH
        a_s = int(205 * seed_fade)
        gdraw.ellipse([sxp - sr * 2.6, syp - sr * 2.6, sxp + sr * 2.6, syp + sr * 2.6],
                      fill=(116, 238, 224, int(150 * seed_fade)))
        gdraw.ellipse([sxp - sr * 1.5, syp - sr * 1.5, sxp + sr * 1.5, syp + sr * 1.5],
                      fill=(255, 218, 114, int(210 * seed_fade)))
        draw.ellipse([sxp - sr, syp - sr, sxp + sr, syp + sr], fill=(255, 250, 224, a_s))
        if seed_fade > 0.45:
            seed_glyph = 0x2756 if (t < 2.6 or t >= 59.2) else 0x2726
            add_glyph(sx, sy, seed_glyph, (255, 252, 230), priority=5)

    # Fast, crisp two-scale optical bloom:
    # 1) Downsample 2x supersampled 360x640 -> 180x320 native Braille resolution.
    # 2) Tight halo on 180x320 (r=2.2) + wide atmospheric halo on 90x160 (r=4.2) -> 180x320.
    vec_ds = np.asarray(layer.resize((PW, PH), Image.Resampling.BILINEAR), dtype=np.float32)
    glow_mid = glow_src.resize((PW, PH), Image.Resampling.BILINEAR)
    b1_ds = np.asarray(glow_mid.filter(ImageFilter.GaussianBlur(radius=2.2)), dtype=np.float32)
    glow_low = glow_mid.resize((PW // 2, PH // 2), Image.Resampling.BILINEAR)
    b2_ds = np.asarray(
        glow_low.filter(ImageFilter.GaussianBlur(radius=4.2)).resize((PW, PH), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    return vec_ds, b1_ds, b2_ds


def quantize_to_cells(rgb_field, vec_alpha, celestial_glyphs):
    """Vectorized NumPy quantizer: 180x320 RGB -> 90x80 Lab Player v0.4 5-byte cells."""
    bg = np.array(BACKGROUND, dtype=np.float32)
    diff = np.maximum(0.0, rgb_field - bg[None, None, :])
    lum = (0.299 * diff[:, :, 0] + 0.587 * diff[:, :, 1] + 0.114 * diff[:, :, 2]) / 245.0
    lum = np.clip(lum, 0.0, 1.0)

    lit = (lum ** 0.86) > (_BAYER_TILE * 0.92 + 0.04)

    lit_cells = lit.reshape(H, 4, W, 2).transpose(0, 2, 1, 3)
    lum_cells = lum.reshape(H, 4, W, 2).transpose(0, 2, 1, 3)
    alpha_cells = vec_alpha.reshape(H, 4, W, 2).transpose(0, 2, 1, 3)
    rgb_cells = np.clip(rgb_field, 0.0, 255.0).reshape(H, 4, W, 2, 3).transpose(0, 2, 1, 3, 4)

    braille_mask = np.sum(lit_cells.astype(np.uint16) * _BRAILLE_WEIGHTS[None, None, :, :], axis=(2, 3))

    weights = (lit_cells.astype(np.float32) * (0.25 + lum_cells))[:, :, :, :, None]
    w_sum = np.sum(weights, axis=(2, 3))
    mean_rgb = np.sum(rgb_cells * weights, axis=(2, 3)) / np.maximum(1e-5, w_sum)
    q_rgb = (np.clip(np.rint(mean_rgb), 0, 255).astype(np.uint8) & 0xFC)

    chars = np.where(braille_mask == 0, np.uint16(0x20), np.uint16(0x2800) + braille_mask)

    min_alpha = np.min(alpha_cells, axis=(2, 3))
    solid_mask = (braille_mask == 0xFF) & (min_alpha > 0.92)
    chars = np.where(solid_mask, np.uint16(0x2588), chars)

    top_half = (braille_mask == 0x1B) & (np.min(alpha_cells[:, :, :2, :], axis=(2, 3)) > 0.80)
    bot_half = (braille_mask == 0xE4) & (np.min(alpha_cells[:, :, 2:, :], axis=(2, 3)) > 0.80)
    chars = np.where(top_half, np.uint16(0x2580), chars)
    chars = np.where(bot_half, np.uint16(0x2584), chars)

    # Stamp v0.4 procedural celestial symbols (✦ ✧ ✴ ❖ ★ ☆) by priority so hero
    # crown star-blossoms, rebirth sparks, and background stars stay crisp.
    celestial_glyphs.sort(key=lambda item: item[4])
    for cx, cy, code, rgb, prio in celestial_glyphs:
        if prio >= 4 or (chars[cy, cx] != 0x2588 and braille_mask[cy, cx] <= 0x24):
            chars[cy, cx] = np.uint16(code)
            q_rgb[cy, cx] = (rgb[0] & 0xFC, rgb[1] & 0xFC, rgb[2] & 0xFC)

    empty = (chars == 0x20)
    q_rgb[empty] = (255, 255, 255)

    out = np.empty((H, W, 5), dtype=np.uint8)
    out[:, :, 0] = (chars & 0xFF).astype(np.uint8)
    out[:, :, 1] = (chars >> 8).astype(np.uint8)
    out[:, :, 2:] = q_rgb
    return out.tobytes(), chars, q_rgb


def render_frame(frame_index, events=None):
    """Render one frame (0..FRAMES-1) and return (cell_bytes, chars_grid, rgb_grid)."""
    if events is None:
        events = score.compose()
    t = frame_index / score.FPS
    alt = score.camera_altitude(t)
    cam_y = 3.22 * alt

    buf = render_sky_and_atmosphere(t, alt, cam_y)
    celestial_glyphs = render_cosmic_particles(buf, t, alt, cam_y)
    vec_ds, b1_ds, b2_ds = draw_vector_and_bloom(t, alt, cam_y, events, celestial_glyphs)

    alpha = vec_ds[:, :, 3:4] / 255.0
    buf = buf * (1.0 - alpha) + vec_ds[:, :, :3] * alpha
    buf += b1_ds[:, :, :3] * (b1_ds[:, :, 3:4] / 255.0) * 0.68
    buf += b2_ds[:, :, :3] * (b2_ds[:, :, 3:4] / 255.0) * 0.44
    buf = np.clip(buf, 0.0, 255.0)

    return quantize_to_cells(buf, alpha[:, :, 0], celestial_glyphs)


def preview_ansi(chars, q_rgb):
    """Format a frame with 24-bit ANSI color for a UTF-8 terminal."""
    bg = f"\x1b[48;2;{BACKGROUND[0]};{BACKGROUND[1]};{BACKGROUND[2]}m"
    lines = []
    for y in range(H):
        row = [bg]
        for x in range(W):
            ch = int(chars[y, x])
            if ch == 0x20:
                row.append(" ")
            else:
                r, g, b = int(q_rgb[y, x, 0]), int(q_rgb[y, x, 1]), int(q_rgb[y, x, 2])
                row.append(f"\x1b[38;2;{r};{g};{b}m{chr(ch)}")
        row.append("\x1b[0m")
        lines.append("".join(row))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Preview one frame of Worldseed in a terminal.")
    parser.add_argument("frame", nargs="?", type=int, default=420, help="Frame index (0..1799)")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    args = parser.parse_args()
    idx = max(0, min(score.FRAMES - 1, args.frame))
    _, chars, q_rgb = render_frame(idx, score.compose(args.seed))
    sys.stdout.write(preview_ansi(chars, q_rgb) + "\n")


if __name__ == "__main__":
    main()
