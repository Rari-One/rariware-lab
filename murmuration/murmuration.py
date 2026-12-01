"""Murmuration — a starling murmuration at dusk over low fields.

A dark flock pours across a dusk sky, folds into a ribbon, splits into
two streams and joins again, once per loop, while a low sun hangs over
the fields and a few stragglers trail behind. The birds are Braille
dots, shaded by how many share a cell: a lone bird is one dot, a dense
knot is a solid block. The sky is a ten-step dusk gradient, warmest at
the horizon. Bare trees and a rooftop with one lit window hold the
bottom of the frame. Early stars come out at the top.

Technique: every bird rides one periodic path. The flock centre sweeps
the sky on a sine, the shape stretches into a ribbon at speed and balls
up at the turns, and the split is a single cosine hump, so frame 512 is
frame 0 again and the loop has no seam. Each bird adds its own wobble
with an integer number of cycles per loop. Nothing is random at run
time: one fixed seed (4217) places every bird, star and twig.

Run from this folder (Python 3.10+, standard library only):

    python murmuration.py --export

That writes the player bundle inputs (rwl/manifest.json, rwl/frames.json).
There is no website gallery export for this piece: at 512 frames the
frames.json gzips to 417 KB, over the 250 KB the gallery allows, so the
player package is the way to see it. The sound comes from score.py, and
the finished package from the repository builder — see the README.
"""

import json
import math
import random
import sys
from pathlib import Path

W, H, FPS, FRAMES = 120, 44, 24, 512
SEED = 4217
HERE = Path(__file__).resolve().parent

# One palette for the gallery export and the player package. The gallery
# format allows 36 colours; this piece uses 26.
PALETTE = [
    "#141432",  # 0 deep indigo, top of the sky (also the package background)
    "#1d1d42",  # 1
    "#2a2450",  # 2
    "#3a2a58",  # 3
    "#4e3159",  # 4
    "#633a5c",  # 5
    "#7d4457",  # 6
    "#9c5547",  # 7
    "#c06a3e",  # 8
    "#d98a4a",  # 9 horizon glow
    "#2a1a26",  # 10 field edge, dusk-lit
    "#221522",  # 11
    "#1c111e",  # 12
    "#150e18",  # 13
    "#0e0a12",  # 14 field bottom, nearly black
    "#ffd27a",  # 15 sun core, lit window
    "#ff9e4f",  # 16 sun middle
    "#e86a35",  # 17 sun edge
    "#b34a2e",  # 18 sun glow
    "#0b0b12",  # 19 bare trees
    "#0d0d14",  # 20 rooftop
    "#06060b",  # 21 flock dots
    "#12101c",  # 22 flock mass, mid density
    "#07060c",  # 23 flock mass, dense core
    "#241a28",  # 24 field boundary lines
    "#8a86b8",  # 25 early stars
]
CODES = "0123456789abcdefghijklmnopqrstuvwxyz"

# Braille dot bit for the dot at (column, row) inside a cell, 2 wide
# by 4 tall. Braille numbering: left column top to bottom 1, 2, 4, 64;
# right column 8, 16, 32, 128.
BIT = [0x01, 0x08, 0x02, 0x10, 0x04, 0x20, 0x40, 0x80]
BLOCK = "\u2588"

# The low sun hangs fixed here, in cells. Its disc is 8 cells wide by
# 4 tall, which is round once the 9:18 cell aspect is accounted for.
SUN_C, SUN_R = 84, 31


