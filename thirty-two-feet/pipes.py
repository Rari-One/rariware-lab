"""Thirty-Two Feet — the pipes. Stops, the physics of a pipe, and the sound of each rank.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

An organ stop is a rank of pipes, one for every key. It is named after the
length of its lowest pipe in feet. An open pipe holds half a wavelength of
sound, so its pitch is the speed of sound divided by twice its length. Double
the length and the pitch halves, which is one octave down. That's why an
8-foot stop plays at the keyboard's own pitch, a 4-foot stop an octave higher
and a 16-foot stop an octave lower.

A stopped pipe is capped at the top. Its air column holds only a quarter of a
wavelength, so it sounds an octave lower than an open pipe of the same length,
and it can only ring with odd harmonics. That is the Gedackt's hollow sound.

Each rank's tone is a recipe of harmonics: how loud the 1st, 2nd, 3rd... are.
The sound of a pipe is made by reading one cycle of that recipe from a table,
over and over at the pipe's frequency (wavetable synthesis).
"""
import numpy as np

from score import NOTES, RATE, REGISTRATION, FRAMES, FPS

SPEED_OF_SOUND = 343.0        # metres per second in air at 20 °C
FOOT = 0.3048                 # metres
LOW_C = 36                    # the lowest key of a manual or pedalboard, written C2
N = FRAMES * RATE // FPS      # 2,880,000 stereo sample pairs: one minute
TAU = 2 * np.pi
rng = np.random.default_rng(32)

# Each stop: its length in feet (which sets its pitch), how it is built, and
# its harmonic recipe. Mixtures and the Cornet hold several pipes per key,
# listed as (feet, recipe) pairs.
FLUTE = [1, .22, .07, .03]
PRINCIPAL = [1, .5, .32, .2, .13, .08, .05, .03]
STOPPED = [1, .02, .32, .01, .1, 0, .04]             # odd harmonics only
REED = [1 / k ** 0.65 * (1.6 if 5 <= k <= 9 else 1) for k in range(1, 26)]
STOPS = {
    "Flageolet 2'": dict(feet=2, build="open", recipe=FLUTE, level=0.9),
    "Octave 4'": dict(feet=4, build="open", recipe=PRINCIPAL, level=0.7),
    "Fifteenth 2'": dict(feet=2, build="open", recipe=PRINCIPAL, level=0.5),
    "Principal 8'": dict(feet=8, build="open", recipe=PRINCIPAL, level=0.85),
    "Gedackt 8'": dict(feet=8, build="stopped", recipe=STOPPED, level=0.5),
    "Cornet V": dict(feet=8, build="open", level=0.55,
                     ranks=[(8, FLUTE), (4, FLUTE), (8 / 3, FLUTE), (2, FLUTE), (8 / 5, FLUTE)]),
    "Mixture IV": dict(feet=4 / 3, build="open", level=0.3,
                       ranks=[(4 / 3, PRINCIPAL[:4]), (1, PRINCIPAL[:4]), (2 / 3, PRINCIPAL[:3]), (1 / 2, PRINCIPAL[:3])]),
    "Trompette 8'": dict(feet=8, build="reed", recipe=REED, level=0.95),
    "Octave 8'": dict(feet=8, build="open", recipe=PRINCIPAL, level=0.6),
    "Subbass 16'": dict(feet=16, build="stopped", recipe=STOPPED, level=1.3),
    "Posaune 16'": dict(feet=16, build="reed", recipe=REED, level=0.6),
    "Contrabass 32'": dict(feet=32, build="open", recipe=[1, .9, .6, .35, .2], level=1.1),
}


def frequency(key, feet):
    """The pitch a key sounds on a rank of this many feet: 8/feet times the written pitch."""
    return 440.0 * 2 ** ((key - 69) / 12) * 8 / feet


def length(key, feet, build="open"):
    """How long the pipe for this key is, in metres. Shorter by one twelfth of an octave per key."""
    metres = feet * FOOT * 2 ** (-(key - LOW_C) / 12)
    return metres / 2 if build == "stopped" else metres


def pitches(stop, key):
    """Every pipe a stop sounds for one key, as (frequency, recipe, pipe length in feet)."""
    spec = STOPS[stop]
    ranks = spec.get("ranks", [(spec["feet"], spec.get("recipe"))])
    out = []
    for feet, recipe in ranks:
        f = frequency(key, feet)
        while f > 5000 and stop == "Mixture IV":        # mixtures "break back" an octave up high
            f /= 2
        out.append((f, recipe, feet))
    return out


