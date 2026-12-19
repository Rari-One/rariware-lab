"""Braille 3D-tilted clockwork renderer for Pocket Orrery.

Draws a tabletop brass orrery on a 120 x 40 cell grid. Because each cell has
a 9:18 aspect ratio and a Braille character holds 2 x 4 dots, every Braille
dot is a true 1:1 square (4.5 x 4.5 px) on a 240 x 160 canvas.

Run directly to preview any frame in a 24-bit color terminal:
    python3 orrery.py 120
"""

from __future__ import annotations

import math
import random
import struct
import sys

from score import (
    BEAT_SEC,
    COLS,
    EVENTS,
    FPS,
    FRAMES,
    MOON_ORBIT_RADIUS,
    PLANETS,
    ROWS,
    SECONDS,
    TILT,
    moon_xy,
    planet_angle,
    planet_xy,
)

DOT_W = COLS * 2  # 240 square sub-pixels
DOT_H = ROWS * 4  # 160 square sub-pixels
CX = DOT_W * 0.5  # 120.0
CY = DOT_H * 0.5  # 80.0
RING_RADIUS = 104.0

# Unicode Braille Patterns (U+2800..U+28FF) map each (dx, dy) dot in a 2 x 4
# cell to a specific bit.
BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

# Deterministic background starfield (fixed seed -> reproducible frames).
_RNG = random.Random(20261219)
STARS: tuple[tuple[int, int, int, float, tuple[int, int, int]], ...] = tuple(
    (
        _RNG.randrange(DOT_W),
        _RNG.randrange(DOT_H),
        _RNG.choice((1, 2, 3)),  # integer twinkle cycles per loop
        _RNG.uniform(0.0, 2.0 * math.pi),
        _RNG.choice(((96, 114, 152), (132, 144, 178), (168, 156, 132))),
    )
    for _ in range(115)
)


class BrailleCanvas:
    """240 x 160 Braille dot buffer with priority-based 24-bit cell coloring."""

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

    def glyph(self, col: int, row: int, ch: str, rgb: tuple[int, int, int], priority: float = 10.0) -> None:
        if 0 <= col < COLS and 0 <= row < ROWS:
            idx = row * COLS + col
            prev = self.chars.get(idx)
            if prev is None or priority >= prev[2]:
                self.chars[idx] = (ch, rgb, priority)

    def line(self, x0: float, y0: float, x1: float, y1: float, rgb: tuple[int, int, int], priority: float = 2.0, step: float = 1.0) -> None:
        """Draw a dotted/solid Braille line segment between two sub-pixels."""
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        steps = max(1, int(dist / step))
        for i in range(steps + 1):
            u = i / steps
            self.dot(x0 + dx * u, y0 + dy * u, rgb, priority)

    def ellipse(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        rgb: tuple[int, int, int],
        priority: float = 1.0,
        dash: int = 1,
        samples: int = 240,
    ) -> None:
        """Draw a horizontal ellipse in Braille sub-pixel coordinates."""
        for i in range(samples):
            if dash > 1 and (i % dash) != 0:
                continue
            a = 2.0 * math.pi * i / samples
            self.dot(cx + math.cos(a) * rx, cy + math.sin(a) * ry, rgb, priority)

    def disc(
        self,
        cx: float,
        cy: float,
        radius: float,
        core_rgb: tuple[int, int, int],
        edge_rgb: tuple[int, int, int],
        priority: float = 5.0,
    ) -> None:
        """Draw a shaded circular planet or sun orb in Braille dots."""
        r_ceil = int(math.ceil(radius)) + 1
        r2 = radius * radius
        for dy in range(-r_ceil, r_ceil + 1):
            for dx in range(-r_ceil, r_ceil + 1):
                d2 = dx * dx + dy * dy
                if d2 <= r2:
                    # Subtle top-left highlight toward the warm brass lamp
                    t = math.sqrt(d2) / max(0.01, radius)
                    rgb = _lerp_rgb(core_rgb, edge_rgb, t * t)
                    self.dot(cx + dx, cy + dy, rgb, priority + (1.0 - t) * 0.5)

    def pack_frame(self) -> bytes:
        """Encode the 120 x 40 grid into Lab Player's 5-byte cell binary format."""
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
                    pack_into("<HBBB", out, idx * 5, 0x20, 7, 9, 18)
        return bytes(out)


def _lerp_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _scale_rgb(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * factor))),
        max(0, min(255, int(rgb[1] * factor))),
        max(0, min(255, int(rgb[2] * factor))),
    )


def _node_glow(planet_name: str, t: float) -> float:
    """Brightness pulse (0..1) right after a planet chimes at a meridian node."""
    best = 0.0
    for ev in EVENTS:
        if ev.planet != planet_name:
            continue
        dt = (t - ev.time) % SECONDS
        if dt < 0.85:
            val = math.exp(-dt * 4.2)
            if val > best:
                best = val
    return best


