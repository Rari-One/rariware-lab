"""Vertical renderer for Sky Lantern: a paper lantern rising into a starry night.

    python sky_lantern.py 240        # preview frame 240 (of 720) in a UTF-8 terminal
    python sky_lantern.py 675        # preview the hand-off (star above, new flame below)

Standard library only. Draws onto a 60 x 53 character grid (120 x 212 Braille
dots), composed for 9:16 Reels and Shorts. Models thermal buoyancy ascent,
perspective scaling, warm lantern light scattering through drifting mist, and
score-timed embers cooling along a Planckian blackbody color ramp.
"""
import argparse
import math
import sys

import score

W, H = 60, 53               # 540 x 954 px; exports at exact 2x to 1080 x 1908
PW, PH = W * 2, H * 4       # 120 x 212 Braille sub-pixel canvas
BACKGROUND = (8, 10, 22)    # #080a16 midnight indigo backdrop

CX = 60.0
LAUNCH_Y = 152.0            # starting altitude just above the courtyard eaves
CANOPY_Y = 18.0             # top starry canopy where the lantern becomes a star

# Unicode Braille dot bit masks indexed by [dy][dx] within a 2 x 4 cell.
BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

# 4x4 Bayer threshold matrix normalized to [0, 1) for ordered dithering.
BAYER4 = (
    (0 / 16,  8 / 16,  2 / 16, 10 / 16),
    (12 / 16, 4 / 16, 14 / 16,  6 / 16),
    (3 / 16, 11 / 16,  1 / 16,  9 / 16),
    (15 / 16, 7 / 16, 13 / 16,  5 / 16),
)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def mix_rgb(a, b, t):
    t = clamp(t)
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def hash01(x, y, s=0):
    """Deterministic spatial hash in [0, 1) using FNV-1a mixing."""
    h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65536.0


def blackbody_rgb(cool_u):
    """Approximate Planckian blackbody cooling ramp for an ember (0=hot -> 1=ash).

    Moves from incandescent white-gold (~3600 K) through saffron (~2400 K),
    tangerine (~1800 K), deep crimson (~1100 K) to dim charcoal ash.
    """
    stops = [
        (0.00, (255, 250, 224)),
        (0.22, (255, 214, 102)),
        (0.50, (242, 128, 42)),
        (0.78, (158, 42, 24)),
        (1.00, (44, 24, 34)),
    ]
    u = clamp(cool_u)
    for i in range(len(stops) - 1):
        u0, c0 = stops[i]
        u1, c1 = stops[i + 1]
        if u <= u1:
            return mix_rgb(c0, c1, (u - u0) / max(1e-6, u1 - u0))
    return stops[-1][1]


def lantern_profile(v):
    """Normalized half-width of a paper sky lantern for v in [-1 (top), +1 (mouth)]."""
    if v < -1.0 or v > 1.0:
        return 0.0
    if v < -0.55:
        # Rounded dome crown.
        u = (v + 1.0) / 0.45
        return 0.96 * math.sqrt(max(0.0, 1.0 - (1.0 - u) ** 2))
    # Gentle taper from wide upper shoulder down to the bamboo burner ring.
    u = (v + 0.55) / 1.55
    return 0.96 * (1.0 - 0.34 * (u ** 1.35))


