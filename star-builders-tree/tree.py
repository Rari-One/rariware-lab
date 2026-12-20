"""Braille 9:16 portrait renderer for The Star-Builder's Tree.

Draws a snowy nocturnal clearing on a 60 x 53 cell grid (120 x 212 square
Braille sub-pixels). Every background star, snowdrift, and falling snowflake
uses exact integer cycles over the 42.0-second loop, and the departing spark
follows an unbroken curve across frame 839 -> frame 0 for a true seamless
Reels/Shorts loop.

Run directly to preview any frame in a 24-bit color terminal:
    python3 tree.py 650
"""

from __future__ import annotations

import math
import random
import struct
import sys

from score import (
    COLS,
    DOT_H,
    DOT_W,
    FPS,
    FRAMES,
    GARLANDS,
    LOOP,
    ORNAMENTS,
    ROWS,
    T_STAR_IGNITE,
    TIERS,
    TREE_BASE_Y,
    TREE_CX,
    TREE_TOP_Y,
    TRUNK_BOTTOM_Y,
    aurora_intensity,
    clamp,
    dissolve_factor,
    flurry_progress,
    garland_point,
    garland_visibility,
    light_wave_y,
    ornament_visibility,
    smoothstep,
    spark_state,
    star_intensity,
    tier_bloom,
)

# Unicode Braille Patterns (U+2800..U+28FF) dot bit layout inside a 2 x 4 cell.
BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = clamp(t)
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def add_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], scale: float = 1.0) -> tuple[int, int, int]:
    return (
        min(255, int(c0[0] + c1[0] * scale)),
        min(255, int(c0[1] + c1[1] * scale)),
        min(255, int(c0[2] + c1[2] * scale)),
    )


# ---------------------------------------------------------------------------
# Deterministic periodic scene tables (fixed seed -> byte-for-byte identical)
# ---------------------------------------------------------------------------
_RNG = random.Random(20261225)

# Background stars: (x, y, cycles_per_loop, phase, base_rgb)
STARS: tuple[tuple[int, int, int, float, tuple[int, int, int]], ...] = tuple(
    (
        _RNG.randrange(2, DOT_W - 2),
        _RNG.randrange(2, 148),
        _RNG.choice((2, 3, 4, 5)),
        _RNG.uniform(0.0, 2.0 * math.pi),
        _RNG.choice(((155, 182, 232), (218, 228, 252), (244, 226, 186), (178, 212, 244))),
    )
    for _ in range(72)
)

# Periodic falling snowflakes: exact integer vertical wraps over LOOP so
# frame 839 -> frame 0 has zero jump!
# (x0, y0, wraps_per_loop, sway_amp, sway_cycles, phase, bright)
SNOWFLAKES: tuple[tuple[float, float, int, float, int, float, float], ...] = tuple(
    (
        _RNG.uniform(0.0, DOT_W),
        _RNG.uniform(0.0, DOT_H),
        _RNG.choice((1, 2, 3)),
        _RNG.uniform(2.0, 6.5),
        _RNG.choice((2, 3, 4)),
        _RNG.uniform(0.0, 2.0 * math.pi),
        _RNG.uniform(0.55, 1.0),
    )
    for _ in range(64)
)

# Precomputed pine needle texture dots for each of the 6 tiers so the foliage
# looks rich, organic, and completely flicker-free.
# Each entry: (x, y, edge_dist, is_frost_tip, shade_noise)
TIER_DOTS: list[list[tuple[int, int, float, bool, float]]] = []
for _tier in TIERS:
    pts: list[tuple[int, int, float, bool, float]] = []
    y0 = int(_tier.y_top)
    y1 = int(_tier.y_bot)
    for py in range(y0, y1 + 1):
        v = (py - _tier.y_top) / max(1.0, _tier.y_bot - _tier.y_top)
        # Scalloped bough width so the pine has charming organic evergreen tufts
        scallop = 1.0 + 0.08 * math.sin(v * math.pi * 2.5 + _tier.index * 1.1)
        half_w = lerp(_tier.half_w_top, _tier.half_w_bot, v) * scallop
        x_lo = max(2, int(TREE_CX - half_w))
        x_hi = min(DOT_W - 3, int(TREE_CX + half_w))
        for px in range(x_lo, x_hi + 1):
            dx = abs(px - TREE_CX)
            edge_frac = dx / max(1.0, half_w)
            # Bottom fringe scallops so lower edges droop gently like real pine boughs
            fringe = 0.0
            if v > 0.78:
                fringe = 0.18 * math.sin(dx * 0.55 + _tier.index * 1.7)
            if v + fringe > 1.02:
                continue
            # Slight organic stipple density (denser inside, feathery at tips)
            h = math.sin(px * 12.9898 + py * 78.233 + _tier.index * 37.719) * 43758.5453
            noise = h - math.floor(h)
            if edge_frac > 0.88 and noise > 0.72:
                continue
            if noise < 0.12 and edge_frac < 0.75:
                continue
            is_frost = (edge_frac > 0.84) or (v > 0.85 and noise > 0.55)
            pts.append((px, py, edge_frac, is_frost, noise))
    TIER_DOTS.append(pts)

