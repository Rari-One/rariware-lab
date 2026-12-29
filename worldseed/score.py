"""The single score for Worldseed: 60-second, 6-act mythic cycle in D major.

Both the HD vertical renderer (worldseed.py) and the orchestral synthesizer
(sound.py) read from this module. Every heartbeat sends a glowing sap pulse up
the braided trunk; every ostinato arpeggio sparks blossoms and celestial glints;
a 0.45 s breath hush at 34.05 s sets up the Act IV Cosmic Bloom at 34.50 s;
Act V (42.0-51.0 s) strips back to solo cello and weeping harp as the crown
withers into drifting amber stardust; and one final rebirth pulse at 51.00 s
births the falling star-seed that returns to the sanctuary on frame 0.

    python score.py              # inspect acts, chords, motif and event counts
    python score.py --seed 42    # preview a different seeded constellation

Standard library only. Writes no files and uses no network.
"""
import argparse
import math
import random
from dataclasses import dataclass

FPS = 30
FRAMES = 1800                # Lab Player v0.4 frame ceiling (60 s @ 30 fps)
LOOP = FRAMES / FPS          # 60.0 seconds
SAMPLE_RATE = 48000

BPM = 80
BEAT_SEC = 60.0 / BPM        # 0.75 s per beat
EIGHTH_SEC = BEAT_SEC / 2.0  # 0.375 s per eighth note
BAR_SEC = BEAT_SEC * 4.0     # 3.00 s per 4/4 bar = 90 frames
BARS = 20                    # 20 bars = 60.0 seconds across 6 acts

BREATH_START = 34.05         # 0.45 s dramatic hush before the Cosmic Bloom drop
BLOOM_TIME = 34.50           # Act IV climax: supernova & crown-tip star-blossoms
WITHER_START = 42.00         # Act V: Golden Withering (amber -> rose-ember -> ash)
REBIRTH_HUSH_START = 50.65   # brief hushed inhale on the crown's final ember
REBIRTH_PULSE_TIME = 51.00   # Act VI: Final Rebirth Pulse that launches the seed
SEED_DROP_START = 51.00      # new Worldseed detaches from the heart of the chalice
DEFAULT_SEED = 29

