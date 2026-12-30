"""The Terrarium: an original synthesized score.

Harp, marimba, celesta, glass chimes, pizzicato bass and a soft pad, all
built from sine waves (additive synthesis). Every note is timed by score.py.
Notes that ring past the end wrap to the start and the reverb is circular,
so the loop has no seam. Requires NumPy.

    python sound.py terrarium.wav
"""
import sys
import wave
from functools import lru_cache

import numpy as np

import score as S

SR = S.SAMPLE_RATE
N = S.FRAMES * SR // S.FPS
rng = np.random.default_rng(48)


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
    """Attack and release ramps, as in an ADSR envelope."""
    e = np.minimum(1, t / att) * np.clip((dur - t) / rel, 0, 1)
    return e * e * (3 - 2 * e)


def partials(m, dur, table, att=.004):
    """Sum decaying sine partials given as (ratio, level, decay rate)."""
    t, f = tt(dur), hz(m)
    s = sum(a * np.sin(2 * np.pi * r * f * t) * np.exp(-t * d) for r, a, d in table if r * f < 12000)
    return s * env(t, dur, att, min(.4, dur / 3))


@lru_cache(None)
def harp(m, dur=2.2):
    return partials(m, dur, [(k, 1 / k ** 1.4, 2.2 + 1.4 * k) for k in range(1, 7)], .005)


@lru_cache(None)
def marimba(m, dur=1.2):
    """A tuned wooden bar: strong fundamental and a quick fourth partial."""
    return partials(m, dur, [(1, 1, 5), (3.93, .3, 16), (9.2, .06, 40)], .003)


@lru_cache(None)
def celesta(m, dur=2.4):
    return partials(m, dur, [(1, 1, 2.2), (2, .3, 4), (4, .12, 9), (5.4, .04, 16)])


@lru_cache(None)
def chime(m, dur=4.0):
    """Glass chime: inharmonic partials, slightly detuned so they shimmer."""
    return partials(m, dur, [(1, 1, 1.1), (1.003, .5, 1.2), (2.76, .25, 2.5), (5.4, .08, 5)], .006)


@lru_cache(None)
def pizz(m, dur=1.0):
    return partials(m, dur, [(1, 1, 4.5), (2, .6, 6), (3, .3, 9), (4, .12, 12)], .008)


def pad(m, dur, bright=3):
    t, f = tt(dur), hz(m)
    s = np.zeros_like(t)
    for det in (-.004, 0, .0045):
        ph = rng.uniform(0, 6.28)
        for k in range(1, bright + 1):
            s += np.sin(2 * np.pi * f * (1 + det) * k * t + ph * k) / k ** 1.8
    return s / 3 * env(t, dur, 1.0, 1.3)