class Canvas:
    """60 x 53 Braille-dot canvas with per-cell priority so glowing lanterns stay crisp."""

    def __init__(self):
        n = W * H
        self.mask = bytearray(n)
        self.pri = bytearray(n)
        self.cr = bytearray(n)
        self.cg = bytearray(n)
        self.cb = bytearray(n)
        self.solid = bytearray(n)

    def plot(self, px, py, rgb, pri=10, solid_ok=False):
        if px < 0 or px >= PW or py < 0 or py >= PH:
            return
        cx = px >> 1
        cy = py >> 2
        idx = cy * W + cx
        self.mask[idx] |= BRAILLE_BITS[py & 3][px & 1]
        if pri >= self.pri[idx]:
            self.pri[idx] = pri
            self.cr[idx] = rgb[0]
            self.cg[idx] = rgb[1]
            self.cb[idx] = rgb[2]
            if solid_ok:
                self.solid[idx] = 1

    def to_bytes(self):
        """Pack the frame into Lab Player's row-major 5-byte cell format."""
        out = bytearray(W * H * 5)
        mask = self.mask
        cr = self.cr
        cg = self.cg
        cb = self.cb
        solid = self.solid
        pos = 0
        for idx in range(W * H):
            m = mask[idx]
            if m == 0:
                ch = 0x20
                r, g, b = 255, 255, 255
            elif m == 0xFF and solid[idx]:
                ch = 0x2588
                r, g, b = cr[idx], cg[idx], cb[idx]
            else:
                ch = 0x2800 + m
                r, g, b = cr[idx], cg[idx], cb[idx]
            out[pos] = ch & 0xFF
            out[pos + 1] = ch >> 8
            out[pos + 2] = r
            out[pos + 3] = g
            out[pos + 4] = b
            pos += 5
        return bytes(out)


def draw_sky(canvas, t):
    """Dithered twilight-to-midnight gradient, twinkling stars and distant lanterns."""
    phase = math.tau * (t / score.LOOP)

    # Vertical night-sky gradient (stronger dither density toward the warm horizon).
    for py in range(0, PH, 2):
        yn = py / PH
        if yn < 0.45:
            density = 0.06 + 0.14 * (yn / 0.45)
            col = mix_rgb((16, 20, 44), (24, 34, 68), yn / 0.45)
        elif yn < 0.80:
            u = (yn - 0.45) / 0.35
            density = 0.20 + 0.22 * u
            col = mix_rgb((24, 34, 68), (52, 40, 62), u)
        else:
            u = (yn - 0.80) / 0.20
            density = 0.42 + 0.18 * u
            col = mix_rgb((52, 40, 62), (76, 46, 38), u)
        for px in range(0, PW, 2):
            if density > BAYER4[py & 3][px & 3]:
                canvas.plot(px, py, col, pri=1)

    # 44 twinkling stars in the upper canopy (periodic over the 24 s loop).
    for i in range(44):
        sx = int(3 + hash01(i, 1, 13) * (PW - 6))
        sy = int(3 + hash01(i, 2, 13) * 112)
        freq = 1 + (i % 3)
        p0 = hash01(i, 3, 13) * math.tau
        tw = 0.40 + 0.60 * math.sin(phase * freq + p0)
        if tw > 0.28:
            base = (210, 224, 255) if (i % 4) else (255, 236, 186)
            col = mix_rgb((46, 56, 88), base, tw)
            canvas.plot(sx, sy, col, pri=4)

    # 7 distant festival lanterns drifting softly far away in the background.
    for i in range(7):
        bx = 12.0 + hash01(i, 1, 37) * (PW - 24.0)
        by = 20.0 + hash01(i, 2, 37) * 78.0
        p0 = hash01(i, 3, 37) * math.tau
        lx = int(round(bx + 5.5 * math.sin(phase + p0)))
        ly = int(round(by + 3.0 * math.cos(phase + p0 * 1.4)))
        glow = 0.72 + 0.28 * math.sin(phase * 3.0 + p0)
        col = mix_rgb((178, 92, 32), (255, 206, 108), glow)
        canvas.plot(lx, ly, col, pri=6)
        canvas.plot(lx, ly - 1, mix_rgb((120, 52, 22), col, 0.7), pri=5)


