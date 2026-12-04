"""Thirty-Two Feet — the diagrams. A small panel that explains each chapter as it plays.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Each diagram is drawn live from the music: the numbers are worked out for the
note that is sounding right now, using the same physics as the pipes.
"""
import math

import numpy as np

from pipes import SPEED_OF_SOUND, STOPS, frequency, length
from score import name_of

# The panel sits top right: 44 columns by 15 rows of cells, with a border.
COL0, ROW0, COLS, ROWS = 85, 1, 45, 15
X0, Y0 = 2 * (COL0 + 1), 4 * (ROW0 + 1) + 4      # where diagram dots start (below the title row)
PW, PH = 2 * (COLS - 2), 4 * (ROWS - 4)          # 86 x 44 dots of drawing room
INK = np.array([200, 210, 225.])
GOLD = np.array([255, 214, 120.])
BLUE = np.array([120, 180, 240.])
DIM = np.array([90, 96, 120.])
TAU = 2 * math.pi


def dot(c, x, y, color):
    r, col = int(round(Y0 + y)), int(round(X0 + x))
    if Y0 <= r < Y0 + PH and X0 <= col < X0 + PW:
        c.lit[r, col] = True
        c.ink[r, col] = np.clip(color, 0, 255)


def line(c, x0, y0, x1, y1, color, every=1):
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for k in range(0, steps, every):
        f = k / max(1, steps - 1)
        dot(c, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, color)


def bars(c, heights, x0, y_base, spacing, colors):
    for i, h in enumerate(heights):
        for k in range(int(round(h))):
            dot(c, x0 + i * spacing, y_base - k, colors[i] if isinstance(colors, list) else colors)
            dot(c, x0 + i * spacing + 1, y_base - k, colors[i] if isinstance(colors, list) else colors)


def melody(sounding, stop):
    """The key and frequency of the highest note a stop is playing, if any."""
    notes = sounding.get(stop, [])
    return max(notes, key=lambda n: n[1])[:2] if notes else None


def jet(c, n, sounding, text):
    # A pipe's mouth from the side: wind rises through the flue, and the jet
    # flips from side to side of the upper lip, setting the air column ringing.
    playing = melody(sounding, "Flageolet 2'")
    key, f = playing if playing else (72, frequency(72, 2))
    line(c, 46, 4, 46, 26, INK)                      # front wall above the mouth
    line(c, 46, 26, 54, 18, INK)                     # the upper lip, cut at an angle
    line(c, 46, 34, 46, 44, INK)                     # front wall of the foot
    line(c, 14, 34, 44, 34, INK)                     # the languid, which shapes the jet
    line(c, 14, 36, 44, 36, DIM)
    line(c, 60, 4, 60, 44, INK)                      # the back wall
    for k in range(26):
        f_ = k / 25
        sway = math.sin(n * 0.9 - f_ * 6) * f_ * 7 * (1 if playing else 0.25)
        dot(c, 45 + sway, 34 - f_ * 14, GOLD if playing else DIM)
    for k in range(5):
        y = 44 - ((n * 0.6 + k * 2.2) % 10)
        dot(c, 50, y, BLUE)
        dot(c, 56, y, BLUE)
    text(1, f"{name_of(key + 24)} · {f:,.0f} Hz · pipe {length(key, 2) * 100:.1f} cm", GOLD)
    text(ROWS - 2, f"the jet flips {f:,.0f} times a second", INK)


def standing(c, x0, y, size, cycles, n, color, closed=False):
    """A pipe drawn sideways with the standing wave inside it."""
    line(c, x0, y - 4, x0 + size, y - 4, INK)
    line(c, x0, y + 4, x0 + size, y + 4, INK)
    if closed:
        line(c, x0 + size, y - 4, x0 + size, y + 4, GOLD)
    swing = math.sin(n * 0.5)
    for k in range(int(size)):
        f = k / size
        a = math.sin(math.pi * f * cycles) if not closed else math.sin(math.pi / 2 * f)
        dot(c, x0 + k, y + 3.5 * a * swing, color)


def length_diagram(c, n, sounding, text):
    playing = melody(sounding, "Octave 4'") or melody(sounding, "Flageolet 2'")
    key = playing[0] if playing else 72
    standing(c, 4, 8, 38, 1, n, BLUE)
    standing(c, 4, 30, 76, 1, n, GOLD)
    text(1, f"2' pipe {length(key, 2) * 100:5.1f} cm  {frequency(key, 2):6,.0f} Hz", BLUE)
    text(6, f"4' pipe {length(key, 4) * 100:5.1f} cm  {frequency(key, 4):6,.0f} Hz", GOLD)
    text(ROWS - 2, "twice as long: one octave lower", INK)


def feet(c, n, sounding, text):
    sizes = [(32, "Contrabass 32'"), (16, "Subbass 16'"), (8, "Principal 8'"), (4, "Octave 4'"), (2, "Fifteenth 2'")]
    for i, (ft, stop) in enumerate(sizes):
        on = stop in sounding
        line(c, 18, 4 + i * 9, 18 + 66 * ft / 32, 4 + i * 9, GOLD if on else DIM)
        line(c, 18, 5 + i * 9, 18 + 66 * ft / 32, 5 + i * 9, GOLD if on else DIM)
        text(2 + 2 * i, f"{ft:>2}'", GOLD if on else INK)
        text(2 + 2 * i, f"{' ' * 30}{frequency(36, ft):>5.1f} Hz", DIM, col=4)
    text(1, "length of the low C pipe     its pitch", INK)
    text(ROWS - 2, "8 feet is the keyboard's own pitch", INK)