def flute(m, dur):
    """Soft breathy lead with delayed vibrato."""
    t, f = tt(dur), hz(m)
    vib = 1 + .004 * np.sin(2 * np.pi * 5 * t) * np.clip((t - .15) / .5, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = np.sin(ph) + .22 * np.sin(2 * ph) + .07 * np.sin(3 * ph)
    return s * env(t, dur, .08, min(.4, dur * .4))


def air(dur):
    """Band-passed noise that swells, used under the opening bud."""
    t = tt(dur)
    spec = np.fft.rfft(rng.standard_normal(len(t)))
    fr = np.fft.rfftfreq(len(t), 1 / SR)
    spec *= np.exp(-((np.log(fr + 1) - np.log(3000)) ** 2) / .4)
    n = np.fft.irfft(spec, len(t))
    return n / np.abs(n).max() * (t / dur) ** 2.5 * np.clip((dur - t) / .1, 0, 1)


def thump():
    t = tt(2.5)
    return np.sin(2 * np.pi * hz(36) * t) * np.exp(-t * 2) * env(t, 2.5, .01, .8)


def compose():
    bus = Bus()
    for b, (bass, tones) in enumerate(S.CHORDS):
        t0 = b * S.BAR
        tones = sorted(tones)
        lvl = .11 + .06 * S.life(t0 + 1)
        for j, m in enumerate(tones):
            bus.add(t0 - .5, pad(m, S.BAR + 1.4), lvl, (j - 1.5) * .35)
        bus.add(t0 - .4, pad(bass + 12, S.BAR + 1.2, 2), .15)

        # Pizzicato bass walks in once the seed has landed.
        if S.LAND <= t0 < S.HOME - 1:
            for off, iv in ((0, 0), (1.5, 7), (2.5, 12 if t0 >= S.CLIMB else 0)):
                bus.add(t0 + off * S.BEAT, pizz(bass + 12 + iv if bass < 40 else bass + iv), .22)

        # Marimba ostinato carries the growth.
        if S.SPROUT <= t0 < S.RELEASE + S.BAR:
            pat = [0, 2, 1, 3, 2, 1, 3, 2]
            for e in range(8):
                if t0 < S.CLIMB and e % 2:
                    continue
                bus.add(t0 + e * S.BEAT / 2, marimba(tones[pat[e]]), .13 if e % 2 == 0 else .09, -.35 + .1 * (e % 3))

        # Harp arpeggios join halfway up the climb.
        if 16.8 - .01 <= t0 < S.RELEASE + 2 * S.BAR:
            for e, k in enumerate([0, 1, 2, 3, 4, 3, 2, 1]):
                bus.add(t0 + e * S.BEAT / 2, harp(S.tone(t0, k)), .08, .45 - .08 * e)

    # The fall: a descending run of celesta.
    for j, m in enumerate([93, 91, 88, 84, 81, 79, 76, 72]):
        bus.add(S.DROP + j * (S.LAND - S.DROP) / 8, celesta(m), .13, .3 * np.sin(j))
    # Landing: chime chord and a soft thump.
    for j, m in enumerate([72, 76, 79, 84]):
        bus.add(S.LAND + j * .04, chime(m), .12, (j - 1.5) * .3)
    bus.add(S.LAND, thump(), .3)
    # Roots: low harp notes spreading outward.
    for j in range(7):
        t = S.LAND + .6 + j * S.BEAT
        bus.add(t, harp(S.tone(t, 3 - j % 4, 0)), .16, (-1) ** j * (.1 + .07 * j))
    bus.add(S.SPROUT, celesta(84), .16)

    # Each branch gets a little rising flourish on its own side.
    for b in S.BRANCHES:
        for j in range(3):
            bus.add(b["t"] + j * .15, celesta(S.tone(b["t"], 2 + j + b["i"] // 2)), .14, b["side"] * .5)
    # Mushrooms pop up on high marimba.
    for i, t in enumerate(S.MUSHROOMS):
        bus.add(t + .3, marimba(S.tone(t, 5)), .12, -.6 if i < 2 or i == 4 else .6)
        bus.add(t + .45, marimba(S.tone(t, 7)), .10, -.6 if i < 2 or i == 4 else .6)
    answer = {76: 79, 79: 83, 77: 81, 74: 79}
    for start in (14.4, 19.2):
        for off, m, d in S.MOTIF:
            bus.add(start + off * S.BEAT, flute(m if start < 19 else answer[m], d * S.BEAT + .3), .08, .1)

    for j in range(4):
        bus.add(S.SIDE_OPEN + j * .1, chime(S.tone(S.SIDE_OPEN, 4 + j)), .08, -.5)

    # The bud gathers: a slow rising harp and a breath of air.
    for j in range(8):
        t = S.TOP + j * S.BEAT / 2
        bus.add(t, harp(S.tone(t, j, 0)), .12, -.5 + j / 7)
    bus.add(S.FULL - 4, air(4.05), .07)

    # One note per petal: celesta outside, chimes and harp inside.
    for i, t in enumerate(S.PETALS):
        k = i % 8
        if i < 8:
            bus.add(t, celesta(S.tone(t, k)), .15, (-1) ** i * .5)
        else:
            bus.add(t, chime(S.tone(t, k + 1), 2.5), .08, (-1) ** i * .5)

    # The payoff: full chord, then the melody.
    for j, m in enumerate([60, 64, 67, 72, 76, 79, 84]):
        bus.add(S.FULL + j * .03, chime(m), .10, (j - 3) * .2)
    bus.add(S.FULL, thump(), .3)
    for off, m, d in S.MELODY:
        t = S.FULL + off * S.BEAT
        g = 1 - .5 * S.ramp(t, S.RELEASE, S.HOME)
        bus.add(t, flute(m, d * S.BEAT + .3), .12 * g, .1)
        bus.add(t, celesta(m), .10 * g, -.2)

    # The return: scattered celesta as the fireflies sink.
    r = np.random.default_rng(3)
    for j in range(14):
        t = S.RELEASE + .6 + j * .3
        bus.add(t, celesta(S.tone(t, 7 - j // 2)), .08, float(r.uniform(-.7, .7)))
    bus.add(S.HOME, chime(79), .10)
    bus.add(S.HOME + .3, celesta(84), .10, .3)
    return bus.x


def circular_reverb(x, rt=2.4, wet=.3):
    """Convolve with decaying noise in one FFT the length of the loop.
    Circular convolution wraps the reverb tail back to the start."""
    t = tt(rt * 1.3)
    out = np.empty_like(x)
    for ch in range(2):
        ir = rng.standard_normal(len(t)) * np.exp(-6.9 * t / rt)
        ir = np.convolve(ir, np.ones(6) / 6, 'same')
        ir[:int(.02 * SR)] = 0
        ir /= np.sqrt((ir ** 2).sum())
        out[ch] = x[ch] + wet * 1.6 * np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(ir, N), N)
    return out


def master(x, target_db=-14.0, ceiling_db=-2.0):
    """Raise to a target RMS and round off peaks with a soft tanh limiter."""
    ceil = 10 ** (ceiling_db / 20)
    x = x - x.mean(axis=1, keepdims=True)
    g = 1.0
    for _ in range(10):
        y = ceil * np.tanh(x * g / ceil)
        g *= 10 ** (target_db / 20) / np.sqrt((y ** 2).mean())
    return ceil * np.tanh(x * g / ceil)


def render():
    global rng
    rng = np.random.default_rng(48)
    return master(circular_reverb(compose()))


if __name__ == "__main__":
    pcm = np.round(render().T * 32767).astype('<i2')
    with wave.open(sys.argv[1] if len(sys.argv) > 1 else "terrarium.wav", 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
