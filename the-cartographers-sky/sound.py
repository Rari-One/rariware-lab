"""The Cartographer's Sky: an original synthesized score.

Every note is placed from score.py. Notes that ring past the end of the
loop wrap around to the start, and the reverb is a circular convolution,
so the seam is inaudible. Requires NumPy.

    python sound.py out.wav
"""
import sys
import wave

import numpy as np

import score as S

SR = S.SAMPLE_RATE
N = S.FRAMES * SR // S.FPS
rng = np.random.default_rng(2026)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


class Bus:
    def __init__(self):
        self.x = np.zeros((2, N))

    def add(self, t, sig, gain=1.0, pan=0.0):
        """Mix a note in, wrapping around the loop (circular buffer)."""
        i = (int(round(t * SR)) + np.arange(len(sig))) % N
        a = (pan + 1) * np.pi / 4          # constant-power panning
        self.x[0, i] += sig * gain * np.cos(a)
        self.x[1, i] += sig * gain * np.sin(a)


def env(t, dur, att, rel):
    """Attack and release ramps of an ADSR-style envelope."""
    e = np.minimum(1, t / att) * np.clip((dur - t) / rel, 0, 1)
    return e * e * (3 - 2 * e)


def celesta(m, dur=2.4):
    """Additive bell: a few inharmonic partials, the high ones dying first."""
    t, f = tt(dur), hz(m)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 2.2)
         + .35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 4)
         + .12 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 9)
         + .05 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 16))
    return s * env(t, dur, .004, .3)


def harp(m, dur=2.0):
    t, f = tt(dur), hz(m)
    s = sum(np.sin(2 * np.pi * k * f * t) * np.exp(-t * (2.5 + 1.6 * k)) / k ** 1.3 for k in range(1, 6))
    return s * env(t, dur, .006, .3)


def pad(m, dur, bright=3):
    t, f = tt(dur), hz(m)
    s = np.zeros_like(t)
    for det in (-.004, 0, .0045):
        ph = rng.uniform(0, 6.28)
        for k in range(1, bright + 1):
            s += np.sin(2 * np.pi * f * (1 + det) * k * t + ph * k) / k ** 1.8
    return s / 3 * env(t, dur, 1.1, 1.4)


def bowed(m, dur, bright=6, att=.35):
    """Bowed string: harmonic series with delayed vibrato."""
    t, f = tt(dur), hz(m)
    vib = 1 + .004 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / .8, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = sum(np.sin(k * ph) / k ** 1.5 for k in range(1, bright + 1))
    return s * env(t, dur, att, min(.8, dur * .5))