# Distant background forest horizon silhouette (y = 165..184)
HORIZON_Y: tuple[int, ...] = tuple(
    int(
        177
        - 6.0 * math.exp(-((x - 14.0) / 7.5) ** 2)
        - 8.0 * math.exp(-((x - 106.0) / 8.5) ** 2)
        - 4.0 * math.exp(-((x - 28.0) / 5.5) ** 2)
        - 5.0 * math.exp(-((x - 92.0) / 6.0) ** 2)
        + 1.6 * math.sin(x * 0.22)
    )
    for x in range(DOT_W)
)

# Foreground snowdrift crest line (y = 182..192)
SNOW_CREST_Y: tuple[float, ...] = tuple(
    185.0 + 3.2 * math.sin(x * 0.055 + 0.5) - 2.4 * math.exp(-((x - TREE_CX) / 34.0) ** 2)
    for x in range(DOT_W)
)

# Swirling golden snow flurry particles (active only during 37.5..41.5 s)
FLURRY_PARTICLES: tuple[tuple[float, float, float, float, float], ...] = tuple(
    (
        _RNG.uniform(0.0, 2.0 * math.pi),   # base angle
        _RNG.uniform(14.0, 52.0),           # spiral radius
        _RNG.uniform(30.0, 195.0),          # base y
        _RNG.uniform(1.5, 3.2),             # angular speed
        _RNG.uniform(0.6, 1.0),             # brightness
    )
    for _ in range(95)
)


class BrailleCanvas:
    """120 x 212 Braille dot buffer with priority-based 24-bit cell coloring."""

    def __init__(self) -> None:
        n = COLS * ROWS
        self.masks = [0] * n
        self.r = [0] * n
        self.g = [0] * n
        self.b = [0] * n
        self.prio = [-1.0] * n
        self.chars: dict[int, tuple[str, tuple[int, int, int], float]] = {}

    def dot(self, x: float, y: float, rgb: tuple[int, int, int], priority: float = 1.0) -> None:
        ix = int(round(x))
        iy = int(round(y))
        if ix < 0 or ix >= DOT_W or iy < 0 or iy >= DOT_H:
            return
        idx = (iy >> 2) * COLS + (ix >> 1)
        self.masks[idx] |= BRAILLE_BITS[iy & 3][ix & 1]
        if priority >= self.prio[idx]:
            self.prio[idx] = priority
            self.r[idx], self.g[idx], self.b[idx] = rgb

    def glyph(self, col: int, row: int, ch: str, rgb: tuple[int, int, int], priority: float = 20.0) -> None:
        if 0 <= col < COLS and 0 <= row < ROWS:
            idx = row * COLS + col
            prev = self.chars.get(idx)
            if prev is None or priority >= prev[2]:
                self.chars[idx] = (ch, rgb, priority)

    def disc(
        self,
        cx: float,
        cy: float,
        radius: float,
        core_rgb: tuple[int, int, int],
        edge_rgb: tuple[int, int, int],
        priority: float = 8.0,
    ) -> None:
        r_ceil = int(math.ceil(radius)) + 1
        r2 = radius * radius
        for dy in range(-r_ceil, r_ceil + 1):
            for dx in range(-r_ceil, r_ceil + 1):
                d2 = dx * dx + dy * dy
                if d2 <= r2:
                    u = math.sqrt(d2) / max(0.01, radius)
                    rgb = lerp_rgb(core_rgb, edge_rgb, u * u)
                    self.dot(cx + dx, cy + dy, rgb, priority + (1.0 - u) * 0.5)

    def ring(
        self,
        cx: float,
        cy: float,
        radius: float,
        rgb: tuple[int, int, int],
        priority: float = 7.0,
        samples: int = 28,
    ) -> None:
        for i in range(samples):
            a = 2.0 * math.pi * i / samples
            self.dot(cx + math.cos(a) * radius, cy + math.sin(a) * radius, rgb, priority)

    def pack_frame(self) -> bytes:
        """Encode the 60 x 53 grid into Lab Player's 5-byte cell binary format."""
        out = bytearray(COLS * ROWS * 5)
        pack_into = struct.pack_into
        masks = self.masks
        rr, gg, bb = self.r, self.g, self.b
        chars = self.chars
        for idx in range(COLS * ROWS):
            ov = chars.get(idx)
            if ov is not None:
                ch, (cr, cg, cb), _ = ov
                pack_into("<HBBB", out, idx * 5, ord(ch), cr, cg, cb)
            else:
                m = masks[idx]
                if m:
                    pack_into("<HBBB", out, idx * 5, 0x2800 | m, rr[idx], gg[idx], bb[idx])
                else:
                    pack_into("<HBBB", out, idx * 5, 0x20, 6, 9, 22)
        return bytes(out)


