"""Vertical renderer for Brass Cascade: glowing marbles on a tuned brass pegboard.

    python cascade.py 420        # preview frame 420 (of 720) in a UTF-8 terminal
    python cascade.py 36         # preview the opening solo gold marble

Standard library only. Draws onto a 60 x 53 character grid (120 x 212 Braille
dots), composed for 9:16 YouTube Shorts and Reels. Renders exact projectile
parabolas with fading comet trails, expanding resonance rings on every pin
strike, tuned bottom resonator tubes, and a periodic left-side chain lift.
"""
import argparse
import math
import sys

import score

W, H = 60, 53               # 540 x 954 px; exports at exact 2x to 1080 x 1908
PW, PH = W * 2, H * 4       # 120 x 212 Braille sub-pixel canvas
BACKGROUND = (9, 11, 20)    # #090b14 deep midnight slate

RAIL_L = 18
RAIL_R = 102
LIFT_X = 10

BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

BAYER4 = (
    (0 / 16,  8 / 16,  2 / 16, 10 / 16),
    (12 / 16, 4 / 16, 14 / 16,  6 / 16),
    (3 / 16, 11 / 16,  1 / 16,  9 / 16),
    (15 / 16, 7 / 16, 13 / 16,  5 / 16),
)

PEGS = score.peg_positions()


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def mix_rgb(a, b, t):
    t = clamp(t)
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def brass_shade(u):
    """Metallic antique-brass gradient for u in [0, 1]."""
    u = clamp(u)
    if u < 0.55:
        return mix_rgb((62, 42, 22), (172, 126, 54), u / 0.55)
    return mix_rgb((172, 126, 54), (252, 224, 144), (u - 0.55) / 0.45)


class Canvas:
    """60 x 53 Braille-dot canvas with per-cell priority so marbles and rings stay crisp."""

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


def draw_backdrop(canvas, t):
    """Warm recessed cabinet glow behind the brass pegboard."""
    phase = math.tau * (t / score.LOOP)
    pulse = 0.22 + 0.04 * math.sin(phase * 2.0)
    for py in range(28, 168, 2):
        dy = (py - 98.0) / 68.0
        for px in range(RAIL_L, RAIL_R + 1, 2):
            dx = (px - score.BOARD_CX) / 46.0
            d2 = dx * dx + dy * dy
            if d2 > 1.25:
                continue
            g = math.exp(-d2 * 2.2) * pulse
            if g > BAYER4[py & 3][px & 3]:
                col = mix_rgb((22, 24, 42), (64, 52, 38), clamp(g * 3.0))
                canvas.plot(px, py, col, pri=1)


def draw_frame_and_lift(canvas, t, marbles):
    """Draw the antique-brass cabinet rails, top hopper and periodic left chain lift."""
    # Vertical side rails enclosing the pegboard inside y = 26..168 (clear of Shorts margins).
    for py in range(26, 168):
        for ox in range(-1, 2):
            sh = 0.85 if ox == -1 else (0.55 if ox == 0 else 0.25)
            col = brass_shade(sh)
            canvas.plot(RAIL_L + ox, py, col, pri=14, solid_ok=True)
            canvas.plot(RAIL_R + ox, py, col, pri=14, solid_ok=True)

    # Top and bottom crossbars (y = 26..27 and y = 167..168).
    for px in range(LIFT_X - 2, RAIL_R + 3):
        for py in (26, 27, 167, 168):
            sh = 0.78 if py in (26, 167) else 0.35
            canvas.plot(px, py, brass_shade(sh), pri=15, solid_ok=True)

    # Top release hopper chutes above columns 3, 5 and 7 (y = 28..32).
    for c in (3, 5, 7):
        hx = int(round(score.col_x(c)))
        # Brighten the chute briefly when a marble drops from this column.
        glow = 0.0
        for m in marbles:
            if m.bounces[0].col == c:
                dt = (t - m.drop_time) % score.LOOP
                if dt < 0.28:
                    glow = max(glow, 1.0 - dt / 0.28)
        col = mix_rgb(brass_shade(0.65), (255, 244, 198), glow)
        for py in range(28, 33):
            half = 4 - (py - 28) // 2
            for px in range(hx - half, hx + half + 1):
                canvas.plot(px, py, col, pri=16, solid_ok=True)

    # Left-side brass chain lift carrying returned marbles smoothly upward.
    for py in range(29, 166):
        # Subtle moving chain link dots (periodic over the 24 s loop).
        if (py + int(t * 20)) % 4 == 0:
            canvas.plot(LIFT_X, py, (98, 76, 42), pri=8)

    n_cups = 6
    lift_span = 132.0   # y = 163 up to y = 31
    for i in range(n_cups):
        # Periodic upward travel: every cup completes 2 full cycles per 24 s loop.
        u = (i / n_cups + (t / score.LOOP) * 2.0) % 1.0
        cy = int(round(163.0 - u * lift_span))
        # Brass lift cup.
        for ox in (-2, -1, 0, 1, 2):
            canvas.plot(LIFT_X + ox, cy + 1, brass_shade(0.65), pri=15)
        # Glowing marble resting in the cup.
        _, core, _ = score.MARBLE_STYLES[i % len(score.MARBLE_STYLES)]
        canvas.plot(LIFT_X, cy - 1, core, pri=18)
        canvas.plot(LIFT_X - 1, cy - 1, core, pri=17)
        canvas.plot(LIFT_X + 1, cy - 1, core, pri=17)
        canvas.plot(LIFT_X, cy, core, pri=17)