# Six-act D-major / B-minor progression (20 bars = 60.0 s).
# Every voicing contains the exact chord tones named by its symbol.
# Tuple format: (label, bass_midi, [pad_voice_midis], choir_vowel, act_index)
CHORDS = [
    # Act I: The Awakening Seed (0.0 - 9.0 s, bars 1-3)
    ("Dmaj9",  38, [61, 64, 66, 69], "oo", 0),  # Bar 1:  D2  | C#4 E4 F#4 A4
    ("Bm9",    47, [61, 62, 66, 69], "oo", 0),  # Bar 2:  B2  | C#4 D4 F#4 A4
    ("Gmaj9",  43, [62, 66, 69, 71], "oo", 0),  # Bar 3:  G2  | D4 F#4 A4 B4
    # Act II: The Rising Spire (9.0 - 21.0 s, bars 4-7)
    ("Aadd9",  45, [61, 64, 69, 71], "oh", 1),  # Bar 4:  A2  | C#4 E4 A4 B4
    ("F#m9",   42, [61, 64, 68, 69], "oh", 1),  # Bar 5:  F#2 | C#4 E4 G#4 A4
    ("Gmaj9",  43, [62, 66, 69, 71], "oh", 1),  # Bar 6:  G2  | D4 F#4 A4 B4
    ("Aadd9",  45, [61, 64, 69, 71], "oh", 1),  # Bar 7:  A2  | C#4 E4 A4 B4
    # Act III: Piercing the Cloud Sea (21.0 - 30.0 s, bars 8-10)
    ("Em9",    40, [62, 66, 67, 71], "oh", 2),  # Bar 8:  E2  | D4 F#4 G4 B4
    ("A9sus4", 45, [62, 64, 67, 71], "ah", 2),  # Bar 9:  A2  | D4 E4 G4 B4
    ("Dmaj9",  38, [61, 64, 66, 69], "ah", 2),  # Bar 10: D2  | C#4 E4 F#4 A4
    # Act IV: The Cosmic Bloom (30.0 - 42.0 s, bars 11-14)
    ("Bm9",    47, [61, 62, 66, 69], "ah", 3),  # Bar 11: B2  | C#4 D4 F#4 A4 (Roll)
    ("Gmaj9",  43, [62, 66, 69, 71], "ah", 3),  # Bar 12: G2  | D4 F#4 A4 B4 (Bloom @ 34.5 s)
    ("Aadd9",  45, [61, 64, 69, 71], "ah", 3),  # Bar 13: A2  | C#4 E4 A4 B4
    ("Dmaj9",  38, [61, 64, 66, 69], "ah", 3),  # Bar 14: D2  | C#4 E4 F#4 A4
    # Act V: The Golden Withering (42.0 - 51.0 s, bars 15-17)
    ("Bm9",    47, [61, 62, 66, 69], "oh", 4),  # Bar 15: B2  | C#4 D4 F#4 A4
    ("F#m9",   42, [61, 64, 68, 69], "oo", 4),  # Bar 16: F#2 | C#4 E4 G#4 A4
    ("Gmaj9",  43, [62, 66, 69, 71], "oo", 4),  # Bar 17: G2  | D4 F#4 A4 B4 (-> hush)
    # Act VI: The Final Pulse & Rebirth (51.0 - 60.0 s, bars 18-20)
    ("Em9",    40, [62, 66, 67, 71], "oh", 5),  # Bar 18: E2  | D4 F#4 G4 B4 (Rebirth @ 51.0 s)
    ("A9sus4", 45, [62, 64, 67, 71], "oo", 5),  # Bar 19: A2  | D4 E4 G4 B4
    ("Dmaj9",  38, [61, 64, 66, 69], "oo", 5),  # Bar 20: D2  | C#4 E4 F#4 A4 -> Bar 1
]

# Main lyrical motif across Acts I-IV & VI:
# (start_sec, dur_sec, midi, velocity, octave_double)
MELODY = [
    # Act I: intimate awakening call (bars 2-3)
    (4.50,   0.70, 69, 0.46, False),   # A4
    (5.25,   0.70, 71, 0.50, False),   # B4
    (6.00,   2.25, 74, 0.58, False),   # D5
    # Act II: rising spire theme (bars 4-7)
    (9.00,   1.05, 76, 0.66, False),   # E5
    (10.125, 0.35, 74, 0.58, False),   # D5
    (10.50,  1.35, 76, 0.68, False),   # E5
    (12.00,  1.40, 78, 0.74, False),   # F#5
    (13.50,  0.70, 76, 0.66, False),   # E5
    (14.25,  0.70, 78, 0.72, False),   # F#5
    (15.00,  1.80, 81, 0.80, False),   # A5
    (16.875, 0.35, 78, 0.68, False),   # F#5
    (17.25,  0.70, 76, 0.70, False),   # E5
    (18.00,  1.40, 78, 0.76, False),   # F#5
    (19.50,  1.35, 81, 0.80, False),   # A5
    # Act III: piercing the cloud sea (bars 8-10)
    (21.00,  1.40, 79, 0.82, True),    # G5
    (22.50,  0.70, 78, 0.76, True),    # F#5
    (23.25,  0.70, 76, 0.78, True),    # E5
    (24.00,  1.45, 74, 0.80, True),    # D5
    (25.50,  0.70, 76, 0.82, True),    # E5
    (26.25,  0.70, 78, 0.85, True),    # F#5
    (27.00,  2.15, 81, 0.90, True),    # A5
    (29.25,  0.70, 78, 0.82, True),    # F#5
    # Act IV: Cosmic Bloom -> breath hush at 34.05 s -> supernova bloom at 34.50 s!
    (30.00,  1.40, 81, 0.92, True),    # A5
    (31.50,  0.70, 83, 0.92, True),    # B5
    (32.25,  0.70, 81, 0.88, True),    # A5
    (33.00,  0.98, 83, 0.94, True),    # B5 (cuts cleanly for 34.05 s breath!)
    (34.50,  2.15, 86, 1.00, True),    # D6 COSMIC BLOOM DROP
    (36.75,  0.70, 85, 0.94, True),    # C#6
    (37.50,  0.70, 83, 0.90, True),    # B5
    (38.25,  0.70, 81, 0.88, True),    # A5
    (39.00,  2.55, 86, 0.94, True),    # D6 radiant sustained zenith
    # Act VI: tender rebirth lullaby as the new star-seed descends (bars 18-20)
    (51.75,  1.40, 83, 0.74, False),   # B5 (enters just after the 51.0 s rebirth pulse)
    (53.25,  1.40, 81, 0.68, False),   # A5
    (54.75,  1.40, 79, 0.62, False),   # G5
    (56.25,  1.40, 76, 0.56, False),   # E5
    (57.75,  1.85, 74, 0.50, False),   # D5 -> resolves peacefully into Bar 1
]