# ---------------------------------------------------------------------------
# Scene layer drawers
# ---------------------------------------------------------------------------

def _draw_sky_and_aurora(canvas: BrailleCanvas, t: float) -> None:
    """Draw periodic twinkling stars and shimmering Act 3-4 winter aurora ribbons."""
    phase_loop = 2.0 * math.pi * (t / LOOP)

    # Subtle pastel winter aurora behind the pine during the climax & glow
    au = aurora_intensity(t)
    if au > 0.005:
        for ribbon in range(3):
            base_y = 22.0 + ribbon * 20.0
            c0 = (56, 214, 178) if ribbon == 0 else ((108, 176, 255) if ribbon == 1 else (216, 134, 226))
            c1 = (248, 224, 148)
            for px in range(2, DOT_W - 2, 2):
                wave = (
                    math.sin(px * 0.055 + phase_loop * 3.0 + ribbon * 1.9) * 8.5
                    + math.cos(px * 0.095 - phase_loop * 2.0 + ribbon * 0.8) * 4.0
                )
                cy = base_y + wave
                # Vertical curtain shimmer
                for dy in range(-8, 10, 2):
                    py = cy + dy
                    if py < 2 or py > 135:
                        continue
                    v_env = math.exp(-((dy / 6.5) ** 2))
                    shimmer = 0.65 + 0.35 * math.sin(px * 0.14 + phase_loop * 5.0 + ribbon)
                    strength = au * v_env * shimmer * 0.92
                    if strength > 0.07:
                        rgb = lerp_rgb((12, 22, 50), lerp_rgb(c0, c1, 0.30 * shimmer), min(1.0, strength))
                        canvas.dot(px, py, rgb, priority=0.4)

    # Twinkling stars (exact integer cycles per 42 s loop)
    for sx, sy, cyc, ph, base_rgb in STARS:
        tw = 0.42 + 0.58 * (0.5 + 0.5 * math.sin(phase_loop * cyc + ph))
        rgb = lerp_rgb((16, 24, 48), base_rgb, tw)
        canvas.dot(sx, sy, rgb, priority=0.8)
        if tw > 0.90 and (sx + sy) % 5 == 0:
            dim = lerp_rgb((16, 24, 48), base_rgb, 0.45)
            canvas.dot(sx - 1, sy, dim, priority=0.6)
            canvas.dot(sx + 1, sy, dim, priority=0.6)


