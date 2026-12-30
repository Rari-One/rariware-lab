"""The Terrarium: the shared timeline.

Picture and sound both read their timing from here, so a petal opens on
the same beat that its note sounds. Times are in seconds.

    python score.py      # print the timeline
"""
import math

FPS = 30
BPM = 100
BEAT = 60 / BPM            # 0.6 s
BAR = 4 * BEAT             # 2.4 s
BARS = 20
LOOP = BARS * BAR          # 48 s
FRAMES = int(round(LOOP * FPS))
SAMPLE_RATE = 48000

# The acts, in seconds.
DROP = 0.6                 # the seed lets go
LAND = 2.4                 # it touches the soil
SPROUT = 4.8               # the first green breaks the surface
CLIMB = 9.6                # the stem sets off up the bottle
TOP = 26.4                 # the stem reaches its full height
SIDE_OPEN = 24.0           # the small side bud opens
OPEN = 28.8                # the first petal of the star-lotus
FULL = 33.6                # every petal is open
RELEASE = 40.8             # a new seed lifts out of the heart
HOME = 46.8                # the seed is back under the cork


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ramp(t, a, b):
    """0 before a, 1 after b, a straight line between."""
    return clamp((t - a) / (b - a))


def ease(x):
    """Smoothstep: gentle start and stop."""
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def wave(t, cycles, phase=0.0):
    """A sine that fits a whole number of cycles into the loop."""
    return math.sin(math.tau * (cycles * t / LOOP + phase))


def growth(t):
    """How much of the stem has grown, 0 to 1."""
    if t < CLIMB:
        return 0.14 * ease(ramp(t, SPROUT, CLIMB + 1.5)) / ease(ramp(CLIMB, SPROUT, CLIMB + 1.5))
    u = ramp(t, CLIMB, TOP)
    return 0.14 + 0.86 * (0.75 * u + 0.25 * ease(u))


def time_at(g):
    """Invert growth(): when does the tip reach fraction g?"""
    lo, hi = SPROUT, TOP
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if growth(mid) < g else (lo, mid)
    return hi


# Branches: (where on the stem 0..1, side -1 left / +1 right, length).
# Each starts on the eighth note after the tip passes it.
_BRANCHES = [(0.12, -1, 14), (0.20, 1, 15), (0.33, -1, 15), (0.43, 1, 14), (0.56, 1, 12)]


def _on_grid(t, step=BEAT / 2):
    return math.ceil(t / step - 1e-9) * step


BRANCHES = [dict(at=a, side=s, length=l, t=_on_grid(time_at(a) + 0.2), i=i)
            for i, (a, s, l) in enumerate(_BRANCHES)]

# Mushrooms push up through the moss as the plant matures.
MUSHROOMS = [12.0, 14.4, 16.8, 19.2, 21.6]

# Eight outer petals, then eight inner ones, one per eighth note.
PETALS = [OPEN + k * BEAT / 2 for k in range(16)]


def life(t):
    """Overall light given off by the plant."""
    up = 0.15 * ease(ramp(t, LAND, SPROUT)) + 0.45 * ease(ramp(t, SPROUT, TOP)) + 0.4 * ease(ramp(t, OPEN, FULL))
    return up * (1 - ease(ramp(t, RELEASE, HOME)))


def bloom(t):
    return ease(ramp(t, OPEN, FULL)) * (1 - ease(ramp(t, RELEASE, RELEASE + 4.0)))


def beat_pulse(t, every=2):
    """1 on the beat, decaying until the next."""
    p = (t / (BEAT * every)) % 1.0
    return math.exp(-p * 4)


# Harmony in C major: (bass, chord tones) for each bar.
F = (41, [57, 60, 64, 67])      # Fmaj9
G = (43, [55, 59, 62, 64])      # G6
Em = (40, [55, 59, 62, 67])     # Em7
Am = (45, [57, 60, 64, 71])     # Am9
Dm = (38, [57, 60, 65, 69])     # Dm7
C = (36, [55, 60, 64, 67])      # C
Gs = (43, [55, 60, 62, 67])     # Gsus4
CHORDS = [F, C, Am, F, G,       # 0-12 s   seed and roots
          C, Em, F, G,          # 12-21.6  the climb
          Am, Dm, Gs,           # 21.6-28.8 buds
          F, G,                 # 28.8-33.6 petals
          C, Am, F,             # 33.6-40.8 full bloom
          Em, Dm, Gs]           # 40.8-48   the return


def chord_at(t):
    return CHORDS[int((t % LOOP) / BAR + 1e-9) % BARS]


def tone(t, k, octave=1):
    """The k-th chord tone, climbing into higher octaves as k grows."""
    tones = sorted(chord_at(t)[1])
    return tones[k % 4] + 12 * (octave + k // 4)


# Original melody for the full bloom: (beat after FULL, midi, beats).
MELODY = [(0, 79, 1.5), (1.5, 84, .5), (2, 83, 1), (3, 79, 1),
          (4, 76, 1.5), (5.5, 79, .5), (6, 81, 2),
          (8, 84, 1.5), (9.5, 81, .5), (10, 79, 1), (11, 76, 1),
          (12, 74, 2), (14, 71, 2), (16, 72, 2), (18, 74, 2), (20, 72, 3)]
# A short motif that introduces the theme while the stem climbs.
MOTIF = [(0, 76, 1.5), (1.5, 79, .5), (2, 77, 1), (3, 74, 1)]

if __name__ == "__main__":
    print(f"{FRAMES} frames, {LOOP:.0f} s at {BPM} BPM")
    for name in ("DROP", "LAND", "SPROUT", "CLIMB", "SIDE_OPEN", "TOP", "OPEN", "FULL", "RELEASE", "HOME"):
        print(f"{globals()[name]:6.1f} s  {name}")
    print("branches:", ", ".join(f"{b['t']:.1f}" for b in BRANCHES))
