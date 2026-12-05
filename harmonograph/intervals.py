"""Harmonograph — the intervals. Nine cards, each a musical interval drawn by two pendulums.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

A musical interval is a ratio of two frequencies. When one note vibrates three
times for every two of another, you hear a perfect fifth. A harmonograph turns
the same ratio into a drawing: one pendulum swings the pen left and right, the
other swings it up and down, and the pattern they make depends only on how
their swing rates compare. Small whole numbers give simple, closed figures and
smooth, calm sounds. Large numbers give tangles and restless sounds.

Each card runs for five seconds. Both notes sit over the same low A, so the
upper notes trace a short melody: A, A, E, D, C#, C, F#, a low G, and D#.
"""
FPS, RATE = 20, 48000
CARD = 100                        # frames per card: five seconds
CARDS = 9
FRAMES = CARD * CARDS             # 900 frames: 45 seconds
LOW = 220.0                       # every interval stands on A3, 220 Hz

# (name, upper : lower as whole numbers, the upper note, what to notice)
INTERVALS = [
    ("UNISON", (1, 1), "A3",
     "Two pendulums at the same rate draw an ellipse. Two equal notes blend into one."),
    ("OCTAVE", (2, 1), "A4",
     "Two swings for every one: a figure eight. The octave sounds like the same note, higher."),
    ("PERFECT FIFTH", (3, 2), "E4",
     "Three swings against two. The simplest ratios make the simplest pictures and the smoothest sounds."),
    ("PERFECT FOURTH", (4, 3), "D4",
     "Four against three: one more loop, and still calm. The fifth turned upside down."),
    ("MAJOR THIRD", (5, 4), "C#4",
     "Five against four: a brighter, sweeter knot. The interval at the heart of a major chord."),
    ("MINOR THIRD", (6, 5), "C4",
     "Six against five: one step further, and the colour turns darker. The heart of a minor chord."),
    ("MAJOR SIXTH", (5, 3), "F#4",
     "Five against three: wide and warm, a favourite of folk tunes and lullabies."),
    ("HARMONIC SEVENTH", (7, 4), "G4 (low)",
     "Seven against four: the barbershop seventh, a little lower than a piano's G, and smoother."),
    ("TRITONE", (45, 32), "D#4",
     "Forty-five against thirty-two: big numbers, a tangle that never closes. The most restless interval."),
]

# Tune every upper note a hair sharp, 0.15 percent. On paper the figure then
# slowly turns, because the pendulums drift out of step; in the air the two
# notes gently beat, about once a second for the fifth. Both are the same small
# mismatch, seen and heard.
DETUNE = 1.0015
SWING = 1.6                       # the lower pendulum's visible swings per second
DAMPING = 0.22                    # how quickly the swings die away, per second


def card(frame):
    return (frame % FRAMES) // CARD


def ratio(i):
    up, low = INTERVALS[i][1]
    return up / low


def upper_hz(i):
    return LOW * ratio(i) * DETUNE


def pen(i, t):
    """Where the pen is, t seconds into card i: two damped pendulums at right angles."""
    import math
    fade = math.exp(-DAMPING * t)
    a = SWING
    b = SWING * ratio(i) * (1 + (DETUNE - 1) * 3)       # a little more drift on paper, so the turn is visible
    # Where the second pendulum starts in its swing changes the figure: a
    # quarter turn makes the unison a round ellipse; a small offset lets the
    # octave cross itself as a figure eight.
    phase = 1.25 if i == 0 else 0.35
    x = fade * math.sin(2 * math.pi * a * t)
    y = fade * math.sin(2 * math.pi * b * t + phase)
    return x, y