def _draw_ground_and_horizon(canvas: BrailleCanvas, t: float, tree_glow: float) -> None:
    """Draw distant dark pine horizon and moonlit/gold-lit foreground snowdrifts."""
    # Distant moonlit forest silhouette
    for px in range(DOT_W):
        hy = HORIZON_Y[px]
        sy = int(SNOW_CREST_Y[px])
        for py in range(hy, sy):
            if (px + py) % 2 == 0:
                rgb = lerp_rgb((18, 30, 52), (34, 44, 58), tree_glow * 0.35)
                canvas.dot(px, py, rgb, priority=1.2)

    # Rolling foreground snowdrifts (catches warm golden bounce light under the tree!)
    for px in range(DOT_W):
        crest = SNOW_CREST_Y[px]
        # Warm golden pool right beneath the pine when ornaments/star are lit
        center_pool = math.exp(-((px - TREE_CX) / 42.0) ** 2) * tree_glow
        for py in range(int(crest), DOT_H):
            depth = (py - crest) / max(1.0, DOT_H - crest)
            # Soft textured snow stipple (brighter near crest, cool indigo-blue lower)
            if depth < 0.14:
                base = (168, 198, 232)
            elif (px * 3 + py * 5) % 4 != 0:
                base = lerp_rgb((124, 158, 202), (48, 72, 114), depth)
            else:
                continue
            if center_pool > 0.01:
                warm = lerp_rgb((255, 234, 152), (218, 156, 74), depth)
                rgb = lerp_rgb(base, warm, min(0.95, center_pool * (0.95 - 0.30 * depth)))
            else:
                rgb = base
            canvas.dot(px, py, rgb, priority=2.0)


def _draw_trunk_and_pine(canvas: BrailleCanvas, t: float, wave_y: float | None) -> None:
    """Draw the frost-dusted pine silhouette and bloom each evergreen tier."""
    # Warm cedar trunk (fades in with Tier 0, dissolves cleanly with Tier 0)
    b0 = tier_bloom(TIERS[0], t)
    for py in range(int(TREE_BASE_Y - 4), int(TRUNK_BOTTOM_Y)):
        half_w = 4.2 + 1.4 * ((py - TREE_BASE_Y) / 16.0)
        for px in range(int(TREE_CX - half_w), int(TREE_CX + half_w) + 1):
            dx = (px - TREE_CX) / max(1.0, half_w)
            if b0 > 0.01:
                # Warm cedar bark with subtle highlight on left
                lit = lerp_rgb((138, 86, 48), (74, 44, 26), 0.5 + 0.45 * dx)
                sil = (30, 44, 68)
                rgb = lerp_rgb(sil, lit, b0)
            else:
                rgb = (30, 44, 68)
            canvas.dot(px, py, rgb, priority=2.6)

    # Six layered evergreen tiers
    star_g = star_intensity(t)
    for tier, pts in zip(TIERS, TIER_DOTS):
        bloom = tier_bloom(tier, t)
        for px, py, edge_frac, is_frost, noise in pts:
            # Quiet frost-dusted silhouette (always visible from frame 0!)
            if bloom <= 0.005:
                if is_frost:
                    rgb = (86, 118, 156) if noise > 0.45 else (58, 84, 118)
                    canvas.dot(px, py, rgb, priority=3.0)
                elif noise > 0.42:
                    rgb = (24, 42, 66) if edge_frac > 0.45 else (18, 32, 52)
                    canvas.dot(px, py, rgb, priority=2.8)
                continue

            # Lush woven evergreen palette: deep pine interior, emerald mid-boughs,
            # moonlit teal depth, and crisp white-gold frost tips
            if is_frost:
                base_green = lerp_rgb((176, 224, 238), (242, 248, 255), noise)
            else:
                # Subtle 3D shading across the cone
                side = (px - TREE_CX) / max(1.0, tier.half_w_bot)
                if noise > 0.65:
                    base_green = (48, 162, 108)   # bright spruce emerald
                elif noise > 0.30:
                    base_green = (26, 122, 84)    # rich evergreen
                else:
                    base_green = (18, 84, 68)     # deep teal-pine shadow
                if side < -0.15:
                    base_green = add_rgb(base_green, (18, 28, 22), 0.7)

            # Warm starlight wash from above once crowning star is lit
            if star_g > 0.01:
                top_wash = math.exp(-((py - TREE_TOP_Y) / 72.0) ** 2) * star_g * 0.38
                base_green = lerp_rgb(base_green, (255, 228, 146), top_wash)

            # Golden light wave sweeping down the tree right after star ignition!
            if wave_y is not None:
                dist = abs(py - wave_y)
                if dist < 13.0:
                    w_glow = math.exp(-((dist / 6.5) ** 2))
                    base_green = lerp_rgb(base_green, (255, 242, 178), w_glow * 0.85)

            sil_rgb = (72, 104, 140) if is_frost else (22, 38, 60)
            rgb = lerp_rgb(sil_rgb, base_green, bloom)
            canvas.dot(px, py, rgb, priority=3.2 + tier.index * 0.1)