def sky_index(row, col):
    """Dusk gradient: deep indigo at the top, warmest at the horizon."""
    if row < 34:
        idx = min(9, row * 10 // 34)
        # Warm halo around the sun, wider than the disc itself.
        dh = math.hypot((col - SUN_C) / 14.0, (row - SUN_R) / 7.0)
        if dh < 1.0:
            idx = min(9, idx + 1)
        return idx
    if row < 36:
        return 9
    return 10 + min(4, (row - 36) * 5 // 8)


def sun_band(col, row):
    """Palette index for a cell of the sun disc, or None outside it."""
    d = math.hypot((col - SUN_C) / 4.0, (row - SUN_R) / 2.0)
    if d < 0.45:
        return 15
    if d < 0.75:
        return 16
    if d < 1.0:
        return 17
    if d < 1.35:
        return 18
    return None


def grow_tree(rng, cells, x, y, angle, length, depth):
    """One recursive bare branch, drawn as solid cells.

    angle is radians from straight up; each step leans a little, and
    each tip splits in two while depth remains.
    """
    fx, fy = float(x), float(y)
    for _ in range(length):
        fx += math.sin(angle)
        fy -= math.cos(angle)
        angle += rng.uniform(-0.08, 0.08)
        cx, cy = round(fx), round(fy)
        if 0 <= cx < W and 0 <= cy < H:
            cells[cy * W + cx] = 19
    if depth > 0:
        spread = rng.uniform(0.35, 0.75)
        grow_tree(rng, cells, round(fx), round(fy),
                  angle - spread, max(1, int(length * 0.65)), depth - 1)
        grow_tree(rng, cells, round(fx), round(fy),
                  angle + spread, max(1, int(length * 0.65)), depth - 1)


def build_background():
    """The still frame: sky, sun, fields, trees, rooftop, stars.

    Returns (chars, colours): flat lists of W*H cells, one character
    and one palette index per cell.
    """
    rng = random.Random(SEED)
    chars = [BLOCK] * (W * H)
    cols = [0] * (W * H)
    for r in range(H):
        for c in range(W):
            cols[r * W + c] = sky_index(r, c)
    # Sun disc, drawn over the sky.
    for r in range(27, 36):
        for c in range(76, 93):
            band = sun_band(c, r)
            if band is not None:
                cols[r * W + c] = band
    # Field boundary lines, faint and low.
    for c in range(0, 55):
        cols[38 * W + c] = 24
    for c in range(86, 120):
        cols[41 * W + c] = 24
    # Bare trees, grown from the bottom edge.
    for base in (10, 40, 106):
        grow_tree(rng, cols, base, 43, rng.uniform(-0.12, 0.12),
                  rng.randint(4, 5), 3)
    # Rooftop with a chimney and one lit window.
    for r in range(40, 44):
        for c in range(60, 79):
            cols[r * W + c] = 20
    for c in range(61, 78):
        cols[39 * W + c] = 20
    for c in range(63, 76):
        cols[38 * W + c] = 20
    for c in range(66, 73):
        cols[37 * W + c] = 20
    for c in range(68, 71):
        cols[36 * W + c] = 20
    for r in range(35, 38):
        cols[r * W + 74] = 20
    cols[41 * W + 66] = 15
    # Early stars, only where the sky is as dark as the background so
    # the single dot sits cleanly.
    for _ in range(22):
        c = rng.randrange(W)
        r = rng.randrange(6)
        dot = rng.randrange(8)
        cell = r * W + c
        chars[cell] = chr(0x2800 + BIT[dot])
        cols[cell] = 25
    return chars, cols


# ---------------------------------------------------------------- flock

def flock_center(t):
    """Where the flock is: a slow sweep across the sky, dipping twice.

    x runs the full width and back; y falls low twice per loop, once
    right past the sun (around frame 40) and once over the far fields.
    """
    ph = 2.0 * math.pi * t / FRAMES
    x = 60.0 + 42.0 * math.sin(ph)
    y = 22.0 + 7.0 * math.sin(2.0 * ph + 0.6)
    return x, y


def elongation(t):
    """0 at the turns, 1 mid-sweep: how ribbon-like the flock is."""
    ph = 2.0 * math.pi * t / FRAMES
    return abs(math.cos(ph))


def split_amount(t):
    """0 together, 1 split: one hump per loop, widest at frame 256."""
    ph = 2.0 * math.pi * t / FRAMES
    return (1.0 - math.cos(ph)) / 2.0


def flock_state(t):
    """Everything the picture and the sound need about the flock now.

    Returns (x, y, speed, split, stretch_x, stretch_y, compactness)
    with speed normalised to its fastest over the loop.
    """
    x, y = flock_center(t)
    ph = 2.0 * math.pi * t / FRAMES
    dx = 42.0 * math.cos(ph) * (2.0 * math.pi / FRAMES)
    dy = 7.0 * math.cos(2.0 * ph + 0.6) * (4.0 * math.pi / FRAMES)
    speed = math.hypot(dx, dy) / MAX_SPEED
    e = elongation(t)
    s = split_amount(t)
    return x, y, speed, s, 1.0 + 0.9 * e, 1.0 - 0.45 * e, 1.0 - e


MAX_SPEED = max(
    math.hypot(
        42.0 * math.cos(2.0 * math.pi * t / FRAMES) * (2.0 * math.pi / FRAMES),
        7.0 * math.cos(4.0 * math.pi * t / FRAMES + 0.6) * (4.0 * math.pi / FRAMES),
    )
    for t in range(FRAMES)
)


def make_birds():
    """The flock, placed once by the fixed seed.

    Each bird: group (which stream it joins at the split), a fixed spot
    in the flock's own frame, a wobble with an integer number of cycles
    per loop, and a lag for the stragglers trailing behind.
    Returns a list of (group, u, v, kx, mx, px, py, ax, ay, lag, su, sv).
    """
    rng = random.Random(SEED)
    birds = []
    for i in range(420):
        birds.append((
            i % 2,
            rng.gauss(0, 1), rng.gauss(0, 1),
            rng.choice((2, 3, 4, 5, 7)), rng.choice((2, 3, 4, 5, 7)),
            rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi),
            rng.uniform(0.5, 1.2), rng.uniform(0.4, 0.9),
            0, 11.0, 4.5,
        ))
    for _ in range(14):
        birds.append((
            rng.randrange(2),
            rng.gauss(0, 1), rng.gauss(0, 1),
            rng.choice((2, 3, 4, 5, 7)), rng.choice((2, 3, 4, 5, 7)),
            rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi),
            rng.uniform(0.5, 1.2), rng.uniform(0.4, 0.9),
            rng.randrange(24, 61), 20.0, 8.0,
        ))
    return birds


