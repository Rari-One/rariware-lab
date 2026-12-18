"""Vertical renderer for Glass & Grain: a flipping brass-and-glass hourglass.

    python glass_and_grain.py 240       # preview frame 240 (of 720) in a UTF-8 terminal
    python glass_and_grain.py 665       # preview the mid-flip frame

Standard library only. Draws onto a 60 x 53 character grid (120 x 212 Braille
dots), centered in the 9:16 phone safe zone. Uses inverse 2D rigid-body rotation
for the 180-degree turn, exact volume-conserving sand levels with angle-of-repose
cones, Bayer ordered dithering, and score-timed falling mineral grains.
"""
import argparse
import math
import struct
import sys

import score

W, H = 60, 53               # 540 x 954 px; exports at exact 2x to 1080 x 1908
PW, PH = W * 2, H * 4       # 120 x 212 Braille sub-pixel canvas
BACKGROUND = (10, 9, 14)    # #0a090e obsidian backdrop

# Center of the hourglass waist in Braille-dot coordinates.
# Vertically centered in the phone safe zone (top 12% = y<26, bottom 20% = y>169).
CX, CY = 60.0, 96.0
BULB_H = 44.0               # half-height of the glass bulbs (neck to brass cap)
CAP_OUTER = 50.5            # outer edge of the top/bottom brass plates
PILLAR_X = 25.0             # x-offset of the two vertical brass pillars
SAND_FILL_CAP = 0.80        # full sand occupies 80% of one bulb's interior volume
REPOSE_SLOPE = 0.62         # tan(~32 deg), the angle of repose for dry quartz sand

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


def bulb_radius(u):
    """Inner glass radius in Braille dots at distance u in [0, BULB_H] from the waist."""
    if u < 0.0:
        u = -u
    if u > BULB_H:
        return 0.0
    s = u / BULB_H
    return 2.4 + 18.6 * (1.0 - math.exp(-5.4 * s * s)) * (1.0 - 0.13 * (s ** 4))


# Precompute cumulative 3D volume of revolution V(u) = integral_0^u r(v)^2 dv
# so upper and lower sand levels conserve volume accurately.
_VOL_STEPS = 220
_VOL_CUM = [0.0] * (_VOL_STEPS + 1)
for _i in range(1, _VOL_STEPS + 1):
    _u = (_i - 0.5) * BULB_H / _VOL_STEPS
    _r = bulb_radius(_u)
    _VOL_CUM[_i] = _VOL_CUM[_i - 1] + (_r * _r) * (BULB_H / _VOL_STEPS)
BULB_VOLUME = _VOL_CUM[-1]
MAX_SAND_VOL = BULB_VOLUME * SAND_FILL_CAP


def volume_up_to(u):
    """3D bulb volume from the waist (0) to distance u."""
    if u <= 0.0:
        return 0.0
    if u >= BULB_H:
        return BULB_VOLUME
    pos = u / BULB_H * _VOL_STEPS
    i = int(pos)
    f = pos - i
    return _VOL_CUM[i] + f * (_VOL_CUM[i + 1] - _VOL_CUM[i])


def height_for_upper_volume(target_vol):
    """Find u in [0, BULB_H] such that volume_up_to(u) == target_vol."""
    if target_vol <= 0.0:
        return 0.0
    if target_vol >= BULB_VOLUME:
        return BULB_H
    lo, hi = 0.0, BULB_H
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        if volume_up_to(mid) < target_vol:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def lower_dune_volume(u_apex):
    """3D volume of a sand cone with apex at u_apex and slope REPOSE_SLOPE inside the bulb."""
    if u_apex >= BULB_H:
        return 0.0
    vol = 0.0
    steps = 44
    du = (BULB_H - u_apex) / steps
    for i in range(steps):
        u = u_apex + (i + 0.5) * du
        r_glass = bulb_radius(u)
        r_cone = (u - u_apex) / REPOSE_SLOPE
        r = r_cone if r_cone < r_glass else r_glass
        vol += r * r * du
    return vol


