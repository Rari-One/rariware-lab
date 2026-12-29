"""The single score for Brass Cascade: pegboard tuning, marble paths and groove.

Both the renderer (cascade.py) and the synthesizer (sound.py) read from this
module. Every marble follows exact projectile parabolas between staggered brass
chime pins, landing on each pin on the exact frame its vibraphone/bell note
sounds, with pitch and stereo pan mapped left-to-right across the board.

    python score.py              # print the composed marbles and bounce count
    python score.py --seed 42    # preview a different seeded cascade

Standard library only. Writes no files and uses no network.
"""
import argparse
import math
import random
from dataclasses import dataclass

FPS = 30
FRAMES = 720
LOOP = FRAMES / FPS          # 24.0 seconds
SAMPLE_RATE = 48000

BPM = 100
BEAT_SEC = 60.0 / BPM        # 0.60 s per beat = 18 frames (exact integer)
HOP_SEC = BEAT_SEC / 2.0     # 0.30 s per eighth-note bounce = 9 frames (exact!)
BAR_SEC = BEAT_SEC * 4.0     # 2.40 s per 4/4 bar = 72 frames
BARS = 10                    # 10 bars = 24.0 seconds

DEFAULT_SEED = 11

# Pegboard layout in Braille-dot coordinates (120 x 212 canvas, centered at x=60).
# Entire frame, 7 peg rows and bottom resonators stay inside the 9:16 phone
# safe zone (top 12% = y<26, bottom 20% = y>169, right 12% = x>105).
BOARD_CX = 60.0
PEG_DX = 14.0                # horizontal spacing between adjacent pegs in a row
PEG_DY = 16.0                # vertical drop between rows
ROW0_Y = 46.0                # y of top peg row
HOPPER_Y = 32.0              # release chute above row 0
CHUTE_Y = 154.0              # bottom brass resonator tubes (y=154..166)
ROWS = 7                     # 7 peg rows (0..6) plus 1 resonator catch = 8 notes/marble
GRAVITY = 720.0              # dots / s^2 for lively parabolic hops

# 11 horizontal peg columns (col index 0..10 -> x = 25..95 in steps of 7).
# Even rows use columns 1, 3, 5, 7, 9 (5 pegs); odd rows use 0, 2, 4, 6, 8, 10 (6 pegs).
# Tuned left-to-right on G major pentatonic across two octaves (like a xylophone).
COL_MIDI = [67, 69, 71, 74, 76, 79, 81, 83, 86, 88, 91]  # G4 .. G6

# Ten-bar warm G-major / E-minor progression with cello-register bass roots (E2-D3).
# Every voicing contains the exact chord tones named by its symbol.
# Tuple format: (label, bass_midi, [pad_voice_midis])
CHORDS = [
    ("Gmaj9",  43, [66, 69, 71, 74]),   # Bar 1: G2  | F#4 A4 B4 D5  (solo gold marble)
    ("Em9",    40, [62, 66, 67, 71]),   # Bar 2: E2  | D4 F#4 G4 B4  (solo completes)
    ("Cmaj9",  48, [64, 67, 71, 74]),   # Bar 3: C3  | E4 G4 B4 D5   (canon enters)
    ("D6/9",   50, [64, 66, 69, 71]),   # Bar 4: D3  | E4 F#4 A4 B4  (two marbles weaving)
    ("Gmaj9",  43, [66, 69, 71, 74]),   # Bar 5: G2  | F#4 A4 B4 D5  (three-voice rhythm)
    ("Em9",    40, [62, 66, 67, 71]),   # Bar 6: E2  | D4 F#4 G4 B4  (cascade opens)
    ("Cmaj9",  48, [64, 67, 71, 74]),   # Bar 7: C3  | E4 G4 B4 D5   (full polyrhythmic shower)
    ("Am9",    45, [60, 64, 67, 71]),   # Bar 8: A2  | C4 E4 G4 B4   (bright climax)
    ("D9sus4", 50, [64, 67, 72, 74]),   # Bar 9: D3  | E4 G4 C5 D5   (thinning back to one)
    ("Gmaj9",  43, [66, 69, 71, 74]),   # Bar 10: G2 | F#4 A4 B4 D5  (final chime & lift reset)
]

# Five luminous marble finishes: (name, core_rgb, trail_rgb).
MARBLE_STYLES = [
    ("gold",      (255, 228, 126), (228, 152, 52)),
    ("turquoise", (112, 242, 224), (48, 162, 168)),
    ("coral",     (255, 148, 134), (212, 78, 82)),
    ("ivory",     (252, 246, 226), (186, 174, 152)),
    ("amber",     (255, 186, 84),  (204, 108, 40)),
]


@dataclass(frozen=True)
class Bounce:
    """One exact peg or resonator impact."""
    time: float         # impact time in seconds (wrapped into [0, LOOP))
    row: int            # 0..6 for peg rows, 7 for bottom resonator tube
    col: int            # column index 0..10
    x: float            # Braille-dot x
    y: float            # Braille-dot y
    midi: int           # MIDI pitch
    pan: float          # stereo pan in [-0.65, +0.65]
    velocity: float     # strike loudness in [0.45, 1.0]
    color: tuple        # marble RGB color


@dataclass(frozen=True)
class Marble:
    """One marble's complete journey from hopper drop through 7 pegs to bottom catch."""
    drop_time: float    # when the marble leaves the upper hopper
    style: str
    color: tuple
    trail: tuple
    bounces: tuple      # tuple of 8 Bounce events (rows 0..6 + resonator 7)