# Act V (42.0 - 50.6 s): Expressive bittersweet solo cello elegy as the crown withers.
# (start_sec, dur_sec, midi, velocity)
WITHER_CELLO = [
    (42.00, 1.45, 66, 0.78),  # F#4 (sighing over Bm9)
    (43.50, 0.70, 64, 0.70),  # E4
    (44.25, 0.70, 62, 0.68),  # D4
    (45.00, 2.15, 61, 0.76),  # C#4 (aching suspension over F#m9)
    (47.25, 0.70, 64, 0.64),  # E4
    (48.00, 1.45, 62, 0.68),  # D4 (warm autumn surrender over Gmaj9)
    (49.50, 1.10, 59, 0.58),  # B3 (fades gently into the 50.65 s rebirth inhale)
]


@dataclass(frozen=True)
class OstinatoNote:
    """One 8th-note harp/celesta arpeggio pulse (or sparse teardrop in Act V)."""
    time: float
    midi: int
    pan: float
    velocity: float
    sparkle: bool       # True adds high glockenspiel shimmer in Acts III-IV


@dataclass(frozen=True)
class SparkNote:
    """One synchronized visual+musical event across the 6-act life cycle."""
    time: float
    midi: int
    pan: float
    x_norm: float
    y_norm: float
    velocity: float
    kind: str           # "seed" | "blossom" | "aurora" | "star" | "ember" | "comet"


def hz(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x):
    """Quintic Hermite easing with zero 1st and 2nd derivatives at endpoints."""
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def camera_altitude(t):
    """Continuous camera altitude in [0.0 (sanctuary), 1.0 (deep cosmos)]."""
    t = t % LOOP
    if t <= 7.2:
        return 0.0
    if t <= 33.0:
        return smootherstep((t - 7.2) / 25.8)
    if t <= 42.5:
        return 1.0
    if t <= REBIRTH_PULSE_TIME:
        # Gentle contemplative pullback during Act V's Golden Withering.
        return 1.0 - 0.12 * smootherstep((t - 42.5) / (REBIRTH_PULSE_TIME - 42.5))
    if t <= 59.2:
        return 0.88 * (1.0 - smootherstep((t - REBIRTH_PULSE_TIME) / (59.2 - REBIRTH_PULSE_TIME)))
    return 0.0


def growth_progress(t):
    """World-tree growth fraction in [0.0, 1.0]; dissolves after the rebirth pulse."""
    t = t % LOOP
    if t < 1.0:
        return 0.0
    if t <= 30.0:
        return smootherstep((t - 1.0) / 29.0)
    if t <= REBIRTH_PULSE_TIME:
        return 1.0
    return max(0.0, 1.0 - smoothstep((t - REBIRTH_PULSE_TIME) / 6.2))


def bloom_progress(t):
    """Crown-tip star-blossom opening fraction in [0.0, 1.0] (Act IV peak -> Act V fade)."""
    t = t % LOOP
    if t < BLOOM_TIME:
        return 0.0
    if t < BLOOM_TIME + 1.8:
        return smootherstep((t - BLOOM_TIME) / 1.8)
    if t <= WITHER_START:
        return 1.0
    if t <= REBIRTH_PULSE_TIME:
        return max(0.0, 1.0 - smoothstep((t - WITHER_START) / 7.2))
    return 0.0