def flute(m, dur):
    t, f = tt(dur), hz(m)
    vib = 1 + .005 * np.sin(2 * np.pi * 4.8 * t) * np.clip((t - .2) / .6, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = np.sin(ph) + .25 * np.sin(2 * ph) + .08 * np.sin(3 * ph)
    return s * env(t, dur, .12, min(.5, dur * .4))


def swell(dur):
    """Soft filtered-noise breath under the rising chart."""
    t = tt(dur)
    n = rng.standard_normal(len(t))
    spec = np.fft.rfft(n)
    fr = np.fft.rfftfreq(len(n), 1 / SR)
    spec *= np.exp(-((np.log(fr + 1) - np.log(2500)) ** 2) / .5)
    n = np.fft.irfft(spec, len(n))
    n /= np.abs(n).max()
    return n * (t / dur) ** 2.5 * np.clip((dur - t) / .15, 0, 1)


# Original melody for the payoff: (beat offset from ALIGN, midi, beats).
MELODY = [(0, 78, 2), (2, 81, 1), (3, 85, 1), (4, 83, 2), (6, 81, 1), (7, 78, 1),
          (8, 79, 2), (10, 76, 2), (12, 74, 3), (16, 73, 2), (18, 76, 2)]
# A quieter answering phrase while the crown is inked and the chart lifts.
CALL = [(0, 74, 2), (2, 78, 1), (3, 79, 1), (4, 81, 3), (8, 78, 2), (10, 74, 2), (12, 76, 2), (14, 81, 2)]


def compose():
    bus = Bus()
    kite, boat, crown = (c["t0"] for c in S.CONSTELLATIONS)
    end_layers = S.LOWER_END

    for b, (bass, tones) in enumerate(S.CHORDS):
        t0 = b * S.BAR
        # Warm pad throughout, fuller toward the payoff.
        lvl = .10 + .06 * S.glow(t0 + 1.5) + (.02 if b >= 7 and b < 17 else 0)
        for j, m in enumerate(tones):
            bus.add(t0 - .5, pad(m - 12 if m > 70 else m, S.BAR + 1.4), lvl, (j - 1.5) * .35)
        bus.add(t0 - .4, pad(bass + 12, S.BAR + 1.2, 2), .16)

        # Layer 1, the Kite: a harp arpeggio in eighth notes.
        order = [0, 1, 2, 3, 2, 1, 2, 3]
        for e in range(8):
            t = t0 + e * S.BEAT / 2
            if kite <= t < end_layers:
                fade = 1 - S.ramp(t, S.HOLD_END, end_layers) * .7
                bus.add(t, harp(sorted(tones)[order[e]]), .15 * fade, -.4 + .1 * e)
        # Layer 2, the Sailboat: cello on the root.
        for h in range(2):
            t = t0 + h * 2 * S.BEAT
            if boat <= t < end_layers - 1:
                bus.add(t, bowed(bass + 12 if bass < 40 else bass, 2 * S.BEAT + .6), .16, -.2)
        # Layer 3, the Crown: high strings.
        if crown <= t0 < S.HOLD_END + 3:
            for j, m in enumerate(sorted(tones)[1:]):
                bus.add(t0 - .2, bowed(m + 12, S.BAR + .8, 4, .8), .035, (j - 1) * .6)

    # A celesta note for every plotted star, panned to where it sits.
    for s in S.STARS:
        pan = (s["x"] / S.FIELD_W - .5) * 1.2
        bus.add(s["t"], celesta(S.plot_note(s)), .26, pan)

    # While inking, a soft pluck as each stroke begins and a flourish at the end.
    for i, st in enumerate(S.STROKES):
        tones = sorted(S.chord_at(st["t0"])[1])
        bus.add(st["t0"], celesta(tones[i % 4] + 12, 1.6), .14, (st["a"][0] / S.FIELD_W - .5))
    for c in S.CONSTELLATIONS:
        tones = sorted(S.chord_at(c["done"])[1])
        for j, m in enumerate(tones + [tones[0] + 12]):
            bus.add(c["done"] + j * .09, celesta(m + 12), .13, (c["stars"][0][0] / S.FIELD_W - .5))

    for off, m, d in CALL:
        bus.add(crown + off * S.BEAT, flute(m, d * S.BEAT + .3), .07, .15)

    # The lift: rising harp glissando and a breath of air.
    bus.add(S.ALIGN - 4, swell(4.05), .10)
    run = [57, 61, 64, 69, 71, 73, 76, 81, 83, 85, 88, 93]
    for j, m in enumerate(run):
        bus.add(S.ALIGN - 2.4 + j * .2, harp(m), .07 + .006 * j, -.6 + .1 * j)

    # The payoff: a full bell chord, low bloom and the melody.
    for j, m in enumerate([62, 66, 69, 74, 78, 81, 86]):
        bus.add(S.ALIGN + j * .03, celesta(m, 4.5), .16, (j - 3) * .2)
    t = tt(4)
    bus.add(S.ALIGN, np.sin(2 * np.pi * hz(38) * t) * np.exp(-t * 1.2) * env(t, 4, .02, 1), .35)
    for off, m, d in MELODY:
        tm = S.ALIGN + off * S.BEAT
        g = 1 - .5 * S.ramp(tm, S.HOLD_END, S.LOOP)
        bus.add(tm, flute(m, d * S.BEAT + .35), .11 * g, .1)
        bus.add(tm, celesta(m + 12), .08 * g, -.2)

    # Two quiet notes in the opening so the loop never feels empty.
    bus.add(0.0, celesta(81, 3), .10, -.3)
    bus.add(1.5, celesta(78, 3), .08, .3)
    return bus.x


def circular_reverb(x, rt=2.6, wet=.32):
    """Convolve with a decaying-noise impulse response using one FFT the
    length of the loop. Circular convolution wraps the tail to the start."""
    t = tt(rt * 1.3)
    out = np.empty_like(x)
    for ch in range(2):
        ir = rng.standard_normal(len(t)) * np.exp(-6.9 * t / rt)
        ir = np.convolve(ir, np.ones(6) / 6, 'same')     # darken the tail
        ir[:int(.02 * SR)] = 0
        ir /= np.sqrt((ir ** 2).sum())
        r = np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(ir, N), N)
        out[ch] = x[ch] + wet * 1.6 * r
    return out


def master(x, target_db=-15.0, ceiling_db=-2.0):
    """Raise to a target RMS and round off peaks with a soft tanh limiter."""
    ceil = 10 ** (ceiling_db / 20)
    x = x - x.mean(axis=1, keepdims=True)
    g = 1.0
    for _ in range(8):
        y = ceil * np.tanh(x * g / ceil)
        rms = np.sqrt((y ** 2).mean())
        g *= 10 ** (target_db / 20) / rms
    return ceil * np.tanh(x * g / ceil)


def render():
    global rng
    rng = np.random.default_rng(2026)
    return master(circular_reverb(compose()))


def write_wav(path, x):
    pcm = np.round(x.T * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    write_wav(sys.argv[1] if len(sys.argv) > 1 else "cartographer.wav", render())