def _draw_garlands(canvas: BrailleCanvas, t: float, wave_y: float | None) -> None:
    """Draw the 5 draped warm-gold fairy-light garlands and twinkling bulbs."""
    phase_loop = 2.0 * math.pi * (t / LOOP)
    star_g = star_intensity(t)

    for g in GARLANDS:
        # Fine golden silk thread along the catenary
        steps = 44
        for s in range(steps + 1):
            u = s / steps
            vis = garland_visibility(g, u, t)
            if vis <= 0.01:
                continue
            gx, gy = garland_point(g, u)
            thread_rgb = lerp_rgb((112, 82, 36), (222, 178, 84), vis * (0.75 + 0.25 * star_g))
            canvas.dot(gx, gy, thread_rgb, priority=5.2)

        # Warm glowing fairy bulbs spaced along the catenary
        for b in range(g.bulbs):
            u = (b + 0.5) / g.bulbs
            vis = garland_visibility(g, u, t)
            if vis <= 0.01:
                continue
            bx, by = garland_point(g, u)
            # Gentle synchronized fairy chase twinkle (integer cycles per loop!)
            tw = 0.58 + 0.42 * math.sin(phase_loop * 14.0 - b * 0.9 - g.index * 1.4)
            if wave_y is not None and abs(by - wave_y) < 12.0:
                tw = 1.0
            core = lerp_rgb((248, 198, 92), (255, 252, 224), tw)
            edge = lerp_rgb((178, 114, 34), (252, 194, 78), tw)
            if vis < 0.99:
                core = lerp_rgb((40, 62, 54), core, vis)
                edge = lerp_rgb((30, 52, 48), edge, vis)
            canvas.dot(bx, by, core, priority=6.8)
            canvas.dot(bx + 1, by, edge, priority=6.4)
            canvas.dot(bx, by + 1, edge, priority=6.4)
            if tw > 0.85 and vis > 0.7:
                halo = lerp_rgb((140, 102, 42), (255, 232, 148), 0.5 * vis)
                canvas.dot(bx - 1, by, halo, priority=5.8)
                canvas.dot(bx, by - 1, halo, priority=5.8)


def _draw_ornaments(canvas: BrailleCanvas, t: float, wave_y: float | None) -> None:
    """Draw the 16 glowing jewel ornaments with pop-in halos and rhythmic twinkle."""
    phase_loop = 2.0 * math.pi * (t / LOOP)
    star_g = star_intensity(t)

    for orn in ORNAMENTS:
        vis = ornament_visibility(orn, t)
        if vis <= 0.01:
            continue

        # Pop-in radial light halo right when the spark hangs this ornament
        age = t - orn.hang_time
        if 0.0 <= age < 0.75:
            u = age / 0.75
            halo_r = 2.8 + 6.5 * u
            halo_col = lerp_rgb(orn.core_rgb, (24, 52, 58), u)
            canvas.ring(orn.x, orn.y, halo_r, halo_col, priority=7.2, samples=22)

        # Musical twinkling pulse (stronger & more lively once crowning star is lit)
        tw = 0.65 + 0.35 * math.sin(phase_loop * 14.0 + orn.twinkle_phase)
        if wave_y is not None and abs(orn.y - wave_y) < 12.0:
            tw = 1.0
        radius = (2.85 + 0.35 * tw * (0.4 + 0.6 * star_g)) * vis
        core = lerp_rgb(orn.core_rgb, (255, 255, 255), 0.45 + 0.45 * tw)
        edge = lerp_rgb((36, 64, 58), orn.edge_rgb, vis)
        canvas.disc(orn.x, orn.y, radius, core, edge, priority=8.6)
        # Tiny brass ornament cap at top
        if vis > 0.65:
            canvas.dot(orn.x, orn.y - radius - 0.6, (238, 206, 118), priority=8.4)