def draw_resonators(canvas, t, bounces):
    """Draw six tuned bottom resonator tubes (longer on left for low notes, shorter on right)."""
    # Even columns 0, 2, 4, 6, 8, 10 sit directly below row 6's staggered landings.
    for idx, col in enumerate((0, 2, 4, 6, 8, 10)):
        cx = int(round(score.col_x(col)))
        # Organ-pipe length scales smoothly from low G3 (left) to high E5 (right),
        # staying strictly above the bottom 20% safe-zone line (y < 169).
        tube_h = 12 - idx
        y_top = int(score.CHUTE_Y)
        y_bot = min(166, y_top + tube_h)

        # Find most recent catch in this column (or adjacent odd column) for glow.
        flash = 0.0
        flash_col = (255, 228, 130)
        for b in bounces:
            if b.row == score.ROWS and abs(b.col - col) <= 1:
                dt = (t - b.time) % score.LOOP
                if dt < 0.55:
                    f = 1.0 - dt / 0.55
                    if f > flash:
                        flash = f
                        flash_col = b.color

        for py in range(y_top, y_bot + 1):
            v = (py - y_top) / max(1, y_bot - y_top)
            for ox in range(-3, 4):
                sh = 0.80 - abs(ox) * 0.14 - v * 0.25
                base = brass_shade(sh)
                col_px = mix_rgb(base, flash_col, flash * (0.85 - v * 0.35))
                canvas.plot(cx + ox, py, col_px, pri=15, solid_ok=True)


def draw_pegs_and_rings(canvas, t, bounces):
    """Draw all 38 brass chime pins, lighting them up with expanding rings on impact."""
    # Precompute active flash intensity & color per (row, col).
    pin_flash = {}
    for b in bounces:
        if b.row >= score.ROWS:
            continue
        dt = (t - b.time) % score.LOOP
        if dt < 0.45:
            intensity = 1.0 - dt / 0.45
            key = (b.row, b.col)
            if key not in pin_flash or intensity > pin_flash[key][0]:
                pin_flash[key] = (intensity, b.color, dt)

    # 1. Expanding circular chime ripples on struck pins.
    for (r, c), (intensity, m_col, dt) in pin_flash.items():
        px0 = score.col_x(c)
        py0 = score.row_y(r)
        radius = 2.6 + dt * 22.0
        ring_col = mix_rgb(BACKGROUND, m_col, intensity * 0.85)
        steps = 20
        for k in range(steps):
            ang = math.tau * k / steps
            rx = int(round(px0 + radius * math.cos(ang)))
            ry = int(round(py0 + radius * math.sin(ang)))
            if RAIL_L + 1 < rx < RAIL_R - 1:
                canvas.plot(rx, ry, ring_col, pri=12)

    # 2. Brass chime pin heads.
    for r, c, px0, py0 in PEGS:
        ix, iy = int(round(px0)), int(round(py0))
        flash, m_col, _ = pin_flash.get((r, c), (0.0, (255, 232, 150), 1.0))
        core_col = mix_rgb(brass_shade(0.72), (255, 252, 236), flash)
        rim_col = mix_rgb(brass_shade(0.35), m_col, flash * 0.9)
        canvas.plot(ix, iy, core_col, pri=20)
        canvas.plot(ix - 1, iy, rim_col, pri=19)
        canvas.plot(ix + 1, iy, rim_col, pri=19)
        canvas.plot(ix, iy - 1, core_col, pri=19)
        canvas.plot(ix, iy + 1, rim_col, pri=19)


