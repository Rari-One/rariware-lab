"""The single score for Sky Lantern: buoyancy ascent, cooling sparks and bamboo flute.

Both the renderer (sky_lantern.py) and the synthesizer (sound.py) read from
this module, so every luminous ember detaches from the lantern flame on the
exact frame its koto-like chime sounds, and pans to match the lantern's drift.

    python score.py              # print the composed sparks and flute notes
    python score.py --seed 29    # preview a different seeded ascent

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

# Act boundaries in seconds.
LIFT_START = 1.2             # flame warms the envelope, then buoyancy lifts off
NEXT_IGNITE = 21.0           # next lantern catches light at the courtyard eaves

DEFAULT_SEED = 23

# Warm F major / D minor nocturnal progression with cello-register bass roots
# (F2-D3, 87-147 Hz) and open 4-voice pad voicings.
# Tuple format: (label, bass_midi, [pad_voice_midis])
CHORDS = [
    ("Fmaj9",  41, [65, 69, 72, 79]),   # Bar 1: F2  | F4 A4 C5 G5  (ignition)
    ("Dm9",    50, [65, 69, 72, 76]),   # Bar 2: D3  | F4 A4 C5 E5  (lift-off)
    ("Bbmaj7", 46, [62, 65, 69, 74]),   # Bar 3: Bb2 | D4 F4 A4 D5  (entering mist)
    ("C6/9",   48, [64, 67, 72, 74]),   # Bar 4: C3  | E4 G4 C5 D5  (warm thermal)
    ("Fmaj9",  41, [65, 69, 72, 79]),   # Bar 5: F2  | F4 A4 C5 G5  (high drift)
    ("Am7",    45, [64, 67, 72, 76]),   # Bar 6: A2  | E4 G4 C5 E5  (above the clouds)
    ("Bbmaj9", 46, [62, 65, 69, 72]),   # Bar 7: Bb2 | D4 F4 A4 C5  (becoming a star)
    ("C9sus4", 48, [65, 67, 72, 74]),   # Bar 8: C3  | F4 G4 C5 D5  (new flame below)
]

# F major pentatonic across two octaves for shedding sparks.
SCALE = [65, 67, 69, 72, 74, 77, 79, 81, 84, 86]

# Four singing bamboo-flute phrases floating over the ascent: (start_sec, dur, midi, vel).
FLUTE_PHRASES = [
    (3.25,  2.35, 77, 0.72),   # F5 as the lantern lifts above the eaves
    (9.10,  2.55, 79, 0.78),   # G5 drifting through the silver mist
    (15.20, 2.50, 81, 0.74),   # A5 climbing into the starry canopy
    (21.15, 2.45, 77, 0.68),   # F5 as the high lantern joins the stars and a new flame lights
]


@dataclass(frozen=True)
class Spark:
    """One glowing ember shed from the burner ring, cooling along a blackbody ramp."""
    time: float         # release time in seconds (exact note onset)
    midi: int           # MIDI pitch
    drift_x: float      # horizontal wind drift in Braille dots per second
    pan: float          # stereo pan in [-0.6, +0.6]
    velocity: float     # pluck loudness in [0.45, 1.0]
    life: float         # glowing lifetime in seconds as it cools to ash


def hz(midi):
    """Equal-tempered frequency in hertz for a MIDI note number."""
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def note_name(midi):
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    return f"{names[midi % 12]}{midi // 12 - 1}"


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lantern_state(t):
    """Return (x_offset, altitude_0_to_1, scale, flame_glow) for the rising hero lantern.

    Models thermal buoyancy: during the first 1.2 s the flame heats the air
    inside the paper envelope; once buoyant lift exceeds weight, the lantern
    accelerates gently upward and settles into a steady terminal climb,
    swaying on a slow thermal breeze while shrinking with perspective.
    """
    t = t % LOOP
    if t < LIFT_START:
        u = 0.0
        warm = smoothstep(t / LIFT_START)
        flame = 0.72 + 0.28 * warm
    else:
        # Buoyant climb from LIFT_START (1.2 s) to LOOP (24.0 s).
        raw = (t - LIFT_START) / (LOOP - LIFT_START)
        # Gentle ease-in as warm air overcomes inertia, then steady terminal rise.
        u = raw * raw * (1.8 - 0.8 * raw) if raw < 0.35 else (0.1862 + (raw - 0.35) * 1.252)
        u = min(1.0, u)
        # Subtle breathing flicker in the burner flame.
        flame = 0.88 + 0.12 * math.sin(math.tau * 7.0 * t / LOOP)

    # Gentle horizontal sway on the evening thermal breeze.
    sway = (
        9.5 * math.sin(math.tau * 1.0 * u + 0.3)
        + 4.0 * math.sin(math.tau * 2.0 * u - 0.6)
    ) * smoothstep(u * 3.0)

    # Perspective shrink as the lantern climbs from courtyard to starry canopy.
    scale = 1.0 / (1.0 + 3.6 * (u ** 1.35))
    return sway, u, scale, flame


def next_lantern_glow(t):
    """Glow intensity in [0, 1] of the next lantern igniting at the courtyard eaves.

    Rises smoothly from NEXT_IGNITE (21.0 s) to 1.0 at LOOP (24.0 s), matching
    the hero lantern's starting state at t = 0.0 s for a seamless loop.
    """
    t = t % LOOP
    if t < NEXT_IGNITE:
        return 0.0
    return smoothstep((t - NEXT_IGNITE) / (LOOP - NEXT_IGNITE))


def compose(seed=DEFAULT_SEED):
    """Compose the seeded sequence of glowing embers shed during the 24-second ascent."""
    rng = random.Random(seed)
    sparks = []
    eighth = BAR_SEC / 8.0      # 0.375 s
    idx = 3                     # start around C5

    for bar in range(BARS):
        _, _, chord_tones = CHORDS[bar]
        bar_start = bar * BAR_SEC

        if bar == 0:
            slots = [2, 4, 6]
        elif bar == 7:
            # Sparse high sparks as the lantern becomes a star and the next ignites.
            slots = [0, 3, 6]
        else:
            patterns = [
                [0, 2, 3, 5, 6],
                [0, 1, 3, 5, 7],
                [0, 2, 4, 5, 7],
                [0, 2, 3, 6, 7],
            ]
            slots = list(patterns[(bar + rng.randrange(len(patterns))) % len(patterns)])

        for s_i, slot in enumerate(slots):
            t = bar_start + slot * eighth
            if t >= LOOP - 0.3:
                continue

            # Snap first spark of each bar to a chord tone.
            if s_i == 0:
                chord_in_scale = [
                    i for i, n in enumerate(SCALE)
                    if (n % 12) in {c % 12 for c in chord_tones}
                ]
                idx = min(chord_in_scale, key=lambda i: abs(i - idx))
            else:
                # Gently climb in register as the lantern ascends higher into the sky.
                target_idx = 3 + int(4.5 * (t / LOOP))
                pull = 1 if idx < target_idx else (-1 if idx > target_idx + 1 else 0)
                step = rng.choices([-2, -1, 1, 2], weights=[1, 3, 3, 1])[0]
                if rng.random() < 0.42 and pull != 0:
                    step = pull
                idx = max(0, min(len(SCALE) - 1, idx + step))

            midi = SCALE[idx]
            sway_x, alt, _, _ = lantern_state(t)
            drift_x = rng.uniform(-7.0, 7.0)
            # Stereo pan tracks the lantern's horizontal sway plus spark drift.
            pan = max(-0.60, min(0.60, (sway_x / 20.0) + (drift_x / 22.0)))

            base_vel = 0.88 if slot == 0 else (0.74 if slot in (2, 4, 6) else 0.62)
            # Softer as the lantern climbs far away into the stars.
            dist_atten = 1.0 - 0.30 * alt
            velocity = max(0.45, min(1.0, base_vel * dist_atten + rng.uniform(-0.06, 0.06)))
            life = rng.uniform(1.15, 1.85)

            sparks.append(Spark(
                time=round(t, 4),
                midi=midi,
                drift_x=round(drift_x, 2),
                pan=round(pan, 3),
                velocity=round(velocity, 3),
                life=round(life, 2),
            ))

    return sparks


def main():
    parser = argparse.ArgumentParser(description="Inspect the Sky Lantern score.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    sparks = compose(args.seed)
    print(f"Sky Lantern score (seed={args.seed}): {len(sparks)} sparks, "
          f"{len(FLUTE_PHRASES)} flute phrases in {LOOP:.1f} s")
    for s in sparks:
        frame = round(s.time * FPS)
        print(f"  f{frame:03d}  {s.time:5.2f}s  {note_name(s.midi):3s}  "
              f"{hz(s.midi):6.1f} Hz  pan={s.pan:+.2f}  life={s.life:.2f}s")


if __name__ == "__main__":
    main()