def table(recipe, f):
    """One cycle of a pipe's wave, keeping only harmonics below 16 kHz."""
    phase = np.arange(4096) / 4096 * TAU
    wave = sum(a * np.sin(k * phase) for k, a in enumerate(recipe, 1) if k * f < 16000 and a)
    return wave / max(1e-9, np.abs(wave).max())


def pipe(f, recipe, seconds, build, feet):
    """One pipe speaking for a while: it takes a moment to speak, chiffs, sings, then stops."""
    count = int(RATE * (seconds + 0.25))
    t = np.arange(count) / RATE
    f = f * 2 ** (rng.normal(0, 1.2) / 1200)                 # every pipe is very slightly out of tune
    # Big pipes are slow to speak: a 32-foot pipe takes a fifth of a second.
    attack = 0.02 + 0.006 * feet
    env = np.clip(t / attack, 0, 1) ** 1.5 * np.clip((seconds + 0.08 - t) / 0.1, 0, 1)
    wobble = 1 + 0.004 * np.sin(TAU * 4.3 * t + rng.uniform(0, TAU))   # the wind is never perfectly steady
    cycle = table(recipe, f)
    wave = cycle[((f * t * wobble.mean()) * 4096).astype(np.int64) % 4096] * env * wobble
    if build != "reed":
        # Chiff: the breathy puff of a flue pipe's air jet finding its note.
        noise = rng.standard_normal(count)
        spec = np.fft.rfft(noise)
        band = np.fft.rfftfreq(count, 1 / RATE)
        spec *= np.exp(-((band - 2.5 * f) / (0.8 * f + 200)) ** 2)
        chiff = np.fft.irfft(spec, count)
        chiff /= max(1e-9, np.abs(chiff).max())
        wave += 0.18 * chiff * np.exp(-t / 0.035)
    return wave


def place(bus, start, wave, pan):
    left, right = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    at = int(round(start * RATE)) % N
    idx = (at + np.arange(len(wave))) % N
    np.add.at(bus[0], idx, left * wave)
    np.add.at(bus[1], idx, right * wave)


def room(dry, seconds=5.5):
    """A stone church: an echo that takes about five and a half seconds to die away."""
    t = np.arange(int(RATE * 6.5)) / RATE
    wet = np.zeros_like(dry)
    for ch in range(2):
        ir = np.zeros(N)
        ir[:len(t)] = rng.standard_normal(len(t)) * np.exp(-6.9 * t / seconds) * (t > 0.03)
        ir[:len(t)] = np.convolve(ir[:len(t)], np.ones(6) / 6, "same")   # stone swallows the highest overtones
        ir /= np.sqrt((ir ** 2).sum())
        wet[ch] = np.fft.irfft(np.fft.rfft(dry[ch]) * np.fft.rfft(ir), N)
    return wet


def render():
    """The minute of music, every pipe of every stop, as int16 stereo."""
    dry = np.zeros((2, N))
    for note in NOTES:
        for stop in REGISTRATION[note["bar"]].get(note["voice"], []):
            spec = STOPS[stop]
            for f, recipe, feet in pitches(stop, note["key"]):
                seconds = note["end"] - note["start"] - 0.04
                # Organs split each rank into a C side and a C# side: whole tones
                # alternate left and right across the case.
                pan = (0.35 if (note["key"] % 2) else -0.35) * (0.6 if feet >= 16 else 1)
                place(dry, note["start"], pipe(f, recipe, seconds, spec["build"], feet) * spec["level"] * 0.05,
                      pan)
    mix = 0.75 * dry + 0.6 * room(dry)
    mix /= np.percentile(np.abs(mix), 99.99) / 0.8
    mix = np.tanh(1.1 * mix)
    return (mix.T * 0.98 * 32767).round().astype("<i2")


def sounding(frame):
    """Which stops are speaking which pitches on a frame: {stop: [(key, frequency), ...]}."""
    t = frame / FPS
    out = {}
    for note in NOTES:
        if note["start"] <= t < note["end"]:
            for stop in REGISTRATION[note["bar"]].get(note["voice"], []):
                out.setdefault(stop, []).append((note["key"], pitches(stop, note["key"])[0][0], note["voice"]))
    return out