def draw_mist(canvas, t, hero_x, hero_y, hero_scale):
    """Two drifting silver-blue mist ribbons that catch warm light from the rising lantern."""
    phase = math.tau * (t / score.LOOP)
    layers = [
        (82.0,  11.0,  1.0, (58, 74, 114)),
        (120.0, 13.0, -1.0, (66, 76, 108)),
    ]
    for cy_band, half_h, direction, base_col in layers:
        y0 = max(0, int(cy_band - half_h))
        y1 = min(PH, int(cy_band + half_h))
        for py in range(y0, y1):
            vn = (py - cy_band) / half_h
            v_env = max(0.0, 1.0 - vn * vn)
            for px in range(0, PW):
                # Periodic horizontal wave so mist wraps with zero seam.
                ang = (px / PW) * math.tau * 2.0 - direction * phase
                wave = 0.50 + 0.30 * math.sin(ang) + 0.20 * math.cos(ang * 2.0 + 1.1)
                dens = v_env * wave * 0.44
                if dens > BAYER4[py & 3][px & 3]:
                    # Warm orange-gold scattering where the hero lantern passes near the mist.
                    dx = px - hero_x
                    dy = py - hero_y
                    r_light = 28.0 * (0.45 + 0.55 * hero_scale)
                    warm = math.exp(-(dx * dx + dy * dy) / (r_light * r_light))
                    col = mix_rgb(base_col, (238, 152, 72), clamp(warm * 0.85))
                    canvas.plot(px, py, col, pri=8)


def draw_courtyard(canvas, t, ignite_glow):
    """Silhouetted courtyard eaves and pine ridge anchored in the bottom 20% margin."""
    # Distant pine silhouette ridge across y = 178..211.
    for px in range(PW):
        ridge = 186.0 + 5.0 * math.sin(px * 0.08) + 3.0 * math.sin(px * 0.27 + 1.0)
        # Pine spires along the ridge.
        spire = 5.5 * max(0.0, math.sin(px * 0.65) ** 3)
        top_y = int(ridge - spire)
        for py in range(top_y, PH):
            col = (14, 16, 28) if py < 198 else (10, 11, 20)
            canvas.plot(px, py, col, pri=12, solid_ok=True)

    # Swept courtyard pavilion eaves on left (x=0..34) and right (x=86..119).
    for px in range(PW):
        if px <= 34:
            u = px / 34.0
            eave_y = 182.0 + 8.0 * u - 5.5 * (u ** 3)
        elif px >= 85:
            u = (119 - px) / 34.0
            eave_y = 182.0 + 8.0 * u - 5.5 * (u ** 3)
        else:
            continue
        ey = int(eave_y)
        # Subtle warm rim highlight on the roofline catching the lantern light.
        rim_col = mix_rgb((46, 38, 52), (168, 108, 56), 0.35 + 0.45 * ignite_glow)
        canvas.plot(px, ey, rim_col, pri=16)
        for py in range(ey + 1, PH):
            canvas.plot(px, py, (12, 10, 18), pri=15, solid_ok=True)

    # Warm courtyard brazier glow at the release point (center-bottom).
    brazier_pulse = 0.65 + 0.20 * math.sin(math.tau * 5.0 * t / score.LOOP) + 0.15 * ignite_glow
    for py in range(186, 206):
        for px in range(46, 74):
            d2 = ((px - CX) / 10.0) ** 2 + ((py - 196.0) / 7.0) ** 2
            g = math.exp(-d2 * 1.4) * brazier_pulse * 0.65
            if g > BAYER4[py & 3][px & 3]:
                col = mix_rgb((116, 52, 24), (248, 182, 86), clamp(g * 1.5))
                canvas.plot(px, py, col, pri=16)