def marble_pos_at(marble, t):
    """Return (x, y) of marble at loop time t, or None if it is not currently falling."""
    total_dur = (score.ROWS + 1) * score.HOP_SEC
    dt_drop = (t - marble.drop_time) % score.LOOP
    if dt_drop > total_dur:
        return None

    seg = int(dt_drop / score.HOP_SEC)
    if seg > score.ROWS:
        seg = score.ROWS
    seg_dt = dt_drop - seg * score.HOP_SEC

    if seg == 0:
        b0 = marble.bounces[0]
        # Clean vertical drop from the top hopper onto the first brass pin.
        u = seg_dt / score.HOP_SEC
        y = score.HOPPER_Y + (b0.y - score.HOPPER_Y) * (u * u)
        return b0.x, y

    prev_b = marble.bounces[seg - 1]
    next_b = marble.bounces[seg]
    return score.arc_pos(prev_b.x, prev_b.y, next_b.x, next_b.y, seg_dt, score.HOP_SEC)


def draw_marbles(canvas, t, marbles):
    """Draw every active glowing marble with a 7-step parabolic comet trail."""
    for m in marbles:
        # Fading comet trail behind the marble.
        for step in range(7, 0, -1):
            t_prev = (t - step * 0.024) % score.LOOP
            pos = marble_pos_at(m, t_prev)
            if pos is None:
                continue
            fade = (1.0 - step / 8.0) ** 1.3
            col = mix_rgb(BACKGROUND, m.trail, fade * 0.85)
            ix, iy = int(round(pos[0])), int(round(pos[1]))
            canvas.plot(ix, iy, col, pri=22)

        # Luminous marble sphere.
        pos = marble_pos_at(m, t)
        if pos is None:
            continue
        ix, iy = int(round(pos[0])), int(round(pos[1]))
        hi = mix_rgb(m.color, (255, 255, 255), 0.65)
        canvas.plot(ix, iy, m.color, pri=28)
        canvas.plot(ix - 1, iy, m.color, pri=27)
        canvas.plot(ix + 1, iy, m.color, pri=27)
        canvas.plot(ix, iy - 1, hi, pri=28)
        canvas.plot(ix, iy + 1, m.trail, pri=27)


def render_frame(frame_index, marbles=None, bounces=None):
    """Render one frame (0..FRAMES-1) and return its Canvas."""
    if marbles is None:
        marbles = score.compose()
    if bounces is None:
        bounces = score.all_bounces(marbles)
    t = frame_index / score.FPS
    canvas = Canvas()
    draw_backdrop(canvas, t)
    draw_frame_and_lift(canvas, t, marbles)
    draw_resonators(canvas, t, bounces)
    draw_pegs_and_rings(canvas, t, bounces)
    draw_marbles(canvas, t, marbles)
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
    parser = argparse.ArgumentParser(description="Preview one frame of Brass Cascade in a terminal.")
    parser.add_argument("frame", nargs="?", type=int, default=420, help="Frame index (0..719)")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    args = parser.parse_args()
    frame_idx = max(0, min(score.FRAMES - 1, args.frame))
    marbles = score.compose(args.seed)
    canvas = render_frame(frame_idx, marbles, score.all_bounces(marbles))
    sys.stdout.write(preview_ansi(canvas) + "\n")


if __name__ == "__main__":
    main()