BIRDS = make_birds()
BG_CHARS, BG_COLS = build_background()


def bird_dot(t, bird):
    """One bird's dot on the 240 by 176 dot grid, or None off-screen."""
    (group, u, v, kx, mx, px, py, ax, ay, lag, su, sv) = bird
    te = (t - lag) % FRAMES
    x, y, _speed, s, sx, sy, _compact = flock_state(te)
    gx = (-3.0 if group == 0 else 3.0) * s
    gy = (-6.0 if group == 0 else 6.0) * s
    tight = 1.0 - 0.25 * s
    lx = max(-22.0, min(22.0, u * su * sx * tight))
    ly = max(-7.0, min(7.0, v * sv * sy * tight))
    wx = ax * math.sin(2.0 * math.pi * kx * te / FRAMES + px)
    wy = ay * math.sin(2.0 * math.pi * mx * te / FRAMES + py)
    dx = round((x + gx + lx + wx) * 2)
    dy = round((y + gy + ly + wy) * 4)
    if 0 <= dx < 2 * W and 0 <= dy < 4 * H:
        return dx, dy
    return None


def render_frame(t):
    """One frame: the still background with the flock drawn over it.

    Returns (chars, colours): flat lists of W*H cells. A cell holding
    one or two birds is Braille dots; three birds is a mid-density
    block; four or more is the dense core.
    """
    chars = BG_CHARS[:]
    cols = BG_COLS[:]
    counts = {}
    masks = {}
    for bird in BIRDS:
        dot = bird_dot(t, bird)
        if dot is None:
            continue
        dx, dy = dot
        cell = (dy // 4) * W + (dx // 2)
        counts[cell] = counts.get(cell, 0) + 1
        masks[cell] = masks.get(cell, 0) | BIT[(dy % 4) * 2 + (dx % 2)]
    for cell, n in counts.items():
        if n <= 2:
            chars[cell] = chr(0x2800 + masks[cell])
            cols[cell] = 21
        elif n == 3:
            chars[cell] = BLOCK
            cols[cell] = 22
        else:
            chars[cell] = BLOCK
            cols[cell] = 23
    return chars, cols


def frame_strings(chars, cols):
    """One frame as the gallery text pair: glyph lines, colour lines."""
    glyphs = "\n".join(
        "".join(chars[r * W:(r + 1) * W]) for r in range(H)
    )
    shades = "\n".join(
        "".join(CODES[c] for c in cols[r * W:(r + 1) * W]) for r in range(H)
    )
    return glyphs, shades


# ---------------------------------------------------------------- export

MARKERS = [
    (0, "murmuration.py", "def flock_center"),
    (40, "murmuration.py", "def build_background"),
    (128, "murmuration.py", "def elongation"),
    (256, "murmuration.py", "def split_amount"),
    (320, "score.py", "def wind_bed"),
    (400, "score.py", "def flutter"),
    (464, "score.py", "def drone"),
]


def resolve_markers():
    """Turn (frame, file, anchor) into the player's marker objects."""
    out = []
    for frame, name, anchor in MARKERS:
        lines = (HERE / name).read_text().split("\n")
        hit = next(
            (i + 1 for i, line in enumerate(lines) if anchor in line),
            None,
        )
        if hit is None:
            raise SystemExit(f"marker anchor not found: {name}: {anchor}")
        out.append({"frame": frame, "file": "source/" + name, "line": hit})
    return out


def export():
    """Render all 512 frames and write the player bundle files."""
    frames, colors = [], []
    for t in range(FRAMES):
        glyphs, shades = frame_strings(*render_frame(t))
        frames.append(glyphs)
        colors.append(shades)
    gallery = {
        "format": "rariware-lab-frames",
        "cols": W,
        "rows": H,
        "fps": FPS,
        "palette": PALETTE,
        "frames": frames,
        "colors": colors,
    }
    gallery_text = json.dumps(gallery, ensure_ascii=False, separators=(",", ":"))
    (HERE / "rwl" / "frames.json").write_text(gallery_text)
    player_manifest = {
        "version": 1,
        "title": "Murmuration",
        "cols": W,
        "rows": H,
        "fps": FPS,
        "frames": FRAMES,
        "background": PALETTE[0],
        "sources": ["source/murmuration.py", "source/score.py"],
        "markers": resolve_markers(),
        "audio": "audio.pcm",
    }
    (HERE / "rwl" / "manifest.json").write_text(
        json.dumps(player_manifest, ensure_ascii=False, indent=1) + "\n"
    )
    # Seam and change statistics, printed for the record.
    changes = []
    prev = None
    for t in range(FRAMES):
        cur = render_frame(t)
        if prev is not None:
            diff = sum(1 for a, b in zip(prev[0], cur[0]) if a != b)
            diff += sum(1 for a, b in zip(prev[1], cur[1]) if a != b)
            changes.append(diff / (2 * W * H))
        prev = cur
    first = render_frame(0)
    after = render_frame(FRAMES)  # frame 512 must equal frame 0
    seam_same = first == after
    last = render_frame(FRAMES - 1)
    seam_diff = sum(1 for a, b in zip(last[0], first[0]) if a != b)
    seam_diff += sum(1 for a, b in zip(last[1], first[1]) if a != b)
    seam_change = seam_diff / (2 * W * H)  # frame 511 -> frame 0
    print(f"frames: {FRAMES} ({W}x{H} @ {FPS} fps)")
    print(f"mean change per frame: {sum(changes) / len(changes):.4f}")
    print(f"max change per frame: {max(changes):.4f}")
    print(f"seam change (511 -> 0): {seam_change:.4f}")
    print(f"frame 512 == frame 0 exactly: {seam_same}")
    for t in (0, 40, 128, 256, 384):
        chars, cols = render_frame(t)
        birds = sum(
            1 for i, ch in enumerate(chars)
            if ch != BG_CHARS[i] or cols[i] != BG_COLS[i]
        )
        print(f"frame {t}: flock cells: {birds}")
    return seam_same


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--export":
        ok = export()
        sys.exit(0 if ok else 1)
    print("usage: python murmuration.py --export")
    sys.exit(2)