def _draw_crowning_star(canvas: BrailleCanvas, t: float) -> None:
    """Draw the radiant eight-pointed crowning star at the pine tip (Act 3-4)."""
    si = star_intensity(t)
    if si <= 0.005:
        return

    cx, cy = TREE_CX, 32.0
    phase_loop = 2.0 * math.pi * (t / LOOP)
    pulse = 0.88 + 0.12 * math.sin(phase_loop * 21.0)
    scale = si * pulse

    # Ignition shockwave ring (26.0..27.4 s)
    age = t - T_STAR_IGNITE
    if 0.0 <= age < 1.4:
        u = age / 1.4
        r = 4.0 + 34.0 * (u ** 0.72)
        ring_col = lerp_rgb((255, 244, 186), (18, 28, 54), u)
        canvas.ring(cx, cy, r, ring_col, priority=9.0, samples=44)

    # Soft golden bloom aura behind the 8 rays
    aura_r = 12.0 * scale
    for angle_i in range(24):
        a = 2.0 * math.pi * angle_i / 24 + t * 0.4
        for step in (0.45, 0.75, 1.0):
            rx = cx + math.cos(a) * aura_r * step
            ry = cy + math.sin(a) * aura_r * step
            col = lerp_rgb((255, 232, 132), (82, 56, 22), step)
            canvas.dot(rx, ry, col, priority=8.8)

    # Eight-pointed star rays (4 long cardinal + 4 shorter diagonal, gently shimmering)
    for k in range(8):
        angle = k * (math.pi / 4.0) + 0.05 * math.sin(phase_loop * 7.0)
        ray_len = (16.5 if k % 2 == 0 else 10.5) * scale
        steps = max(4, int(ray_len * 1.4))
        for s in range(1, steps + 1):
            u = s / steps
            px = cx + math.cos(angle) * ray_len * u
            py = cy + math.sin(angle) * ray_len * u
            col = lerp_rgb((255, 255, 244), (255, 198, 72), u ** 0.85)
            canvas.dot(px, py, col, priority=11.0 - u)
            if u < 0.45 and k % 2 == 0:
                # Slight thickness near the star core
                nx = -math.sin(angle) * 0.85
                ny = math.cos(angle) * 0.85
                canvas.dot(px + nx, py + ny, col, priority=10.4)
                canvas.dot(px - nx, py - ny, col, priority=10.4)

    # Bright incandescent white-gold star core
    canvas.disc(cx, cy, 3.2 * scale, (255, 255, 255), (255, 226, 118), priority=12.0)


def _draw_spark(canvas: BrailleCanvas, t: float) -> None:
    """Draw the golden Star-Builder spark and its luminous comet trail."""
    sx, sy, sb = spark_state(t)
    if sb <= 0.01:
        return

    # 16-sample trailing comet arc evaluated backwards in time modulo LOOP!
    # Using (t - dt) % LOOP ensures the trail at frame 0 seamlessly matches frame 839!
    for k in range(20, 0, -1):
        dt = k * 0.030
        tx, ty, tb = spark_state((t - dt) % LOOP)
        if tb <= 0.01:
            continue
        fade = ((1.0 - k / 21.0) ** 1.25) * min(sb, tb)
        col = lerp_rgb((255, 250, 198), (246, 148, 42), k / 20.0)
        col = lerp_rgb((24, 34, 56), col, fade)
        canvas.dot(tx, ty, col, priority=9.6 + fade)
        if k < 8:
            canvas.dot(tx + 0.7, ty + 0.7, col, priority=9.4 + fade)
        # Tiny shimmering ember flecks drifting off the comet tail
        if k % 3 == 0 and fade > 0.25:
            jx = math.sin(k * 2.7 + t * 9.0) * 2.1
            jy = math.cos(k * 1.9 - t * 7.0) * 1.8
            canvas.dot(tx + jx, ty + jy, col, priority=9.2)

    # Bright glowing spark head with crisp 4-point cross glint
    head_r = 2.4 * clamp(sb, 0.3, 1.35)
    canvas.disc(sx, sy, head_r, (255, 255, 248), (255, 204, 78), priority=12.5)
    glint = lerp_rgb((255, 224, 118), (255, 255, 242), clamp(sb))
    for d in (3.2, 4.5):
        if sb > 0.55:
            canvas.dot(sx + d, sy, glint, priority=11.8)
            canvas.dot(sx - d, sy, glint, priority=11.8)
            canvas.dot(sx, sy + d, glint, priority=11.8)
            canvas.dot(sx, sy - d, glint, priority=11.8)