def apex_for_lower_volume(target_vol):
    """Solve for the lower dune's apex distance u_apex from the waist."""
    if target_vol <= 0.0:
        return BULB_H
    lo, hi = 4.0, BULB_H
    for _ in range(15):
        mid = 0.5 * (lo + hi)
        if lower_dune_volume(mid) > target_vol:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# Precompute the full upper-bulb sand height (used at t = 0 and at flip end).
FULL_UPPER_U = height_for_upper_volume(MAX_SAND_VOL)


class Canvas:
    """60 x 53 Braille-dot canvas with per-cell priority so bright details stay crisp."""

    def __init__(self):
        n = W * H
        self.mask = bytearray(n)
        self.pri = bytearray(n)
        self.cr = bytearray(n)
        self.cg = bytearray(n)
        self.cb = bytearray(n)
        self.solid = bytearray(n)  # 1 if full cell should render as solid block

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
                ch = 0x2588  # full block for rich, solid brass and sand cores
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


def draw_backdrop(canvas, t):
    """Warm obsidian lamp-glow vignette and periodic drifting dust motes."""
    phase = math.tau * (t / score.LOOP)

    # Subtle warm radial aura centered behind the hourglass.
    for py in range(0, PH, 2):
        dy = (py - CY) / 72.0
        for px in range(0, PW, 2):
            dx = (px - CX) / 56.0
            d2 = dx * dx + dy * dy
            if d2 > 1.35:
                continue
            glow = math.exp(-d2 * 2.4) * (0.28 + 0.04 * math.sin(phase * 2.0))
            if glow > BAYER4[py & 3][px & 3]:
                col = mix_rgb((28, 22, 34), (84, 58, 32), clamp(glow * 2.4))
                canvas.plot(px, py, col, pri=1)

    # 24 dust motes drifting in closed periodic orbits so the loop has no seam.
    for i in range(24):
        bx = 8.0 + hash01(i, 1, 7) * (PW - 16.0)
        by = 12.0 + hash01(i, 2, 7) * (PH - 24.0)
        # Keep dust mostly outside the hourglass silhouette.
        if abs(bx - CX) < 26.0 and abs(by - CY) < 52.0:
            bx = 10.0 + (i % 2) * (PW - 20.0) + (hash01(i, 3, 7) - 0.5) * 14.0
        fx = 1 + (i % 2)
        fy = 1 + ((i + 1) % 2)
        p0 = hash01(i, 4, 7) * math.tau
        px = int(round(bx + 4.5 * math.sin(phase * fx + p0)))
        py = int(round(by + 6.0 * math.cos(phase * fy + p0 * 1.3)))
        twinkle = 0.45 + 0.55 * math.sin(phase * (2 + (i % 3)) + p0)
        if twinkle > 0.35:
            col = mix_rgb((70, 56, 42), (218, 178, 108), twinkle)
            canvas.plot(px, py, col, pri=3)


def brass_color(lx, ly, edge_boost=0.0):
    """Metallic shading for the antique brass caps and side pillars."""
    # Simulated warm key light from upper-left, soft amber bounce from right.
    spec = math.exp(-((lx + 9.0) / 11.0) ** 2)
    rim = math.exp(-((lx - 18.0) / 8.0) ** 2) * 0.45
    shade = clamp(0.28 + 0.58 * spec + rim + edge_boost)
    dark = (68, 44, 20)
    mid = (176, 128, 54)
    hi = (252, 224, 146)
    if shade < 0.55:
        return mix_rgb(dark, mid, shade / 0.55)
    return mix_rgb(mid, hi, (shade - 0.55) / 0.45)


def sand_color(lx, ly, slope_light, seed_val):
    """Granular warm quartz shading: sunlit gold on the left, deep amber in shadow."""
    grain_jitter = (seed_val - 0.5) * 0.22
    lit = clamp(0.45 - lx * 0.018 + slope_light * 0.35 + grain_jitter)
    shadow = (128, 72, 26)
    ochre = (218, 152, 62)
    sunlit = (255, 222, 134)
    if lit < 0.55:
        return mix_rgb(shadow, ochre, lit / 0.55)
    return mix_rgb(ochre, sunlit, (lit - 0.55) / 0.45)