def wither_progress(t):
    """Golden Withering fraction in [0.0 (radiant), 1.0 (silver-ash ember)] in Act V."""
    t = t % LOOP
    if t <= WITHER_START:
        return 0.0
    if t <= REBIRTH_PULSE_TIME:
        return smootherstep((t - WITHER_START) / (REBIRTH_PULSE_TIME - WITHER_START))
    return 1.0


def star_seed_pos(t):
    """Normalized (x, y) of the newly born star-seed plunging in Act VI (51..60 s)."""
    t = t % LOOP
    cx = 0.46
    if t < SEED_DROP_START:
        return cx, 0.72
    u = smootherstep((t - SEED_DROP_START) / 8.2)
    sway = 0.14 * math.sin(math.tau * 1.5 * u) * math.sin(math.pi * u)
    x = cx + sway
    y = 0.42 + (0.72 - 0.42) * u
    return x, y


def heartbeats():
    """Return (time_sec, strength) of warm heartbeats (also drives climbing sap pulses)."""
    beats = []
    for bar in range(BARS):
        act = CHORDS[bar][4]
        t0 = bar * BAR_SEC
        if act == 0:
            # Intimate lub-dub pulse awakening the seed in Act I.
            beats.append((t0 + 0.00, 0.85))
            beats.append((t0 + 0.48, 0.52))
            beats.append((t0 + 1.50, 0.78))
            beats.append((t0 + 1.98, 0.44))
        elif act in (1, 2):
            # Strong sap-pulse rhythm as the spire climbs through the clouds.
            beats.append((t0 + 0.00, 0.90))
            beats.append((t0 + 1.50, 0.75))
        elif act == 4 and bar in (14, 15):
            # Slowing, fading heartbeat as the tree enters its autumn withering.
            s = 0.56 if bar == 14 else 0.40
            beats.append((t0 + 0.00, s))
            beats.append((t0 + 0.52, s * 0.52))
        elif act == 5 and bar >= 18:
            # Returning quiet pulse as the new seed settles back into the sanctuary.
            s = 0.62 if bar == 18 else 0.74
            beats.append((t0 + 0.00, s))
            beats.append((t0 + 0.48, s * 0.56))
            beats.append((t0 + 1.50, s * 0.72))
    return beats


def compose_ostinato():
    """Build the stereo harp/celesta arpeggio ostinato (driving in II-IV, teardrops in V)."""
    notes = []
    contour = (0, 1, 2, 3, 2, 4, 3, 2)
    pans = (-0.42, -0.22, 0.0, 0.24, 0.44, 0.28, 0.06, -0.18)

    for bar in range(3, 19):  # Bars 4..19 (9.0 s .. 57.0 s)
        _, _, voices, _, act = CHORDS[bar]
        bar_start = bar * BAR_SEC
        ext_voices = list(voices) + [voices[0] + 12]

        if act == 4:
            # Act V (Golden Withering): sparse, falling high harp teardrops.
            for idx, step in enumerate((0, 3, 5)):
                t = bar_start + step * EIGHTH_SEC
                if t >= REBIRTH_HUSH_START - 0.05:
                    continue
                midi = ext_voices[4 - idx] + 12
                vel = 0.44 - 0.06 * (bar - 14)
                notes.append(OstinatoNote(
                    time=round(t, 4), midi=midi, pan=(-0.34, 0.28, -0.16)[idx],
                    velocity=round(max(0.24, vel), 3), sparkle=False,
                ))
            continue

        if act == 5:
            # Act VI (Rebirth): gentle sparkling cascade after the 51.0 s pulse.
            for idx, step in enumerate((2, 4, 6)):
                t = bar_start + step * EIGHTH_SEC
                midi = ext_voices[3 - idx] + (12 if bar == 17 else 0)
                notes.append(OstinatoNote(
                    time=round(t, 4), midi=midi, pan=(0.30, -0.20, 0.14)[idx],
                    velocity=0.46 if bar == 17 else 0.36, sparkle=(bar == 17 and idx == 0),
                ))
            continue

        for step in range(8):
            t = bar_start + step * EIGHTH_SEC
            if BREATH_START <= t < BLOOM_TIME - 0.02:
                continue
            midi = ext_voices[contour[step]]
            if act == 3 and step in (3, 5, 6):
                midi += 12
            vel = 0.76 if step in (0, 4) else 0.56
            if act == 3 and t >= BLOOM_TIME:
                vel = min(1.0, vel * 1.18)
            notes.append(OstinatoNote(
                time=round(t, 4),
                midi=midi,
                pan=pans[step],
                velocity=round(vel, 3),
                sparkle=(act in (2, 3) and step in (0, 5)),
            ))
    return notes