def hz(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def col_x(col):
    """Screen x in Braille dots for peg column index 0..10 (col 5 == center 60)."""
    return BOARD_CX + (col - 5) * (PEG_DX * 0.5)


def row_y(row):
    """Screen y in Braille dots for row 0..6, or CHUTE_Y for row 7."""
    return CHUTE_Y if row >= ROWS else (ROW0_Y + row * PEG_DY)


def peg_positions():
    """Return all (row, col, x, y) brass pins on the diamond pegboard."""
    pegs = []
    for r in range(ROWS):
        cols = range(1, 10, 2) if (r % 2 == 0) else range(0, 11, 2)
        for c in cols:
            pegs.append((r, c, col_x(c), row_y(r)))
    return pegs


def arc_pos(x0, y0, x1, y1, dt, dur=HOP_SEC):
    """Exact parabolic position under constant GRAVITY from (x0,y0) to (x1,y1) in dur."""
    vx = (x1 - x0) / dur
    vy = (y1 - y0 - 0.5 * GRAVITY * dur * dur) / dur
    return x0 + vx * dt, y0 + vy * dt + 0.5 * GRAVITY * dt * dt


def compose(seed=DEFAULT_SEED):
    """Compose the 10-bar polyrhythmic marble cascade (22 marbles, 176 bounces)."""
    rng = random.Random(seed)

    # Release schedule in beats (40 beats total = 24.0 s @ 100 BPM).
    # Builds from a solo melody -> staggered canons -> shimmering cascade -> solo return.
    # Tuple: (drop_beat, start_col_even, style_index, base_velocity)
    schedule = [
        # Act I: Solo gold marble (bars 1-2)
        (0.0,   5, 0, 0.92),
        (4.0,   5, 0, 0.88),
        # Act II: Canon (bars 3-5)
        (8.0,   3, 1, 0.86),
        (9.5,   7, 0, 0.78),
        (12.0,  5, 2, 0.86),
        (13.5,  3, 1, 0.76),
        (16.0,  7, 0, 0.88),
        (17.0,  3, 3, 0.74),
        (18.5,  5, 2, 0.80),
        # Act III: The Cascade (bars 6-8)
        (20.0,  5, 0, 0.92),
        (21.0,  3, 1, 0.78),
        (22.0,  7, 2, 0.82),
        (23.0,  5, 4, 0.76),
        (24.0,  3, 3, 0.90),
        (25.0,  7, 0, 0.80),
        (26.0,  5, 1, 0.84),
        (27.0,  3, 2, 0.74),
        (28.0,  7, 4, 0.88),
        (29.0,  5, 0, 0.78),
        (30.5,  3, 1, 0.82),
        # Act IV: Return to one (bars 9-10)
        (32.5,  5, 3, 0.84),
        (35.5,  5, 0, 0.90),
    ]

    marbles = []
    for drop_beat, start_col, style_idx, base_vel in schedule:
        drop_t = drop_beat * BEAT_SEC
        style_name, core_rgb, trail_rgb = MARBLE_STYLES[style_idx % len(MARBLE_STYLES)]

        col = start_col
        bounces = []
        for r in range(ROWS + 1):
            t_hit = (drop_t + (r + 1) * HOP_SEC) % LOOP
            x = col_x(col)
            y = row_y(r)
            pan = max(-0.65, min(0.65, (col - 5) / 5.0 * 0.65))
            # Resonator catch at row 7 plays an octave lower for a warm marimba anchor.
            midi = COL_MIDI[col] - (12 if r == ROWS else 0)
            vel = base_vel * (0.95 if r in (0, ROWS) else (0.76 + 0.16 * rng.random()))
            bounces.append(Bounce(
                time=round(t_hit, 4),
                row=r,
                col=col,
                x=x,
                y=y,
                midi=midi,
                pan=round(pan, 3),
                velocity=round(min(1.0, vel), 3),
                color=core_rgb,
            ))

            # Choose left (-1) or right (+1) step to next staggered row, staying in [0, 10].
            if r < ROWS:
                choices = []
                if col > 0:
                    choices.append(-1)
                if col < 10:
                    choices.append(1)
                # Slight pull toward center so marbles dance across the whole board.
                if len(choices) == 2:
                    p_right = 0.50 - 0.06 * (col - 5)
                    step = 1 if rng.random() < p_right else -1
                else:
                    step = choices[0]
                col += step

        marbles.append(Marble(
            drop_time=round(drop_t, 4),
            style=style_name,
            color=core_rgb,
            trail=trail_rgb,
            bounces=tuple(bounces),
        ))

    return marbles


def all_bounces(marbles):
    """Flatten every marble's bounces into a single time-sorted list."""
    out = [b for m in marbles for b in m.bounces]
    out.sort(key=lambda b: b.time)
    return out


def main():
    parser = argparse.ArgumentParser(description="Inspect the Brass Cascade score.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    marbles = compose(args.seed)
    bounces = all_bounces(marbles)
    print(f"Brass Cascade score (seed={args.seed}): {len(marbles)} marbles, "
          f"{len(bounces)} bounces in {LOOP:.1f} s ({BPM} BPM)")
    for m in marbles[:6]:
        cols = "->".join(str(b.col) for b in m.bounces)
        print(f"  drop {m.drop_time:5.2f}s  {m.style:9s}  cols {cols}")


if __name__ == "__main__":
    main()