def draw_lantern(canvas, cx, cy, scale, flame, opacity=1.0):
    """Draw a warm illuminated paper sky lantern with subsurface glow and bamboo ribs."""
    if opacity <= 0.02:
        return
    half_h = 18.0 * scale
    half_w = 14.5 * scale

    # Tiny high-altitude lantern becomes a luminous golden star.
    if half_h < 3.6:
        ix, iy = int(round(cx)), int(round(cy))
        core = mix_rgb((248, 174, 72), (255, 248, 214), flame * opacity)
        halo = mix_rgb(BACKGROUND, (232, 138, 52), 0.55 * opacity)
        canvas.plot(ix, iy, core, pri=26)
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.plot(ix + ox, iy + oy, halo, pri=22)
        return

    # 1. Soft atmospheric glow halo around the lantern.
    halo_r = half_h * 2.1
    x0 = max(0, int(cx - halo_r))
    x1 = min(PW, int(cx + halo_r) + 1)
    y0 = max(0, int(cy - halo_r))
    y1 = min(PH, int(cy + halo_r) + 1)
    for py in range(y0, y1):
        dy = (py - cy) / halo_r
        for px in range(x0, x1):
            dx = (px - cx) / halo_r
            d2 = dx * dx + dy * dy
            if d2 > 1.0:
                continue
            g = math.exp(-d2 * 3.8) * 0.48 * flame * opacity
            if g > BAYER4[py & 3][px & 3]:
                col = mix_rgb((78, 34, 24), (242, 148, 56), clamp(g * 2.2))
                canvas.plot(px, py, col, pri=14)

    # 2. Paper envelope with internal flame subsurface gradient and bamboo ribs.
    lx0 = max(0, int(cx - half_w) - 1)
    lx1 = min(PW, int(cx + half_w) + 2)
    ly0 = max(0, int(cy - half_h) - 1)
    ly1 = min(PH, int(cy + half_h) + 2)
    for py in range(ly0, ly1):
        v = (py - cy) / half_h          # -1 at crown, +1 at open burner mouth
        w_at_v = lantern_profile(v) * half_w
        if w_at_v <= 0.3:
            continue
        for px in range(lx0, lx1):
            dx = px - cx
            ax = abs(dx)
            if ax > w_at_v:
                continue
            u = ax / max(0.5, w_at_v)   # 0 at center rib, 1 at side silhouette

            # Distance to the warm burner flame at (0, +0.62) inside the lantern.
            fx = dx / max(1.0, half_w)
            fy = (v - 0.58)
            dist_flame = math.sqrt(fx * fx + fy * fy * 0.85)

            # Subsurface illumination: brightest near the flame, deeper vermilion at crown/edges.
            heat = clamp(1.12 - dist_flame * 0.72 - u * 0.24) * (0.85 + 0.15 * flame)

            # Delicate vertical paper seam ribs at u ~ 0.48 and outer edge u > 0.88.
            rib = 0.0
            if abs(u - 0.48) < 0.08 or u > 0.88:
                rib = 0.22
            heat = clamp(heat - rib)

            # Color ramp: dark vermilion -> rich tangerine -> saffron -> incandescent ivory-gold.
            if heat < 0.35:
                col = mix_rgb((118, 28, 16), (218, 78, 24), heat / 0.35)
            elif heat < 0.70:
                col = mix_rgb((218, 78, 24), (255, 182, 58), (heat - 0.35) / 0.35)
            else:
                col = mix_rgb((255, 182, 58), (255, 248, 212), (heat - 0.70) / 0.30)

            col = mix_rgb((36, 18, 22), col, opacity)
            canvas.plot(px, py, col, pri=22, solid_ok=True)

    # 3. Dark bamboo burner ring + bright inner candle flame at the bottom mouth.
    mouth_y = int(round(cy + half_h))
    mouth_w = int(round(lantern_profile(0.98) * half_w))
    for px in range(int(cx - mouth_w), int(cx + mouth_w) + 1):
        canvas.plot(px, mouth_y, mix_rgb((30, 18, 16), (92, 48, 24), opacity), pri=24)
    flame_y = int(round(cy + half_h * 0.78))
    flame_col = mix_rgb((255, 200, 96), (255, 254, 236), flame)
    flame_col = mix_rgb((40, 20, 20), flame_col, opacity)
    for ox, oy in ((0, 0), (-1, 0), (1, 0), (0, -1)):
        canvas.plot(int(round(cx)) + ox, flame_y + oy, flame_col, pri=26)