def compose(seed=DEFAULT_SEED):
    """Compose synchronized visual spark/blossom/ember/comet events across 60 seconds."""
    rng = random.Random(seed)
    events = []
    scale = [62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86]
    idx = 4

    for bar in range(BARS):
        _, _, chord_tones, _, act = CHORDS[bar]
        bar_start = bar * BAR_SEC
        kind = ("seed", "blossom", "aurora", "star", "ember", "comet")[act]
        if act == 0:
            slots = [0, 4] if bar == 0 else [0, 3, 6]
        elif act in (1, 2):
            slots = [0, 2, 4, 6]
        elif act == 3:
            slots = [0, 2, 4, 5, 7]
        elif act == 4:
            slots = [0, 4]  # sparse drifting autumn embers
        else:
            slots = [1, 4, 6] if bar < 19 else [0, 3]

        for s_i, slot in enumerate(slots):
            t = bar_start + slot * EIGHTH_SEC
            if t >= LOOP - 0.45:
                continue
            if BREATH_START <= t < BLOOM_TIME - 0.02:
                continue
            if REBIRTH_HUSH_START <= t < REBIRTH_PULSE_TIME - 0.02:
                continue
            if s_i == 0:
                chord_in_scale = [i for i, n in enumerate(scale) if (n % 12) in {c % 12 for c in chord_tones}]
                idx = min(chord_in_scale, key=lambda i: abs(i - idx))
            else:
                target = int(2 + 6.5 * camera_altitude(t))
                step = rng.choice([-1, 1]) if abs(idx - target) <= 1 else (1 if idx < target else -1)
                idx = max(0, min(len(scale) - 1, idx + step))

            midi = scale[idx]
            if kind == "comet":
                x_norm, y_norm = star_seed_pos(t)
                pan = max(-0.55, min(0.55, (x_norm - 0.46) * 2.4))
            else:
                side = -1 if (s_i % 2 == 0) else 1
                x_norm = max(0.16, min(0.78, 0.46 + side * (0.10 + 0.22 * rng.random())))
                y_norm = 0.20 + 0.50 * rng.random()
                pan = max(-0.60, min(0.60, (x_norm - 0.46) * 1.9))

            vel = max(0.38, min(1.0, (0.86 if slot == 0 else 0.66) + rng.uniform(-0.06, 0.06)))
            if kind == "ember":
                vel *= 0.72
            events.append(SparkNote(
                time=round(t, 4), midi=midi, pan=round(pan, 3),
                x_norm=round(x_norm, 3), y_norm=round(y_norm, 3),
                velocity=round(vel, 3), kind=kind,
            ))
    return events


def main():
    parser = argparse.ArgumentParser(description="Inspect the 60-second Worldseed score.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    events = compose(args.seed)
    ost = compose_ostinato()
    hb = heartbeats()
    print(f"Worldseed score (seed={args.seed}): {len(MELODY)} horn notes, "
          f"{len(WITHER_CELLO)} cello elegy notes, {len(ost)} ostinato notes, "
          f"{len(events)} visual sparks, {len(hb)} heartbeats in {LOOP:.1f} s")


if __name__ == "__main__":
    main()