def _draw_background(canvas: BrailleCanvas, t: float) -> None:
    """Starfield, engraved brass degree ring, and cardinal meridian crosshairs."""
    # Twinkling observatory stars outside the main brass stage
    for sx, sy, cycles, phase, col in STARS:
        ang = (2.0 * math.pi * cycles * t) / SECONDS + phase
        twinkle = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(ang))
        canvas.dot(sx, sy, _scale_rgb(col, twinkle), priority=0.2)

    # Subtle meridian crosshairs (East-West and North-South brass wires)
    wire_rgb = (44, 40, 32)
    canvas.line(CX - RING_RADIUS, CY, CX + RING_RADIUS, CY, wire_rgb, priority=0.4, step=2.5)
    canvas.line(CX, CY - RING_RADIUS * TILT, CX, CY + RING_RADIUS * TILT, wire_rgb, priority=0.4, step=2.5)

    # Outer engraved brass bezel (double ellipse + 24 degree ticks every 15 deg)
    brass_dim = (118, 94, 54)
    brass_hi = (176, 144, 86)
    canvas.ellipse(CX, CY, RING_RADIUS, RING_RADIUS * TILT, brass_dim, priority=0.8, samples=320)
    canvas.ellipse(CX, CY, RING_RADIUS + 2.5, (RING_RADIUS + 2.5) * TILT, (76, 62, 38), priority=0.6, samples=320)

    for k in range(24):
        ang = 2.0 * math.pi * k / 24.0
        major = (k % 6 == 0)
        r0 = RING_RADIUS - (4.0 if major else 2.0)
        r1 = RING_RADIUS + (3.0 if major else 1.5)
        c = brass_hi if major else brass_dim
        canvas.line(
            CX + math.cos(ang) * r0,
            CY + math.sin(ang) * r0 * TILT,
            CX + math.cos(ang) * r1,
            CY + math.sin(ang) * r1 * TILT,
            c,
            priority=1.1,
        )

    # Engraved cardinal brass marks (E, S, W, N) on the bezel
    cardinals = [
        (int((CX + RING_RADIUS + 6) // 2), int(CY // 4), "E"),
        (int((CX - RING_RADIUS - 6) // 2), int(CY // 4), "W"),
        (int(CX // 2), int((CY - RING_RADIUS * TILT - 5) // 4), "N"),
        (int(CX // 2), int((CY + RING_RADIUS * TILT + 6) // 4), "S"),
    ]
    for col, row, ch in cardinals:
        canvas.glyph(col, row, ch, (186, 152, 92), priority=3.0)


def _draw_orbits(canvas: BrailleCanvas, t: float) -> None:
    """Nested brass orbital tracks and glowing motion trails."""
    for p in PLANETS:
        track_rgb = (68, 58, 42)
        canvas.ellipse(CX, CY, p.radius, p.radius * TILT, track_rgb, priority=0.9, dash=2, samples=260)

        # Glowing wake trailing behind each planet
        cur_ang = planet_angle(p, t)
        steps = 28
        arc = 0.72 if p.name == "Mercury" else (0.58 if p.name == "Terra" else 0.44)
        for s in range(1, steps + 1):
            frac = s / steps
            a = cur_ang - frac * arc
            tx = CX + math.cos(a) * p.radius
            ty = CY + math.sin(a) * p.radius * TILT
            fade = (1.0 - frac) ** 1.6
            rgb = _lerp_rgb((30, 28, 34), p.trail_color, fade)
            canvas.dot(tx, ty, rgb, priority=1.4 + fade)


def _draw_sun_and_escapement(canvas: BrailleCanvas, t: float) -> None:
    """Central glowing brass Sun lamp and ticking clockwork escapement hub."""
    # Pulse softly on every beat (80 BPM)
    beat_phase = (t / BEAT_SEC) % 1.0
    beat_pulse = math.exp(-beat_phase * 5.0)

    # Shimmering corona rays rotating slowly (1 revolution per loop)
    base_ang = (2.0 * math.pi * t) / SECONDS
    for k in range(12):
        ang = base_ang + (2.0 * math.pi * k / 12.0)
        ray_len = 13.5 + (3.5 if k % 2 == 0 else 1.5) + 2.8 * beat_pulse
        x1 = CX + math.cos(ang) * ray_len
        y1 = CY + math.sin(ang) * ray_len * 0.78
        ray_col = _lerp_rgb((150, 102, 34), (255, 214, 118), 0.45 + 0.55 * beat_pulse)
        canvas.line(CX + math.cos(ang) * 7.5, CY + math.sin(ang) * 6.0, x1, y1, ray_col, priority=3.2, step=1.2)

    # Warm golden solar disc
    core = _lerp_rgb((255, 242, 190), (255, 255, 236), beat_pulse * 0.6)
    edge = (228, 138, 42)
    canvas.disc(CX, CY, 7.6 + 0.6 * beat_pulse, core, edge, priority=5.5)

    # Escapement brass collar beneath the sun
    canvas.ellipse(CX, CY, 11.0, 11.0 * TILT, (198, 162, 92), priority=4.2, dash=2, samples=72)


def _draw_syzygy_ripples(canvas: BrailleCanvas, t: float) -> None:
    """Expanding resonance ring when all three planets align at t = 0 s and 12 s."""
    for align_t, col in ((0.0, (255, 216, 128)), (12.0, (124, 224, 236))):
        dt = (t - align_t) % SECONDS
        if dt < 3.4:
            progress = dt / 3.4
            rad = 12.0 + progress * (RING_RADIUS - 6.0)
            fade = (1.0 - progress) ** 1.4
            rgb = _scale_rgb(col, fade)
            canvas.ellipse(CX, CY, rad, rad * TILT, rgb, priority=2.8 + fade, dash=2, samples=220)


def _draw_planet(canvas: BrailleCanvas, planet_idx: int, t: float) -> None:
    """Draw one planet, its brass linkage arm, chime spark, and rings/moon."""
    p = PLANETS[planet_idx]
    dx, dy, depth = planet_xy(p, t)
    px, py = CX + dx, CY + dy
    glow = _node_glow(p.name, t)
    base_prio = 5.0 + depth * 1.5  # Painter's algorithm: front > Sun > back

    # Mechanical brass linkage arm from central spindle collar to planet
    arm_rgb = _lerp_rgb((116, 96, 62), (208, 178, 116), glow * 0.7)
    canvas.line(CX, CY, px, py, arm_rgb, priority=max(2.0, base_prio - 1.2), step=1.4)

    # Saturn's tilted ice-and-brass ring (back half, then sphere, then front half)
    if p.has_ring:
        ring_rx = p.body_radius * 2.15
        ring_ry = p.body_radius * 0.72
        ring_col = _lerp_rgb((188, 166, 112), (255, 236, 178), glow)
        for i in range(64):
            a = 2.0 * math.pi * i / 64.0
            rx = px + math.cos(a) * ring_rx
            ry = py + math.sin(a) * ring_ry - math.cos(a) * 1.6  # 14-deg axial tilt
            p_ring = base_prio + (0.9 if math.sin(a) >= 0 else -0.4)
            canvas.dot(rx, ry, ring_col, priority=p_ring)

    # Planet sphere with node-crossing highlight
    core = _lerp_rgb(p.color, (255, 252, 236), 0.25 + 0.65 * glow)
    edge = _scale_rgb(p.color, 0.58)
    canvas.disc(px, py, p.body_radius + glow * 0.8, core, edge, priority=base_prio + 0.4)

    # Crisp meridian chime spark when the planet sings
    if glow > 0.18:
        spark_r = p.body_radius + 2.5 + (1.0 - glow) * 5.0
        spark_col = _scale_rgb((255, 244, 206), glow)
        for k in range(4):
            ang = k * math.pi * 0.5 + math.pi * 0.25
            canvas.dot(px + math.cos(ang) * spark_r, py + math.sin(ang) * spark_r, spark_col, priority=9.0)

    # Terra's silver moon epicycle
    if p.name == "Terra":
        mx_rel, my_rel, md = moon_xy(t)
        mx, my = CX + mx_rel, CY + my_rel
        m_glow = _node_glow("Moon", t)
        # Faint local epicycle ring around Terra
        canvas.ellipse(px, py, MOON_ORBIT_RADIUS, MOON_ORBIT_RADIUS * TILT, (54, 72, 86), priority=base_prio - 0.6, dash=3, samples=48)
        m_col = _lerp_rgb((208, 224, 252), (255, 255, 255), m_glow)
        canvas.disc(mx, my, 2.0 + 0.5 * m_glow, m_col, (124, 146, 184), priority=base_prio + 1.0 + md * 0.2)


def render_frame(frame_idx: int) -> bytes:
    """Render one frame (0..FRAMES-1) to Lab Player's 5-byte cell binary format."""
    t = (frame_idx % FRAMES) / FPS
    canvas = BrailleCanvas()

    _draw_background(canvas, t)
    _draw_orbits(canvas, t)
    _draw_syzygy_ripples(canvas, t)

    # Painter's algorithm: draw planets behind the Sun, then the Sun, then planets in front.
    depths = [(planet_xy(p, t)[2], idx) for idx, p in enumerate(PLANETS)]
    for depth, idx in sorted(depths):
        if depth < 0.0:
            _draw_planet(canvas, idx, t)

    _draw_sun_and_escapement(canvas, t)

    for depth, idx in sorted(depths):
        if depth >= 0.0:
            _draw_planet(canvas, idx, t)

    return canvas.pack_frame()


def preview_terminal(frame_idx: int) -> None:
    """Print one frame directly to a UTF-8 24-bit color terminal."""
    data = render_frame(frame_idx)
    lines: list[str] = []
    for row in range(ROWS):
        parts: list[str] = []
        base = row * COLS * 5
        for col in range(COLS):
            cp, r, g, b = struct.unpack_from("<HBBB", data, base + col * 5)
            ch = chr(cp)
            if ch == " ":
                parts.append(" ")
            else:
                parts.append(f"\x1b[38;2;{r};{g};{b}m{ch}")
        lines.append("".join(parts) + "\x1b[0m")
    print("\n".join(lines))


if __name__ == "__main__":
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    preview_terminal(idx)