def draw_hourglass(canvas, t, grains):
    """Render the brass frame, blown-glass bulbs, sand volumes, stream and grains."""
    theta = score.flip_angle(t)
    ct = math.cos(theta)
    st = math.sin(theta)
    frac = score.sand_fraction(t)
    rate = score.flow_rate(t)

    # Flip progress in [0, 1] during the 180-degree rotation.
    if t <= score.FLIP_START:
        flip_u = 0.0
    elif t >= score.FLIP_END:
        flip_u = 1.0
    else:
        flip_u = score.smoothstep((t - score.FLIP_START) / (score.FLIP_END - score.FLIP_START))

    # Precompute upper and lower sand surfaces for this frame.
    u_upper = height_for_upper_volume(MAX_SAND_VOL * (1.0 - frac))
    u_lower_apex = apex_for_lower_volume(MAX_SAND_VOL * frac)
    funnel_depth = 6.5 * math.sin(math.pi * clamp(frac * 1.08))

    # Bounding box in screen space that covers the rotating hourglass.
    pad = 58
    x0 = max(0, int(CX - pad))
    x1 = min(PW, int(CX + pad))
    y0 = max(0, int(CY - pad))
    y1 = min(PH, int(CY + pad))

    for py in range(y0, y1):
        dy = py - CY
        for px in range(x0, x1):
            dx = px - CX
            # Inverse rigid-body rotation: screen (px, py) -> hourglass local (lx, ly).
            lx = dx * ct + dy * st
            ly = -dx * st + dy * ct
            ax = abs(lx)
            ay = abs(ly)

            if ax > 30.0 or ay > 53.0:
                continue

            # 1. Brass caps and ornamental finials at top and bottom.
            if BULB_H <= ay <= CAP_OUTER and ax <= 28.5:
                bevel = 0.22 if (ay < BULB_H + 1.8 or ay > CAP_OUTER - 1.6) else 0.0
                # Stepped molding profile on the cap edges.
                max_w = 28.5 if (BULB_H + 1.5 <= ay <= CAP_OUTER - 1.5) else 25.5
                if ax <= max_w:
                    canvas.plot(px, py, brass_color(dx, dy, bevel), pri=18, solid_ok=True)
                    continue
            if CAP_OUTER < ay <= 52.4 and ax <= 10.0:
                # Subtle central brass finial knob.
                if (ax / 10.0) ** 2 + ((ay - CAP_OUTER) / 2.2) ** 2 <= 1.0:
                    canvas.plot(px, py, brass_color(dx, dy, 0.25), pri=18, solid_ok=True)
                    continue

            # 2. Slender vertical brass side pillars + waist/end collars.
            if ay < BULB_H:
                if abs(ax - PILLAR_X) <= 1.35:
                    collar = 0.25 if (ay < 2.2 or ay > BULB_H - 2.5) else 0.0
                    local_lx = (ax - PILLAR_X) * 6.0
                    canvas.plot(px, py, brass_color(local_lx - 4.0, dy, collar), pri=16, solid_ok=True)
                    continue
                if (ay < 2.0 or ay > BULB_H - 2.2) and abs(ax - PILLAR_X) <= 2.3:
                    canvas.plot(px, py, brass_color(dx * 0.3, dy, 0.28), pri=16, solid_ok=True)
                    continue

            # 3. Blown-glass bulbs and interior sand.
            if ay <= BULB_H:
                r_in = bulb_radius(ay)
                r_out = r_in + 1.85

                # Glass wall (outer rim with cool specular highlight on left, warm bounce on right).
                if r_in < ax <= r_out:
                    if dx < 0:
                        # Cool blown-glass specular highlight anchored to the room's upper-left lamp.
                        glint = clamp(1.0 - abs(ay - 22.0) / 24.0)
                        col = mix_rgb((118, 138, 168), (225, 240, 255), 0.35 + 0.55 * glint)
                        canvas.plot(px, py, col, pri=20)
                    else:
                        # Warm internal amber reflection on the right glass wall.
                        col = mix_rgb((110, 96, 114), (210, 170, 128), 0.45)
                        canvas.plot(px, py, col, pri=19)
                    continue

                if ax <= r_in:
                    # Subtle internal glass sheen crescent on the left curve.
                    if dx < 0 and (r_in - 4.4) <= ax <= (r_in - 2.2) and 10.0 <= ay <= 34.0:
                        if BAYER4[py & 3][px & 3] < 0.35:
                            canvas.plot(px, py, (170, 194, 224), pri=6)

                    # Sand volume inside the bulbs.
                    in_sand = False
                    slope_light = 0.0

                    if flip_u == 0.0:
                        # Normal pouring state: upper bulb drains, lower bulb builds a dune.
                        if ly < 0.0 and frac < 0.999:
                            # Inverted funnel carved at angle of repose in upper sand.
                            funnel_r = max(2.5, u_upper * 0.55)
                            dip = funnel_depth * max(0.0, 1.0 - ax / funnel_r)
                            top_u = max(0.0, u_upper - dip)
                            if ay <= top_u:
                                in_sand = True
                                slope_light = 0.35 if abs(ay - top_u) < 2.2 else 0.0
                        elif ly > 0.0 and frac > 0.001:
                            # Conical dune in lower bulb.
                            dune_u = u_lower_apex + REPOSE_SLOPE * ax
                            if ay >= dune_u:
                                in_sand = True
                                slope_light = 0.55 if (ay - dune_u) < 2.6 else 0.0
                    else:
                        # 180-degree turn: sand in the filled bulb (ly > 0) slides from
                        # resting on the cap (ay >= u_lower_apex) to resting at the neck
                        # (ay <= FULL_UPPER_U) so frame 719 matches frame 0 seamlessly.
                        if ly > 0.0:
                            # Tilt the surface smoothly as gravity rotates.
                            tilt = math.sin(theta) * lx * 0.55
                            # At flip_u=0: lower dune [u_lower_apex + slope*ax, BULB_H].
                            # At flip_u=1: upper fill [0, FULL_UPPER_U].
                            low_bound = (u_lower_apex + REPOSE_SLOPE * ax) * (1.0 - flip_u)
                            high_bound = BULB_H * (1.0 - flip_u) + FULL_UPPER_U * flip_u
                            # During mid-flip, the sand compresses slightly against the side wall.
                            sway = math.sin(math.pi * flip_u) * 5.0
                            if (low_bound + tilt - sway) <= ay <= (high_bound + tilt + sway):
                                # Loosen the core into swirling grains at mid-turn.
                                loosen = math.sin(math.pi * flip_u)
                                nval = hash01(int(lx + 40), int(ly + 60), int(t * 15))
                                if nval > loosen * 0.42:
                                    in_sand = True
                                    slope_light = 0.35 * loosen

                    if in_sand:
                        sv = hash01(int(dx + 50), int(dy + 60), 3)
                        col = sand_color(dx, dy, slope_light, sv)
                        canvas.plot(px, py, col, pri=14, solid_ok=True)

    # 4. Suspended golden grain cloud during the 180-degree flip.
    if 0.04 < flip_u < 0.96:
        cloud_alpha = math.sin(math.pi * flip_u)
        for i in range(75):
            # Each tumbling grain arcs smoothly across the lower (turning) bulb.
            u0 = 6.0 + hash01(i, 1, 99) * (BULB_H - 10.0)
            r_lim = max(2.0, bulb_radius(u0) - 2.0)
            lx = (hash01(i, 2, 99) * 2.0 - 1.0) * r_lim
            # Drift along the glass wall as the bulb turns.
            ly = u0 * (1.0 - flip_u * 0.35) + math.sin(flip_u * math.tau + i) * 3.5 * cloud_alpha
            ly = clamp(ly, 2.0, BULB_H - 2.0)
            r_now = max(1.5, bulb_radius(ly) - 1.5)
            lx = clamp(lx + math.sin(theta) * 5.0 * (hash01(i, 3, 99) - 0.3), -r_now, r_now)
            sx = int(round(CX + lx * ct - ly * st))
            sy = int(round(CY + lx * st + ly * ct))
            col = mix_rgb((210, 146, 58), (255, 232, 154), hash01(i, 4, 99))
            canvas.plot(sx, sy, col, pri=17)

    # 5. Continuous pouring stream + score-timed luminous mineral grains.
    if rate > 0.01 and flip_u == 0.0:
        stream_end = u_lower_apex
        for sy_off in range(0, int(stream_end) + 1):
            ly = float(sy_off)
            # Continuity equation: stream narrows slightly as gravity accelerates it.
            ripple = 0.55 + 0.45 * math.sin(ly * 0.85 - t * 34.0)
            if rate < 0.45 and ripple < (0.65 - rate):
                continue
            sx = int(round(CX))
            sy = int(round(CY + ly))
            col = mix_rgb((218, 154, 66), (255, 232, 148), 0.45 + 0.55 * ripple * rate)
            canvas.plot(sx, sy, col, pri=22)
            # Slightly thicker neck where sand pinches through the orifice.
            if sy_off < 4 and rate > 0.35:
                canvas.plot(sx - 1, sy, (226, 168, 78), pri=21)
                canvas.plot(sx + 1, sy, (226, 168, 78), pri=21)

        # Draw each musical mineral grain falling, striking the apex, and rolling down the dune.
        for g in grains:
            apex_at_impact = apex_for_lower_volume(MAX_SAND_VOL * score.sand_fraction(g.impact))
            fall_dur = max(0.18, math.sqrt(2.0 * max(4.0, apex_at_impact) / 480.0))
            dt = t - g.impact

            if -fall_dur <= dt < 0.0:
                # Falling under gravity (y = 0.5 * g * u^2) to arrive at apex at dt == 0.
                u = (dt + fall_dur) / fall_dur
                ly = apex_at_impact * (u * u)
                sx = int(round(CX))
                sy = int(round(CY + ly))
                canvas.plot(sx, sy, g.color, pri=26)
                canvas.plot(sx - 1, sy, g.color, pri=25)
                if ly > 2.0:
                    tail_col = mix_rgb(BACKGROUND, g.color, 0.55)
                    canvas.plot(sx, sy - 1, tail_col, pri=24)

            elif 0.0 <= dt <= 0.92:
                # Impact flash right at the dune apex on the exact beat of the note.
                if dt < 0.16:
                    flash = 1.0 - dt / 0.16
                    fx = int(round(CX))
                    fy = int(round(CY + apex_at_impact))
                    halo = mix_rgb(g.color, (255, 252, 236), flash)
                    for ox, oy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                        canvas.plot(fx + ox, fy + oy, halo, pri=28)
                    # Tiny upward bounce sparks on impact.
                    for sp in (-1, 1):
                        bx = int(round(CX + sp * (1.8 + dt * 26.0)))
                        by = int(round(CY + apex_at_impact - 3.5 * math.sin(math.pi * dt / 0.16)))
                        canvas.plot(bx, by, halo, pri=27)

                # Tumble down the chosen slope (left or right, matching stereo pan).
                roll_u = dt / 0.92
                max_run = min(17.0, (BULB_H - apex_at_impact - 1.5) / REPOSE_SLOPE)
                if max_run > 1.5:
                    run = max_run * (1.0 - (1.0 - roll_u) ** 1.7)
                    lx = g.side * run
                    ly = apex_at_impact + REPOSE_SLOPE * run - 0.8
                    r_lim = max(1.0, bulb_radius(ly) - 1.0)
                    if abs(lx) <= r_lim and ly < BULB_H - 1.0:
                        fade = clamp(1.0 - roll_u * 0.75)
                        col = mix_rgb((218, 152, 62), g.color, fade)
                        sx = int(round(CX + lx))
                        sy = int(round(CY + ly))
                        canvas.plot(sx, sy, col, pri=26)
                        if fade > 0.45:
                            canvas.plot(sx + g.side, sy, col, pri=25)


def render_frame(frame_index, grains=None):
    """Render one frame (0..FRAMES-1) and return its Canvas."""
    if grains is None:
        grains = score.compose()
    t = frame_index / score.FPS
    canvas = Canvas()
    draw_backdrop(canvas, t)
    draw_hourglass(canvas, t, grains)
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
    parser = argparse.ArgumentParser(description="Preview one frame of Glass & Grain in a terminal.")
    parser.add_argument("frame", nargs="?", type=int, default=240, help="Frame index (0..719)")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    args = parser.parse_args()
    frame_idx = max(0, min(score.FRAMES - 1, args.frame))
    canvas = render_frame(frame_idx, score.compose(args.seed))
    sys.stdout.write(preview_ansi(canvas) + "\n")


if __name__ == "__main__":
    main()