def _draw_snow_and_flurry(canvas: BrailleCanvas, t: float, tree_glow: float) -> None:
    """Draw periodic winter snowfall and the Act 4 swirling golden handoff flurry."""
    u_loop = t / LOOP
    phase_loop = 2.0 * math.pi * u_loop

    # Gentle periodic winter snow (exact integer wraps per 42 s -> zero seam jump!)
    for x0, y0, wraps, sway_amp, sway_cyc, ph, br in SNOWFLAKES:
        py = (y0 + u_loop * wraps * DOT_H) % DOT_H
        px = (x0 + math.sin(phase_loop * sway_cyc + ph) * sway_amp) % DOT_W
        # Snowflakes near the lit tree catch warm golden light
        near_tree = math.exp(-(((px - TREE_CX) / 48.0) ** 2 + ((py - 110.0) / 72.0) ** 2))
        cool = lerp_rgb((72, 98, 138), (218, 234, 255), br)
        warm = (255, 236, 168)
        rgb = lerp_rgb(cool, warm, near_tree * tree_glow * 0.78)
        canvas.dot(px, py, rgb, priority=10.0)

    # Swirling golden snow flurry (37.5..41.5 s) that softly resets the pine
    fp = flurry_progress(t)
    if fp > 0.005:
        u_flurry = clamp((t - 37.5) / 4.0)
        for base_a, rad, base_y, spd, br in FLURRY_PARTICLES:
            a = base_a + u_flurry * spd * 2.0 * math.pi
            px = TREE_CX + math.cos(a) * rad * (0.75 + 0.35 * fp)
            py = base_y - u_flurry * 42.0 + math.sin(a * 1.5) * 8.0
            if 0 <= px < DOT_W and 0 <= py < DOT_H:
                col = lerp_rgb((148, 186, 238), (255, 232, 144), 0.45 + 0.55 * br)
                col = lerp_rgb((24, 38, 66), col, fp * br)
                canvas.dot(px, py, col, priority=11.2)


def render_frame(frame_index: int) -> bytes:
    """Render one frame (0..FRAMES-1) to Lab Player's 5-byte cell binary buffer."""
    t = (frame_index % FRAMES) / FPS
    canvas = BrailleCanvas()

    # Overall tree warmth for snowdrift reflection and snowflake tinting.
    # Mathematically exact 0.0 at t=0.0 and t=42.0!
    lit_orn = sum(ornament_visibility(o, t) for o in ORNAMENTS) / len(ORNAMENTS)
    tree_glow = clamp(0.45 * lit_orn + 0.70 * star_intensity(t)) * dissolve_factor(t)
    wave_y = light_wave_y(t)

    _draw_sky_and_aurora(canvas, t)
    _draw_ground_and_horizon(canvas, t, tree_glow)
    _draw_trunk_and_pine(canvas, t, wave_y)
    _draw_garlands(canvas, t, wave_y)
    _draw_ornaments(canvas, t, wave_y)
    _draw_crowning_star(canvas, t)
    _draw_spark(canvas, t)
    _draw_snow_and_flurry(canvas, t, tree_glow)

    return canvas.pack_frame()


def _ansi_preview(frame_index: int) -> str:
    raw = render_frame(frame_index)
    lines: list[str] = []
    for r in range(ROWS):
        row_chars: list[str] = []
        for c in range(COLS):
            idx = (r * COLS + c) * 5
            cp, cr, cg, cb = struct.unpack_from("<HBBB", raw, idx)
            row_chars.append(f"\x1b[38;2;{cr};{cg};{cb}m{chr(cp)}")
        lines.append("".join(row_chars) + "\x1b[0m")
    return "\n".join(lines)


if __name__ == "__main__":
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 650
    print(_ansi_preview(idx))