def draw_sparks(canvas, t, sparks):
    """Draw score-timed glowing embers shedding from the burner and cooling to ash."""
    for s in sparks:
        # Wrap elapsed time across the 24 s loop seam so late sparks finish cooling cleanly.
        dt = (t - s.time) % score.LOOP
        if dt > s.life:
            continue
        # Release point matches the lantern's burner mouth at time s.time.
        sway0, alt0, scale0, _ = score.lantern_state(s.time)
        x0 = CX + sway0
        y0 = LAUNCH_Y + (CANOPY_Y - LAUNCH_Y) * alt0 + 18.0 * scale0

        # Spark drifts sideways on the breeze and settles slowly under gravity.
        sx = x0 + s.drift_x * dt + 1.8 * math.sin(dt * 4.5 + s.midi)
        sy = y0 + 7.5 * dt + 2.8 * dt * dt
        cool_u = dt / s.life
        col = blackbody_rgb(cool_u)
        ix, iy = int(round(sx)), int(round(sy))
        canvas.plot(ix, iy, col, pri=27)

        # Freshly detached spark flares brightly on the exact beat of its note.
        if dt < 0.16:
            halo = mix_rgb(col, (255, 252, 232), 1.0 - dt / 0.16)
            canvas.plot(ix - 1, iy, halo, pri=26)
            canvas.plot(ix + 1, iy, halo, pri=26)
            canvas.plot(ix, iy - 1, halo, pri=26)


def render_frame(frame_index, sparks=None):
    """Render one frame (0..FRAMES-1) and return its Canvas."""
    if sparks is None:
        sparks = score.compose()
    t = frame_index / score.FPS
    canvas = Canvas()

    sway, alt, scale, flame = score.lantern_state(t)
    hero_x = CX + sway
    hero_y = LAUNCH_Y + (CANOPY_Y - LAUNCH_Y) * alt
    ignite = score.next_lantern_glow(t)

    draw_sky(canvas, t)
    draw_mist(canvas, t, hero_x, hero_y, scale)
    draw_courtyard(canvas, t, ignite)

    # Next lantern igniting softly at the courtyard eaves during bar 8 (21.0 -> 24.0 s).
    if ignite > 0.0:
        draw_lantern(canvas, CX, LAUNCH_Y, 1.0, 0.72 * ignite, opacity=ignite)

    # Hero rising lantern dissolves gently into the starry canopy at the loop seam.
    hero_opacity = 1.0 - score.smoothstep((t - 23.0) / 0.95)
    draw_lantern(canvas, hero_x, hero_y, scale, flame, opacity=hero_opacity)
    draw_sparks(canvas, t, sparks)
    return canvas


def cells(canvas):
    return canvas.to_bytes()


def preview_ansi(canvas):
    """Format a frame with 24-bit ANSI color for a UTF-8 terminal."""
    bg = f"\x1b[48;2;{BACKGROUND[0]};{BACKGROUND[1]};{BACKGROUND[2]}m"
    lines = []
    for y in range(H):
        row = [bg]
        for x in range(W):
            idx = y * W + x
            m = canvas.mask[idx]
            if m == 0:
                row.append(" ")
            else:
                ch = "█" if (m == 0xFF and canvas.solid[idx]) else chr(0x2800 + m)
                row.append(f"\x1b[38;2;{canvas.cr[idx]};{canvas.cg[idx]};{canvas.cb[idx]}m{ch}")
        row.append("\x1b[0m")
        lines.append("".join(row))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Preview one frame of Sky Lantern in a terminal.")
    parser.add_argument("frame", nargs="?", type=int, default=240, help="Frame index (0..719)")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    args = parser.parse_args()
    frame_idx = max(0, min(score.FRAMES - 1, args.frame))
    canvas = render_frame(frame_idx, score.compose(args.seed))
    sys.stdout.write(preview_ansi(canvas) + "\n")


if __name__ == "__main__":
    main()
