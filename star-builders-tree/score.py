"""Single source of truth for The Star-Builder's Tree: timing, geometry, and music.

Both the renderer (tree.py) and the synthesizer (sound.py) read from this
module so every woven bough, hung jewel ornament, swept garland bulb, and the
crowning star ignition align to the exact frame and stereo pan position.

    python3 score.py    # print the composed act timeline and event counts

Standard library only. Writes no files and uses no network.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# 9:16 portrait cell grid (matches Sky Lantern / Glass & Grain convention).
# Each cell holds 2 x 4 Braille dots -> 120 x 212 square sub-pixels.
COLS = 60
ROWS = 53
DOT_W = COLS * 2   # 120
DOT_H = ROWS * 4   # 212

FPS = 20
BPM = 120
BEAT_SEC = 60.0 / BPM           # 0.50 s (10 frames)
BAR_SEC = BEAT_SEC * 3          # 1.50 s per 3/4 waltz bar (30 frames)
BARS = 28                       # 28 bars = 42.0 s exact loop
FRAMES = BARS * 30              # 840 frames
LOOP = FRAMES / FPS             # 42.0 seconds
SAMPLE_RATE = 48000
TOTAL_SAMPLES = int(round(LOOP * SAMPLE_RATE))  # 2,016,000 samples

# Tree anchor coordinates in 120 x 212 Braille dot space.
TREE_CX = 60.0
TREE_TOP_Y = 34.0               # Crowning star center (y=32..34)
TREE_BASE_Y = 176.0             # Bottom of lowest boughs
TRUNK_BOTTOM_Y = 191.0          # Grounded into the foreground snowdrift

# Key act boundaries (seconds).
T_WEAVE_START = 3.0             # Bar 2: weaving begins at bottom tier
T_WEAVE_END = 12.0              # Bar 8: all 6 tiers woven
T_ORN_START = 12.0              # Bar 8: hanging 16 jewel ornaments
T_ORN_END = 18.0                # Bar 12: ornaments complete
T_GARLAND_START = 18.0          # Bar 12: sweeping 5 golden garlands
T_GARLAND_END = 22.5            # Bar 15: garlands complete
T_ASCENT_START = 22.5           # Bar 15: tight spiral ascent to crown
T_PAUSE_START = 25.5            # Bar 17 beat 0: breathless hover at tip
T_STAR_IGNITE = 26.0            # Bar 17 beat 1: crowning star burst!
T_FLURRY_START = 37.5           # Bar 25: golden snow flurry handoff
T_DISSOLVE_DONE = 41.35         # Tree fully back to quiet frost silhouette
T_STAR_DETACH = 39.5            # Crowning star condenses back into spark


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = clamp((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)


def x_to_pan(x: float) -> float:
    """Map Braille dot X (0..120) to stereo pan (-0.75..+0.75)."""
    return clamp(((x - TREE_CX) / 56.0) * 0.75, -0.75, 0.75)


@dataclass(frozen=True)
class Tier:
    """One layered evergreen bough tier of the pine."""
    index: int
    y_top: float
    y_bot: float
    half_w_top: float
    half_w_bot: float
    weave_start: float
    weave_end: float


# Six overlapping evergreen tiers from bottom (index 0) to crown (index 5).
TIERS: tuple[Tier, ...] = (
    Tier(0, 146.0, 176.0, 26.0, 44.0,  3.0,  4.5),
    Tier(1, 124.0, 152.0, 21.0, 38.0,  4.5,  6.0),
    Tier(2, 102.0, 130.0, 16.5, 32.0,  6.0,  7.5),
    Tier(3,  81.0, 108.0, 12.0, 25.5,  7.5,  9.0),
    Tier(4,  61.0,  87.0,  7.5, 19.0,  9.0, 10.5),
    Tier(5,  40.0,  66.0,  1.2, 12.5, 10.5, 12.0),
)


@dataclass(frozen=True)
class Ornament:
    """One glowing jewel ornament hung by the spark."""
    index: int
    x: float
    y: float
    hang_time: float
    kind: str
    core_rgb: tuple[int, int, int]
    edge_rgb: tuple[int, int, int]
    midi: int
    twinkle_phase: float


# Jewel palette: (name, core_rgb, edge_rgb)
JEWELS: tuple[tuple[str, tuple[int, int, int], tuple[int, int, int]], ...] = (
    ("ruby",     (255, 168, 178), (225,  38,  68)),
    ("amber",    (255, 242, 172), (242, 162,  36)),
    ("sapphire", (174, 226, 255), ( 56, 136, 248)),
    ("emerald",  (176, 255, 214), ( 44, 198, 126)),
    ("rose",     (255, 206, 232), (232,  96, 172)),
)

# 16 ornaments placed harmoniously across the pine tiers, hung 4 per bar
# during Bars 8-11 (12.0..18.0 s) on lively waltz subdivisions.
_ORN_SPECS: tuple[tuple[float, float, float, int, int], ...] = (
    # (x, y, hang_time, jewel_idx, midi_note)
    # Bar 8 (12.0..13.5) — Cmaj7
    (32.0, 164.0, 12.00, 0, 72),   # C5 ruby
    (86.0, 162.0, 12.375, 1, 76),  # E5 amber
    (58.0, 158.0, 12.75, 2, 79),   # G5 sapphire
    (44.0, 144.0, 13.125, 3, 83),  # B5 emerald
    # Bar 9 (13.5..15.0) — D7
    (76.0, 142.0, 13.50, 4, 74),   # D5 rose
    (36.0, 134.0, 13.875, 1, 78),  # F#5 amber
    (62.0, 131.0, 14.25, 0, 81),   # A5 ruby
    (84.0, 127.0, 14.625, 2, 86),  # D6 sapphire
    # Bar 10 (15.0..16.5) — Bm7
    (45.0, 117.0, 15.00, 3, 74),   # D5 emerald
    (73.0, 114.0, 15.375, 0, 78),  # F#5 ruby
    (56.0, 106.0, 15.75, 1, 83),   # B5 amber
    (42.0,  97.0, 16.125, 4, 86),  # D6 rose
    # Bar 11 (16.5..18.0) — Em7
    (75.0,  95.0, 16.50, 2, 76),   # E5 sapphire
    (52.0,  84.0, 16.875, 0, 79),  # G5 ruby
    (69.0,  77.0, 17.25, 1, 83),   # B5 amber
    (58.0,  62.0, 17.625, 3, 88),  # E6 emerald
)

ORNAMENTS: tuple[Ornament, ...] = tuple(
    Ornament(
        index=i,
        x=x,
        y=y,
        hang_time=ht,
        kind=JEWELS[ji][0],
        core_rgb=JEWELS[ji][1],
        edge_rgb=JEWELS[ji][2],
        midi=midi,
        twinkle_phase=i * 1.17,
    )
    for i, (x, y, ht, ji, midi) in enumerate(_ORN_SPECS)
)


@dataclass(frozen=True)
class Garland:
    """One draped golden fairy-light garland catenary across a tree tier."""
    index: int
    x0: float
    y0: float
    x1: float
    y1: float
    sag: float
    sweep_start: float
    sweep_end: float
    bulbs: int


# Five draped garlands swept from bottom to top during Bars 12-14 (18.0..22.5 s).
GARLANDS: tuple[Garland, ...] = (
    Garland(0, 23.0, 166.0, 96.0, 156.0, 9.5, 18.0, 18.9, 13),
    Garland(1, 91.0, 141.0, 29.0, 132.0, 8.5, 18.9, 19.8, 11),
    Garland(2, 34.0, 118.0, 85.0, 109.0, 7.5, 19.8, 20.7, 10),
    Garland(3, 79.0,  96.0, 41.0,  87.0, 6.5, 20.7, 21.6,  8),
    Garland(4, 46.0,  74.0, 73.0,  66.0, 5.0, 21.6, 22.5,  7),
)


def garland_point(g: Garland, u: float) -> tuple[float, float]:
    """Evaluate a garland catenary at u in [0, 1]."""
    x = g.x0 + (g.x1 - g.x0) * u
    y = g.y0 + (g.y1 - g.y0) * u + g.sag * 4.0 * u * (1.0 - u)
    return x, y


# ---------------------------------------------------------------------------
# Continuous periodic envelopes for seamless looping across t=42.0 -> t=0.0
# ---------------------------------------------------------------------------

def flurry_progress(t: float) -> float:
    """0 outside [37.5, 41.5], smooth bell peaking at 1.0 around 39.5 s."""
    t = t % LOOP
    if t < T_FLURRY_START or t > 41.5:
        return 0.0
    u = (t - T_FLURRY_START) / (41.5 - T_FLURRY_START)
    return math.sin(math.pi * u) ** 1.35


def dissolve_factor(t: float) -> float:
    """1.0 while tree is dressed; smoothly drops to exact 0.0 by 41.35 s."""
    t = t % LOOP
    if t < 38.0:
        return 1.0
    if t >= T_DISSOLVE_DONE:
        return 0.0
    return 1.0 - smoothstep(38.0, T_DISSOLVE_DONE, t)


def tier_bloom(tier: Tier, t: float) -> float:
    """How lushly woven a tier is in [0, 1]. Exact 0.0 at t=0 and t=42."""
    t = t % LOOP
    if t < tier.weave_start:
        return 0.0
    grow = smoothstep(tier.weave_start, tier.weave_end, t)
    # Dissolve slightly staggered from bottom to top during the golden flurry
    d0 = 38.1 + tier.index * 0.22
    d1 = 39.9 + tier.index * 0.22
    fade = 1.0 - smoothstep(d0, d1, t)
    return grow * fade


def ornament_visibility(orn: Ornament, t: float) -> float:
    """Visibility in [0, 1] for one ornament; exact 0.0 at loop seam."""
    t = t % LOOP
    if t < orn.hang_time:
        return 0.0
    pop = smoothstep(orn.hang_time, orn.hang_time + 0.30, t)
    # Dissolve gracefully with height during the snow flurry
    height_frac = clamp((TREE_BASE_Y - orn.y) / (TREE_BASE_Y - TREE_TOP_Y))
    d0 = 37.9 + height_frac * 1.1
    d1 = d0 + 1.4
    fade = 1.0 - smoothstep(d0, d1, t)
    return pop * fade


def garland_visibility(g: Garland, u: float, t: float) -> float:
    """Visibility of point u along garland g at time t; exact 0.0 at seam."""
    t = t % LOOP
    if t < g.sweep_start:
        return 0.0
    local_t = g.sweep_start + u * (g.sweep_end - g.sweep_start)
    if t < local_t:
        return 0.0
    grow = smoothstep(local_t, local_t + 0.22, t)
    d0 = 38.0 + g.index * 0.25
    d1 = d0 + 1.5
    fade = 1.0 - smoothstep(d0, d1, t)
    return grow * fade


def star_intensity(t: float) -> float:
    """Brightness of the eight-pointed crowning star in [0, 1]. Exact 0 at seam."""
    t = t % LOOP
    if t < T_STAR_IGNITE:
        return 0.0
    ignite = smoothstep(T_STAR_IGNITE, T_STAR_IGNITE + 0.45, t)
    # Condenses smoothly back into the departing spark between 39.2 and 40.3 s
    condense = 1.0 - smoothstep(39.2, 40.3, t)
    return ignite * condense


def light_wave_y(t: float) -> float | None:
    """Y position of the golden light wave cascading down the tree after star ignition."""
    t = t % LOOP
    if t < T_STAR_IGNITE or t > T_STAR_IGNITE + 3.2:
        return None
    u = (t - T_STAR_IGNITE) / 3.2
    return TREE_TOP_Y + (TREE_BASE_Y + 24.0 - TREE_TOP_Y) * (u ** 0.85)


def aurora_intensity(t: float) -> float:
    """Pastel winter aurora ribbons in the upper sky during Acts 3-4. Exact 0 at seam."""
    t = t % LOOP
    if t < T_STAR_IGNITE + 0.3:
        return 0.0
    rise = smoothstep(T_STAR_IGNITE + 0.3, T_STAR_IGNITE + 3.0, t)
    fall = 1.0 - smoothstep(37.6, 40.8, t)
    return rise * fall


# ---------------------------------------------------------------------------
# Continuous periodic spark trajectory (mathematically seamless across 42->0)
# ---------------------------------------------------------------------------

def _catmull(p0: tuple[float, float], p1: tuple[float, float],
             p2: tuple[float, float], p3: tuple[float, float],
             u: float) -> tuple[float, float]:
    u2 = u * u
    u3 = u2 * u
    x = 0.5 * (
        (2.0 * p1[0])
        + (-p0[0] + p2[0]) * u
        + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * u2
        + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * u3
    )
    y = 0.5 * (
        (2.0 * p1[1])
        + (-p0[1] + p2[1]) * u
        + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * u2
        + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * u3
    )
    return x, y


def spark_state(t: float) -> tuple[float, float, float]:
    """Return (x, y, brightness) of the Star-Builder spark at time t.

    Brightness is 0.0 while the spark has become the crowning star (26.15..39.4 s).
    Crucially, the handoff arc spans t in [39.5, 42.0) -> [0.0, 3.0) as ONE
    unbroken parametric curve s in [0.0, 5.5] so position, velocity, and comet
    trail match to sub-pixel perfection across frame 839 -> frame 0!
    """
    t = t % LOOP

    # Unbroken handoff curve: t in [39.5, 42.0) maps to s in [0.0, 2.5),
    # and t in [0.0, 3.0) maps to s in [2.5, 5.5).
    if t >= T_STAR_DETACH or t < T_WEAVE_START:
        s = (t - T_STAR_DETACH) if t >= T_STAR_DETACH else (LOOP - T_STAR_DETACH + t)
        # s in [0.0, 5.5]: detaches from crown (60, 34), sweeps wide right & down,
        # arcs gracefully across center at s=2.5 (t=0.0, frame 0 hook!), and
        # arrives at bottom-left of Tier 0 (22, 166) at s=5.5 (t=3.0).
        u = s / 5.5
        # Smooth S-curve descending from crown to bottom-left bough
        # At t=0.0 (u=2.5/5.5 = 0.4545), spark is prominently mid-right sweeping down!
        x = TREE_CX + 38.0 * math.sin(u * math.pi * 1.65) - 38.0 * smoothstep(0.62, 1.0, u)
        y = 34.0 + 132.0 * (u ** 1.08) + 8.0 * math.sin(u * math.pi * 2.0)
        # Smooth fade-in as spark detaches from the condensing star at s in [0, 0.5]
        bright = smoothstep(0.0, 0.45, s)
        return x, y, bright

    # Act 1 (3.0..12.0 s): Weaving the 6 pine tiers in lively upward figure-S sweeps
    if t < T_WEAVE_END:
        rel = t - T_WEAVE_START
        ti = min(5, int(rel / 1.5))
        tier = TIERS[ti]
        u = (rel - ti * 1.5) / 1.5
        # Alternate left->right and right->left across tiers
        direction = 1.0 if (ti % 2 == 0) else -1.0
        sweep = -1.0 + 2.0 * u if direction > 0 else 1.0 - 2.0 * u
        w = tier.half_w_bot * (1.0 - 0.32 * u)
        x = TREE_CX + sweep * w
        y = tier.y_bot - (tier.y_bot - tier.y_top) * u + 4.5 * math.sin(u * math.pi * 3.0)
        return x, y, 1.0

    # Act 2A (12.0..18.0 s): Darting between the 16 jewel ornaments
    if t < T_ORN_END:
        # Smoothly visit each ornament right on its hang_time
        pts = [(TREE_CX + 12.0, 48.0)] + [(o.x, o.y) for o in ORNAMENTS] + [(GARLANDS[0].x0, GARLANDS[0].y0)]
        times = [11.95] + [o.hang_time for o in ORNAMENTS] + [18.0]
        seg = 0
        for i in range(len(times) - 1):
            if times[i] <= t <= times[i + 1]:
                seg = i
                break
        u = clamp((t - times[seg]) / max(1e-6, times[seg + 1] - times[seg]))
        p0 = pts[max(0, seg - 1)]
        p1 = pts[seg]
        p2 = pts[seg + 1]
        p3 = pts[min(len(pts) - 1, seg + 2)]
        x, y = _catmull(p0, p1, p2, p3, u)
        return x, y, 1.0

    # Act 2B (18.0..22.5 s): Sweeping the 5 golden fairy-light garlands
    if t < T_GARLAND_END:
        rel = t - T_GARLAND_START
        gi = min(4, int(rel / 0.9))
        g = GARLANDS[gi]
        u = clamp((rel - gi * 0.9) / 0.9)
        x, y = garland_point(g, u)
        return x, y, 1.0

    # Act 3A (22.5..25.5 s): Tight ascending golden spiral loops up to the crown
    if t < T_PAUSE_START:
        u = (t - T_ASCENT_START) / (T_PAUSE_START - T_ASCENT_START)
        turns = 3.25
        angle = u * turns * 2.0 * math.pi
        radius = (1.0 - u) * 32.0 + 1.5
        x = TREE_CX + math.cos(angle) * radius
        y = 148.0 * (1.0 - u) + 34.0 * u
        return x, y, 1.0

    # Act 3B (25.5..26.0 s): Breathless hover right at the crown tip
    if t < T_STAR_IGNITE:
        u = (t - T_PAUSE_START) / (T_STAR_IGNITE - T_PAUSE_START)
        pulse = 1.0 + 0.35 * math.sin(u * math.pi)
        return TREE_CX, 34.0 - 1.5 * u, pulse

    # Spark dissolves into the bursting crowning star (26.0..26.25 s)
    if t < T_STAR_IGNITE + 0.25:
        u = (t - T_STAR_IGNITE) / 0.25
        return TREE_CX, 32.5, 1.0 - u

    # During full festive glow (26.25..39.5 s), spark IS the crowning star
    return TREE_CX, 32.5, 0.0


# ---------------------------------------------------------------------------
# Musical Score: 28-bar upbeat G Major Winter Waltz (3/4, 120 BPM)
# ---------------------------------------------------------------------------

# Tuple format: (label, bass_midi, [pad_midis])
# Warm cello-register bass (G2-E3, 98-165 Hz) + open luminous voicings.
CHORDS: tuple[tuple[str, int, tuple[int, ...]], ...] = (
    # Bars 0-1: Instant Hook (returning spark)
    ("Gmaj7",  43, (67, 71, 74, 78)),   # Bar 0
    ("D/F#",   42, (66, 69, 74, 76)),   # Bar 1
    # Bars 2-7: Act 1 — Weaving the 6 pine tiers
    ("Gmaj7",  43, (67, 71, 74, 78)),   # Bar 2 (Tier 0)
    ("Em9",    40, (67, 71, 74, 78)),   # Bar 3 (Tier 1)
    ("Cmaj9",  48, (64, 67, 71, 74)),   # Bar 4 (Tier 2)
    ("D6/9",   50, (66, 69, 71, 76)),   # Bar 5 (Tier 3)
    ("Gmaj9",  43, (67, 71, 74, 78)),   # Bar 6 (Tier 4)
    ("Em7",    40, (67, 71, 74, 76)),   # Bar 7 (Tier 5)
    # Bars 8-11: Act 2A — Hanging the 16 ornaments
    ("Cmaj7",  48, (64, 67, 71, 76)),   # Bar 8
    ("D7",     50, (66, 69, 72, 74)),   # Bar 9
    ("Bm7",    47, (66, 71, 74, 78)),   # Bar 10
    ("Em7",    40, (67, 71, 74, 76)),   # Bar 11
    # Bars 12-14: Act 2B — Sweeping the 5 golden garlands
    ("Am9",    45, (64, 67, 71, 76)),   # Bar 12
    ("D9",     50, (66, 69, 72, 76)),   # Bar 13
    ("Gmaj9",  43, (67, 71, 74, 78)),   # Bar 14
    # Bars 15-16: Act 3A — Spiral ascent & anticipation
    ("Am9",    45, (64, 67, 71, 76)),   # Bar 15
    ("D9sus4", 50, (67, 69, 72, 76)),   # Bar 16 (lifts right into pause!)
    # Bars 17-20: Act 3B — Crowning Star Climax & Golden Cascade!
    ("Gmaj9",  43, (67, 71, 74, 78)),   # Bar 17 (IGNITION on beat 1 = 26.0 s!)
    ("Em9",    40, (67, 71, 74, 78)),   # Bar 18
    ("Cmaj9",  48, (64, 67, 71, 76)),   # Bar 19
    ("D6/9",   50, (66, 69, 71, 76)),   # Bar 20
    # Bars 21-24: Act 4A — Full Festive Glow (emotional payoff)
    ("Gmaj9",  43, (67, 71, 74, 78)),   # Bar 21
    ("Bm7",    47, (66, 71, 74, 78)),   # Bar 22
    ("Cmaj9",  48, (64, 67, 71, 76)),   # Bar 23
    ("D6/9",   50, (66, 69, 71, 76)),   # Bar 24
    # Bars 25-27: Act 4B — Golden Snow Flurry & Seamless Cadence into Bar 0
    ("Em9",    40, (67, 71, 74, 78)),   # Bar 25
    ("Am9",    45, (64, 67, 71, 76)),   # Bar 26
    ("D13",    50, (66, 69, 72, 76)),   # Bar 27 -> resolves seamlessly to Bar 0 Gmaj7!
)

# G major pentatonic / Lydian-sparkle scale for celesta & glockenspiel runs
G_SCALE: tuple[int, ...] = (67, 69, 71, 74, 76, 78, 79, 81, 83, 86, 88, 91)


@dataclass(frozen=True)
class NoteEvent:
    """One timed musical event in the shared score."""
    time: float
    dur: float
    midi: int
    vel: float
    pan: float
    voice: str   # "celesta", "glock", "bass", "bell"


def build_events() -> list[NoteEvent]:
    """Generate the complete deterministic list of note events for the 42 s loop."""
    events: list[NoteEvent] = []

    # 1. Warm pizzicato bass on beat 1 (and gentle fifth pickup on beat 3 in chorus)
    for bar, (_, bass_midi, _) in enumerate(CHORDS):
        t0 = bar * BAR_SEC
        # Pause beat 0 of Bar 17 (25.5 s) for the breathless hover before ignition!
        if bar == 17:
            events.append(NoteEvent(t0 + BEAT_SEC, 0.95, bass_midi, 0.95, 0.0, "bass"))
        else:
            vel = 0.72 if bar < 17 else (0.86 if bar < 25 else 0.70)
            events.append(NoteEvent(t0, 0.85, bass_midi, vel, 0.0, "bass"))
            if 17 <= bar <= 24:
                events.append(NoteEvent(t0 + 2.0 * BEAT_SEC, 0.42, bass_midi + 7, 0.42, 0.0, "bass"))

    # 2. Sparkling celesta waltz melody across all 28 bars
    # (bar, beat_offset, dur, midi, vel)
    melody: list[tuple[int, float, float, int, float]] = [
        # Bars 0-1: Instant Hook (returning spark curving down)
        (0, 0.0, 0.9, 79, 0.76), (0, 1.0, 0.5, 78, 0.62), (0, 2.0, 0.6, 74, 0.68),
        (1, 0.0, 0.9, 76, 0.72), (1, 1.0, 0.5, 74, 0.60), (1, 2.0, 0.6, 71, 0.66),
        # Bars 2-7: Act 1 — Ascending playful waltz as tiers weave
        (2, 0.0, 0.8, 74, 0.72), (2, 1.0, 0.5, 76, 0.65), (2, 2.0, 0.5, 79, 0.74),
        (3, 0.0, 0.9, 78, 0.74), (3, 1.5, 0.5, 74, 0.64), (3, 2.0, 0.5, 71, 0.68),
        (4, 0.0, 0.8, 76, 0.76), (4, 1.0, 0.5, 79, 0.72), (4, 2.0, 0.5, 83, 0.80),
        (5, 0.0, 1.0, 81, 0.78), (5, 1.5, 0.5, 78, 0.66), (5, 2.0, 0.5, 74, 0.68),
        (6, 0.0, 0.8, 79, 0.78), (6, 1.0, 0.5, 81, 0.72), (6, 2.0, 0.5, 83, 0.82),
        (7, 0.0, 1.1, 86, 0.80), (7, 2.0, 0.5, 83, 0.72),
        # Bars 8-11: Light supportive waltz under the 16 ornament chimes
        (8, 0.0, 1.1, 76, 0.58), (8, 2.0, 0.5, 79, 0.55),
        (9, 0.0, 1.1, 78, 0.58), (9, 2.0, 0.5, 81, 0.55),
        (10, 0.0, 1.1, 78, 0.58), (10, 2.0, 0.5, 83, 0.58),
        (11, 0.0, 1.1, 79, 0.60), (11, 2.0, 0.5, 83, 0.60),
        # Bars 12-14: Sweeping garland waltz
        (12, 0.0, 0.9, 81, 0.76), (12, 1.0, 0.5, 79, 0.68), (12, 2.0, 0.5, 76, 0.70),
        (13, 0.0, 0.9, 78, 0.76), (13, 1.0, 0.5, 81, 0.72), (13, 2.0, 0.5, 86, 0.80),
        (14, 0.0, 1.2, 83, 0.82), (14, 2.0, 0.5, 79, 0.72),
        # Bars 15-16: Rising anticipation spiral
        (15, 0.0, 0.6, 81, 0.78), (15, 1.0, 0.5, 83, 0.80), (15, 2.0, 0.5, 84, 0.82),
        (16, 0.0, 0.6, 86, 0.85), (16, 1.0, 0.5, 88, 0.88), (16, 2.0, 0.5, 90, 0.90),
        # Bar 17: Beat 0 breathless pause -> Beat 1 CROWNING STAR IGNITION!
        (17, 1.0, 1.4, 91, 0.96), (17, 2.0, 0.6, 86, 0.84),
        # Bars 18-24: Big Joyful Chorus & Full Festive Glow
        (18, 0.0, 0.9, 83, 0.88), (18, 1.0, 0.5, 86, 0.82), (18, 2.0, 0.5, 91, 0.90),
        (19, 0.0, 1.0, 88, 0.88), (19, 1.5, 0.5, 86, 0.78), (19, 2.0, 0.5, 83, 0.82),
        (20, 0.0, 1.0, 86, 0.88), (20, 1.0, 0.5, 83, 0.78), (20, 2.0, 0.5, 81, 0.82),
        (21, 0.0, 1.0, 83, 0.88), (21, 1.0, 0.5, 86, 0.82), (21, 2.0, 0.5, 91, 0.92),
        (22, 0.0, 1.0, 90, 0.86), (22, 1.5, 0.5, 86, 0.78), (22, 2.0, 0.5, 83, 0.80),
        (23, 0.0, 1.0, 88, 0.86), (23, 1.0, 0.5, 86, 0.78), (23, 2.0, 0.5, 83, 0.80),
        (24, 0.0, 1.1, 81, 0.84), (24, 2.0, 0.5, 83, 0.78),
        # Bars 25-27: Swirling golden snow handoff — continuous warm resolution into Bar 0!
        (25, 0.0, 0.9, 83, 0.78), (25, 1.0, 0.5, 79, 0.70), (25, 2.0, 0.5, 76, 0.72),
        (26, 0.0, 0.9, 79, 0.76), (26, 1.0, 0.5, 76, 0.68), (26, 2.0, 0.5, 74, 0.70),
        (27, 0.0, 0.8, 76, 0.74), (27, 1.0, 0.5, 78, 0.74), (27, 2.0, 0.6, 81, 0.76),
    ]
    for bar, beat, dur, midi, vel in melody:
        t = bar * BAR_SEC + beat * BEAT_SEC
        sx, _, _ = spark_state(t)
        events.append(NoteEvent(t, dur, midi, vel, x_to_pan(sx) * 0.5, "celesta"))

    # 3. Weaving tier sparkle arpeggios (Bars 2-7), stereo-panned with spark X!
    for tier in TIERS:
        for step in range(6):
            t = tier.weave_start + step * 0.25
            sx, _, _ = spark_state(t)
            midi = G_SCALE[min(len(G_SCALE) - 1, tier.index + step)]
            events.append(NoteEvent(t, 0.55, midi, 0.44, x_to_pan(sx), "glock"))

    # 4. Sixteen jewel ornament chimes — exact frame & stereo pan of each ornament!
    for orn in ORNAMENTS:
        events.append(NoteEvent(orn.hang_time, 0.95, orn.midi, 0.78, x_to_pan(orn.x), "glock"))
        events.append(NoteEvent(orn.hang_time + 0.02, 0.85, orn.midi - 12, 0.42, x_to_pan(orn.x) * 0.6, "celesta"))

    # 5. Five golden garland sweeps — shimmering glockenspiel runs
    for g in GARLANDS:
        for k in range(6):
            u = k / 5.0
            t = g.sweep_start + u * (g.sweep_end - g.sweep_start)
            gx, _ = garland_point(g, u)
            midi = G_SCALE[min(len(G_SCALE) - 1, g.index + k + 1)]
            events.append(NoteEvent(t, 0.55, midi, 0.48, x_to_pan(gx), "glock"))

    # 6. Rising spiral glockenspiel shimmer (Bars 15-16)
    for k in range(12):
        t = T_ASCENT_START + k * 0.25
        sx, _, _ = spark_state(t)
        midi = G_SCALE[k % len(G_SCALE)] + (12 if k >= 6 else 0)
        events.append(NoteEvent(t, 0.45, min(96, midi), 0.40 + 0.03 * k, x_to_pan(sx), "glock"))

    # 7. Crowning Star Ignition Cascade (26.0..28.4 s) — lush Gmaj9 harp/glock shower!
    cascade_notes = (91, 90, 86, 83, 79, 78, 74, 71, 74, 78, 79, 83, 86, 90, 91, 95)
    for k, midi in enumerate(cascade_notes):
        t = T_STAR_IGNITE + k * 0.12
        pan = math.sin(k * 0.8) * 0.62
        events.append(NoteEvent(t, 1.25, midi, 0.66 - 0.015 * k, pan, "glock"))

    # 8. Festive sleigh-bell / winter chime pulse on waltz beats 2 & 3
    for bar in range(BARS):
        if bar == 17:
            # Ignite sleigh bells right on the star burst (beat 1) and beat 2
            events.append(NoteEvent(bar * BAR_SEC + BEAT_SEC, 0.35, 96, 0.72, 0.0, "bell"))
            events.append(NoteEvent(bar * BAR_SEC + 2.0 * BEAT_SEC, 0.25, 96, 0.52, 0.25, "bell"))
            continue
        vel = 0.28 if bar < 8 else (0.38 if bar < 17 else (0.56 if bar < 25 else 0.32))
        events.append(NoteEvent(bar * BAR_SEC + BEAT_SEC, 0.22, 96, vel, -0.22, "bell"))
        events.append(NoteEvent(bar * BAR_SEC + 2.0 * BEAT_SEC, 0.20, 96, vel * 0.82, 0.22, "bell"))

    events.sort(key=lambda e: e.time)
    return events


EVENTS: tuple[NoteEvent, ...] = tuple(build_events())


if __name__ == "__main__":
    print(f"The Star-Builder's Tree — {COLS}x{ROWS} portrait, {FPS} fps, {FRAMES} frames ({LOOP:.1f} s)")
    print(f"Tiers: {len(TIERS)}, Ornaments: {len(ORNAMENTS)}, Garlands: {len(GARLANDS)}, Note events: {len(EVENTS)}")
    s0 = spark_state(0.0)
    s_end = spark_state(LOOP - 1.0 / FPS)
    print(f"Spark seam check: frame {FRAMES-1} -> ({s_end[0]:.2f}, {s_end[1]:.2f}, b={s_end[2]:.2f}) | frame 0 -> ({s0[0]:.2f}, {s0[1]:.2f}, b={s0[2]:.2f})")
