"""Kelp Light's score: one 24-second loop, shared by the pictures and the sound.

Every bubble in the picture is a note in the music. A bubble rings as it
breaks free of the seabed, and its pitch is set by its size (the Minnaert
resonance, below). So the score picks a note, physics turns the note into a
bubble radius, and kelp.py draws a bubble of that size at that moment.

    python score.py            # print the loop as a table of bubbles

Standard library only. Nothing here writes files.
"""
import math
import random

SAMPLE_RATE = 48000
FPS = 30
BPM = 80
BEAT = 60 / BPM                  # 0.75 s
BARS = 8
LOOP = BARS * 4 * BEAT           # 24.0 s
FRAMES = round(LOOP * FPS)       # 720 frames
SWELLS = 4                       # ocean swells per loop, one per chord: 6 s each
SEED = 7

# One chord per swell. MIDI note numbers, lowest first; a voicing for a soft pad.
CHORDS = [
    ("Dmaj9", [50, 57, 61, 64, 66]),
    ("Bm9", [47, 54, 57, 61, 62]),
    ("Gmaj9", [43, 50, 54, 57, 59]),
    ("Aadd9", [45, 52, 59, 61, 64]),
]

# The bubbles sing in D major pentatonic (D E F# A B), from D5 to B6.
PENTATONIC = [0, 2, 4, 7, 9]
SCALE = [74 + 12 * octave + step for octave in (0, 1) for step in PENTATONIC]

# Three vents in the seabed, left to right, as grid columns. Lower notes come
# from the left vent and higher notes from the right, like a piano keyboard.
VENTS = [14, 27, 39]

# Rhythms for a two-bar phrase, in eighth notes (16 per phrase).
RHYTHMS = [
    [0, 3, 6, 8, 11, 14],
    [0, 2, 5, 8, 10, 13],
    [0, 4, 6, 9, 12],
    [0, 3, 5, 7, 10, 12, 14],
]


def hz(midi):
    """Equal temperament: A4 (MIDI 69) is 440 Hz, and each semitone is 2^(1/12)."""
    return 440.0 * 2 ** ((midi - 69) / 12)


def minnaert_radius_mm(freq):
    """The radius of an air bubble in water that rings at freq Hz.

    Minnaert (1933): a bubble's air is a spring and the water around it is
    the mass, so it rings at f = (1 / 2 pi r) * sqrt(3 gamma P / rho). Near
    the surface (gamma 1.4 for air, P one atmosphere, rho 1000 kg/m^3) that
    is about f * r = 3.26 m/s. A 1 mm bubble sings at about 3.3 kHz; big
    bubbles sing low.
    """
    return 3.26 / freq * 1000


def rise_seconds(radius_mm):
    """How long a bubble takes to reach the surface in the picture.

    Bigger bubbles rise faster, because buoyancy grows with volume (r^3)
    while drag grows with area (r^2). Scaled to suit a 24-second loop rather
    than real depth.
    """
    return 6.0 - 0.45 * (radius_mm - 1.6)


def compose(seed=SEED):
    """The loop's bubbles: a list of dicts, sorted by time.

    The melody is a seeded walk on the scale that leans back toward the
    middle of its range (a mean-reverting walk), so it wanders without
    drifting to the top or bottom. The first note of each phrase snaps to a
    tone of the chord underneath it. Each phrase ends with a breath: three
    small, high bubbles in quick succession.
    """
    rng = random.Random(seed)
    middle = 3.5                                 # between A5 and B5
    i = round(middle)
    notes = []
    step = BEAT / 2                              # an eighth note
    phrase = LOOP / SWELLS                       # two bars = one chord = one swell
    for p in range(SWELLS):
        rhythm = RHYTHMS[rng.randrange(len(RHYTHMS))]
        for k, eighth in enumerate(rhythm):
            t = p * phrase + eighth * step
            if k == 0:
                # Snap to the nearest scale note that is also in the chord.
                tones = {m % 12 for m in CHORDS[p][1]}
                fits = [j for j, m in enumerate(SCALE) if m % 12 in tones]
                i = min(fits, key=lambda j: abs(j - i))
            else:
                pull = (middle - i) * 0.35           # the lean back to the middle
                i += round(rng.gauss(pull, 1.6))
                i = max(0, min(len(SCALE) - 1, i))
            notes.append((t, SCALE[i], 0.8 if k == 0 else 0.6))
        # The breath: a quick run of three small bubbles, a triplet of
        # sixteenths that ends just before the next phrase.
        top = rng.choice([8, 9])
        for n in range(3):
            t = p * phrase + 15 * step + n * step / 3
            notes.append((t, SCALE[top - n], 0.35))

    bubbles = []
    for t, midi, loud in sorted(notes):
        f = hz(midi)
        r = minnaert_radius_mm(f)
        span = SCALE[-1] - SCALE[0]
        vent = VENTS[min(2, int(3 * (midi - SCALE[0]) / (span + 1)))]
        bubbles.append(dict(t=t, midi=midi, freq=f, radius=r, vent=vent,
                            pan=(vent - 27) / 30, loud=loud, rise=rise_seconds(r),
                            wobble=rng.random() * math.tau))
    return bubbles


if __name__ == "__main__":
    names = "C C# D D# E F F# G G# A A# B".split()
    print("%d bubbles in a %.0f s loop at %d BPM" % (len(compose()), LOOP, BPM))
    print("  time  note    Hz    radius  vent  rise")
    for b in compose():
        name = "%s%d" % (names[b["midi"] % 12], b["midi"] // 12 - 1)
        print("%6.3f  %-4s %6.0f  %4.2f mm  %4d  %.1f s"
              % (b["t"], name, b["freq"], b["radius"], b["vent"], b["rise"]))
