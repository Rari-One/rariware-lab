"""The single score for Glass & Grain: timing, chords, falling grains and the flip.

Both the renderer (glass_and_grain.py) and the synthesizer (sound.py) read
from this module, so every luminous mineral grain strikes the sand dune on the
exact frame its note sounds, and pans to the side of the cone it rolls down.

    python score.py              # print the composed grains and loop summary
    python score.py --seed 19    # preview a different seeded cascade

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

BPM = 80
BAR_SEC = 60.0 / BPM * 4     # 3.0 seconds per 4/4 bar (90 frames)
BARS = 8                     # 8 bars = 24.0 seconds

# Act boundaries in seconds. The pour runs for 20.4 s; then the hourglass
# pauses briefly and rotates 180 degrees to close the loop seamlessly.
POUR_END = 20.4
FLIP_START = 20.9
FLIP_END = 23.85

DEFAULT_SEED = 17

# E Lydian / C# minor palette: warm, open 4-voice chords with cello-register
# bass roots (E2-C#3, 82-139 Hz) so the low end stays clear without mud.
# Tuple format: (label, bass_midi, [pad_voice_midis])
CHORDS = [
    ("Emaj9",  40, [64, 68, 71, 78]),   # Bar 1: E2  | E4 G#4 B4 F#5
    ("F#6/9",  42, [66, 70, 73, 78]),   # Bar 2: F#2 | F#4 A#4 C#5 F#5
    ("C#m9",   49, [64, 68, 71, 75]),   # Bar 3: C#3 | E4 G#4 B4 D#5
    ("Aadd9",  45, [64, 69, 71, 76]),   # Bar 4: A2  | E4 A4 B4 E5
    ("Emaj9",  40, [64, 68, 71, 78]),   # Bar 5: E2  | E4 G#4 B4 F#5
    ("G#m7",   44, [63, 68, 71, 75]),   # Bar 6: G#2 | D#4 G#4 B4 D#5
    ("Aadd9",  45, [64, 69, 71, 76]),   # Bar 7: A2  | E4 A4 B4 E5
    ("Bsus4",  47, [64, 66, 71, 76]),   # Bar 8: B2  | E4 F#4 B4 E5 (the turn)
]

# E major pentatonic across two octaves for tumbling mineral grains.
SCALE = [64, 66, 68, 71, 73, 76, 78, 80, 83, 85, 88]

# Mineral kinds: (name, brightness/hardness, RGB color).
MINERALS = [
    ("gold",   1.00, (255, 224, 130)),
    ("amber",  0.85, (248, 176, 78)),
    ("rose",   0.90, (242, 152, 138)),
    ("copper", 0.78, (226, 132, 74)),
    ("quartz", 0.95, (255, 244, 214)),
]


@dataclass(frozen=True)
class Grain:
    """One luminous mineral grain that falls through the waist and sings on impact."""
    impact: float       # time in seconds when the grain strikes the dune apex
    midi: int           # MIDI pitch of its struck note
    side: int           # -1 rolls down left slope, +1 rolls down right slope
    pan: float          # stereo pan in [-0.65, +0.65]
    velocity: float     # strike loudness in [0.45, 1.0]
    mineral: str        # mineral label
    color: tuple        # (r, g, b)


def hz(midi):
    """Equal-tempered frequency in hertz for a MIDI note number."""
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def note_name(midi):
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    return f"{names[midi % 12]}{midi // 12 - 1}"


def smoothstep(x):
    """Cubic Hermite easing from 0 to 1 with zero slope at both ends."""
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def flow_rate(t):
    """Relative sand flow rate at time t in [0, LOOP).

    By Beverloo's law, granular flow through a narrow orifice depends on the
    orifice diameter rather than the sand height above it, so the flow stays
    steady for almost the entire pour and only tapers as the last grains clear
    the funnel.
    """
    t = t % LOOP
    if t >= POUR_END:
        return 0.0
    # Smooth start in the first 0.35 s after the flip settles.
    ramp_in = smoothstep(t / 0.35)
    # Taper over the final 1.6 s as the last funnel empties.
    ramp_out = smoothstep((POUR_END - t) / 1.6)
    return ramp_in * ramp_out


def sand_fraction(t):
    """Fraction of sand transferred from the upper bulb to the lower bulb in [0, 1].

    Computed by integrating flow_rate(t) so the transfer matches Beverloo's
    constant-rate pour and pauses cleanly during the 180-degree flip.
    """
    t = t % LOOP
    if t >= POUR_END:
        return 1.0
    # Numerical integral using 120 steps (deterministic and fast).
    steps = 120
    dt_total = POUR_END / steps
    total = sum(flow_rate((i + 0.5) * dt_total) for i in range(steps)) * dt_total
    n = max(1, int(steps * (t / POUR_END)))
    dt = t / n
    part = sum(flow_rate((i + 0.5) * dt) for i in range(n)) * dt
    return min(1.0, part / total)


def flip_angle(t):
    """Rotation angle of the hourglass in radians: 0 during pour, 0 -> pi during turn."""
    t = t % LOOP
    if t <= FLIP_START:
        return 0.0
    if t >= FLIP_END:
        return math.pi
    u = (t - FLIP_START) / (FLIP_END - FLIP_START)
    # Double smoothstep gives a weighty brass inertia at the start and landing.
    return math.pi * smoothstep(smoothstep(u))


def compose(seed=DEFAULT_SEED):
    """Compose the sequence of musical mineral grains for one 24-second loop.

    Uses a mean-reverting random walk on the E major pentatonic scale, anchored
    to the active chord at the start of each bar. During the final bar of the
    pour (bar 7), grains space out cleanly as the upper bulb empties.
    """
    rng = random.Random(seed)
    grains = []

    # Subdivision grid: eighth-notes and dotted-eighth syncopations at 80 BPM.
    eighth = BAR_SEC / 8.0      # 0.375 s
    idx = 4                     # start near C#5 / E5
    last_side = -1

    for bar in range(7):        # bars 0..6 are the pour (0..21 s)
        _, _, chord_tones = CHORDS[bar]
        bar_start = bar * BAR_SEC

        # Pick rhythmic slots within each bar (8 eighth-note slots).
        if bar == 0:
            # Gentle opening: stream lands, then three clear notes.
            slots = [1, 3, 5, 6]
        elif bar == 6:
            # Final grains: slowing down as the funnel empties.
            slots = [0, 2, 4, 6]
        else:
            # Lively, crystalline cascade with varied syncopation.
            patterns = [
                [0, 1, 3, 4, 6, 7],
                [0, 2, 3, 5, 6, 7],
                [0, 1, 2, 4, 5, 7],
                [0, 2, 4, 5, 6, 7],
            ]
            slots = list(patterns[(bar + rng.randrange(len(patterns))) % len(patterns)])
            # Occasionally add a quick grace-grain on a sixteenth subdivision.
            if rng.random() < 0.65:
                slots.append(rng.choice([1.5, 3.5, 5.5]))
            slots.sort()

        for s_i, slot in enumerate(slots):
            t = bar_start + slot * eighth
            if t > POUR_END - 0.15:
                continue

            # Snap first grain of each bar to a chord tone for harmonic clarity.
            if s_i == 0:
                chord_in_scale = [
                    i for i, n in enumerate(SCALE)
                    if (n % 12) in {c % 12 for c in chord_tones}
                ]
                idx = min(chord_in_scale, key=lambda i: abs(i - idx))
            else:
                # Mean-reverting walk toward the luminous middle-upper register.
                pull = 1 if idx < 5 else (-1 if idx > 7 else 0)
                step = rng.choices([-2, -1, 1, 2], weights=[1, 3, 3, 1])[0]
                if rng.random() < 0.35:
                    step = pull if pull != 0 else step
                idx = max(0, min(len(SCALE) - 1, idx + step))

            midi = SCALE[idx]

            # Alternate sides naturally so the dune stays balanced, with slight randomness.
            side = -last_side if rng.random() < 0.72 else last_side
            last_side = side

            # Pan follows the side the grain tumbles down, widened slightly for higher notes.
            spread = 0.28 + 0.32 * (idx / (len(SCALE) - 1))
            pan = side * spread

            # Slight expressive dynamic contour: stronger on downbeats, softer at the tail.
            base_vel = 0.92 if slot == 0 else (0.78 if slot in (2, 4, 6) else 0.64)
            if bar == 6:
                base_vel *= 0.85
            velocity = max(0.45, min(1.0, base_vel + rng.uniform(-0.07, 0.07)))

            mineral_name, _, color = MINERALS[idx % len(MINERALS)]
            grains.append(Grain(
                impact=round(t, 4),
                midi=midi,
                side=side,
                pan=round(pan, 3),
                velocity=round(velocity, 3),
                mineral=mineral_name,
                color=color,
            ))

    return grains


def main():
    parser = argparse.ArgumentParser(description="Inspect the Glass & Grain score.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    grains = compose(args.seed)
    print(f"Glass & Grain score (seed={args.seed}): {len(grains)} grains in {LOOP:.1f} s")
    for g in grains:
        frame = round(g.impact * FPS)
        side_ch = "L" if g.side < 0 else "R"
        print(f"  f{frame:03d}  {g.impact:5.2f}s  {note_name(g.midi):3s}  "
              f"{hz(g.midi):6.1f} Hz  {side_ch} ({g.pan:+.2f})  {g.mineral}")


if __name__ == "__main__":
    main()