def stopped(c, n, sounding, text):
    standing(c, 4, 8, 76, 1, n, BLUE)
    standing(c, 4, 26, 76, 1, n, GOLD, closed=True)
    heights = [12, 0.5, 5, 0.3, 2.5, 0, 1.2]
    bars(c, heights, 30, 43, 5, [GOLD, DIM] * 4)
    text(1, "open: half a wavelength fits", BLUE)
    text(5, "capped: a quarter, so an octave lower", GOLD)
    text(ROWS - 2, "harmonics 1  3  5 only: hollow", INK)


def harmonics(c, n, sounding, text):
    playing = melody(sounding, "Cornet V")
    on = playing is not None
    key = playing[0] if on else 69
    f = frequency(key, 8)
    levels = [1, .7, .55, .45, .35]
    heights = [16 * a for a in levels] + [3, 2, 1.5]
    bars(c, heights, 8, 43, 10, [GOLD if on else DIM] * 5 + [DIM] * 3)
    # The wave the five ranks make together, as an oscilloscope would draw it.
    for k in range(80):
        phase = k / 80 * TAU * 2
        y = sum(a * math.sin((i + 1) * phase) for i, a in enumerate(levels)) / 2.6
        dot(c, 4 + k, 12 - 8 * y, BLUE if on else DIM)
    text(1, f"{name_of(key)} · harmonics of {f:,.0f} Hz" if on else "harmonics of one key", INK)
    # Each bar is one rank of the Cornet: its length, then which harmonic it is.
    for i, label in enumerate(("8'", "4'", "2.7'", "2'", "1.6'")):
        text(ROWS - 3, label, GOLD if on else INK, col=(8 + i * 10) // 2)
        text(ROWS - 2, f"{i + 1}x", INK, col=(8 + i * 10) // 2)


def reed(c, n, sounding, text):
    playing = melody(sounding, "Trompette 8'")
    on = playing is not None
    key, f = playing if on else (69, 440.0)
    line(c, 4, 14, 40, 14, INK)                     # the shallot, a tube with a slot
    line(c, 4, 22, 40, 22, INK)
    line(c, 40, 14, 40, 22, INK)
    lift = (0.5 + 0.5 * math.sin(n * 1.3)) * (4 if on else 1)
    line(c, 6, 13, 38, 13 - lift, GOLD)              # the brass tongue, beating
    for k in range(40):                              # the resonator cone
        f_ = k / 39
        dot(c, 42 + k, 18 - 4 - 9 * f_, COPPER)
        dot(c, 42 + k, 18 + 4 + 9 * f_, COPPER)
    bars(c, [10 / (k ** 0.65) for k in range(1, 15)], 4, 43, 5.5, GOLD if on else DIM)
    text(1, f"the tongue beats {f:,.0f} times a second" if on else "a reed pipe", INK)
    text(ROWS - 2, "every harmonic sounds: bright and brassy", INK)


COPPER = np.array([214, 136, 72.])


def wave(c, n, sounding, text):
    metre = 3.4                                      # dots per metre in this sketch
    ground = 43
    line(c, 0, ground, PW - 1, ground, DIM)
    pipe_h = 9.75 * metre
    for x in (10, 14):
        line(c, x, ground, x, ground - pipe_h, INK)
    line(c, 10, ground - pipe_h, 14, ground - pipe_h, INK)
    for k in range(int(1.75 * metre)):               # a person, 1.75 m
        dot(c, 20, ground - k, GOLD)
    wavelength = SPEED_OF_SOUND / frequency(36, 32)
    on = "Contrabass 32'" in sounding
    for k in range(PW):
        dot(c, k, 14 + 8 * math.sin(TAU * k / (wavelength * metre) - n * 0.08), BLUE if on else DIM)
    text(1, f"low C: {frequency(36, 32):.2f} Hz · one wave is {wavelength:.0f} m long", INK)
    text(ROWS - 2, "pipe 9.75 m · person 1.75 m", GOLD)


def room(c, n, sounding, text):
    release = 14 * 60 + 3 * 15                       # the last chord lets go on bar 15, beat 4
    for k in range(PW):
        t = k / PW * 7
        level = max(0.0, 1 - t / 5.5)                # 60 dB down after 5.5 s, drawn in dB
        dot(c, k, 4 + 38 * (1 - level), BLUE)
    since = max(0.0, (n - release) / 15)
    x = since / 7 * PW
    line(c, x, 2, x, 43, GOLD, every=2)
    text(1, "how loud the room still is", INK)
    text(ROWS - 2, "about 5.5 s for the echo to fade", INK)


DRAW = {"jet": jet, "length": length_diagram, "feet": feet, "stopped": stopped,
        "harmonics": harmonics, "reed": reed, "wave": wave, "room": room}
TITLES = {"jet": "HOW A PIPE SPEAKS", "length": "LENGTH AND PITCH", "feet": "WHAT THE FEET MEAN",
          "stopped": "OPEN AND STOPPED", "harmonics": "THE CORNET", "reed": "A REED PIPE",
          "wave": "THE LOWEST NOTE", "room": "THE ECHO"}


def draw(kind, c, n, sounding):
    """Clear the panel, draw its diagram, and return the text to print in it."""
    c.lit[4 * ROW0:4 * (ROW0 + ROWS), 2 * COL0:2 * (COL0 + COLS)] = False
    texts = [(0, 2, " " + TITLES[kind] + " ", GOLD)]

    def text(row, words, color, col=1):
        texts.append((row, col + 1, words, color))

    DRAW[kind](c, n, sounding, text)
    return texts
