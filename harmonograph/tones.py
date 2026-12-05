"""Harmonograph — the tones. Each card's two notes, ringing and fading like the pendulums.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Each note is a soft bell-like tone: the note itself plus a few quieter
harmonics (2, 3 and 4 times its frequency). The harmonics matter. When two
notes form a simple ratio, many of their harmonics land on exactly the same
frequencies, which is why a fifth sounds smooth. When the upper note is a hair
sharp, those shared harmonics drift apart and you hear them beat: a slow
waver in the sound. A tritone shares almost none, so it sounds rough.

Both notes die away at the same rate as the drawing on the card, so the sound
fades as the pen spirals in.
"""
import numpy as np

from intervals import CARD, DAMPING, FPS, FRAMES, INTERVALS, LOW, RATE, upper_hz

N = FRAMES * RATE // FPS          # 2,160,000 stereo sample pairs: 45 seconds
TAU = 2 * np.pi
HARMONICS = [1.0, 0.42, 0.22, 0.12]


def tone(hz, seconds):
    """A struck, slowly fading tone: a fundamental and three quieter harmonics."""
    t = np.arange(int(RATE * seconds)) / RATE
    wave = sum(a * np.sin(TAU * hz * (k + 1) * t) * np.exp(-t * k * 0.35) for k, a in enumerate(HARMONICS))
    attack = np.clip(t / 0.08, 0, 1)
    return wave * attack * np.exp(-DAMPING * t)


def hall(dry, seconds=3.2, seed=45):
    """A quiet room around the machine: decaying noise as an echo, convolved around the loop."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(RATE * seconds)) / RATE
    wet = np.zeros_like(dry)
    for ch in range(2):
        ir = np.zeros(N)
        ir[:len(t)] = rng.standard_normal(len(t)) * np.exp(-6.9 * t / seconds) * (t > 0.02)
        ir /= np.sqrt((ir ** 2).sum())
        wet[ch] = np.fft.irfft(np.fft.rfft(dry[ch]) * np.fft.rfft(ir), N)
    return wet


def render():
    """All nine cards as int16 stereo: the low A on the left, the upper note on the right."""
    dry = np.zeros((2, N))
    span = CARD / FPS
    for i in range(len(INTERVALS)):
        start = int(i * span * RATE)
        # The lower pendulum's note leans left, the upper one leans right,
        # so you can follow each in its own ear.
        for hz, pan in ((LOW, -0.45), (upper_hz(i), 0.45)):
            wave = tone(hz, span + 2.0)          # rings a little past the card, into the next
            left, right = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
            idx = (start + np.arange(len(wave))) % N
            np.add.at(dry[0], idx, left * wave)
            np.add.at(dry[1], idx, right * wave)
    mix = dry + 0.35 * hall(dry)
    mix /= np.percentile(np.abs(mix), 99.99) / 0.8
    mix = np.tanh(1.1 * mix)
    return (mix.T * 0.98 * 32767).round().astype("<i2")
