"""Doppler — the sound. Each source plays its own sound; you hear it through the physics.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Every source first makes its sound exactly as it would standing still: a horn
note, a car horn and tyres, a train's horn and wheel clicks, a jet engine.
Nothing here bends a pitch. Then, for every sample you hear, physics.retarded
finds when that sound left the source, and we simply read the source's sound
at that moment. Reading it faster or slower than it was made is the Doppler
shift. Dividing by the distance makes it fade as it goes, and the direction it
came from sets the stereo pan.
"""
import numpy as np

from physics import CHAPTERS, FPS, FRAMES, RATE, boom_time, heard, retarded

N = FRAMES * RATE // FPS          # 2,880,000 stereo sample pairs: one minute
TAU = 2 * np.pi
rng = np.random.default_rng(343)


def tone(t, hz, recipe):
    return sum(a * np.sin(TAU * hz * k * t) for k, a in enumerate(recipe, 1))


def noise(t, low, high):
    """Shaped noise between two frequencies, normalized."""
    spec = np.fft.rfft(rng.standard_normal(len(t)))
    f = np.fft.rfftfreq(len(t), 1 / RATE)
    spec *= (f > low) / (1 + (f / high) ** 2)
    out = np.fft.irfft(spec, len(t))
    return out / (out.std() + 1e-12)


def gate(t, on, off, edge=0.04):
    """1 between on and off, with soft edges."""
    return np.clip((t - on) / edge, 0, 1) * np.clip((off - t) / edge, 0, 1)


def emitted(kind, tau):
    """What each source sounds like where it is, at its own times tau."""
    if kind == "horn":
        # A steady 440 Hz horn note, the same all chapter long.
        return 0.5 * tone(tau, 440, [1, .5, .35, .2, .12]) * gate(tau, 0.3, 9.6, 0.3)
    if kind == "car":
        # A car horn: two notes a major third apart, buzzy with odd harmonics,
        # held as it passes. Under it, tyres on the road and the engine.
        horn = sum(tone(tau, hz, [1, 0, .33, 0, .2, 0, .14]) for hz in (392, 494)) * gate(tau, 3.0, 12.5, 0.06)
        road = 0.5 * noise(tau, 60, 1600) + 0.25 * tone(tau, 87, [1, .5, .3])
        return 0.35 * horn + 0.35 * road
    if kind == "train":
        # A three-note horn, sounded long, long, short, long, as at a crossing.
        chord = sum(tone(tau, hz, [1, .6, .4, .25, .15]) for hz in (311, 370, 466))
        blasts = sum(gate(tau, on, off, 0.08) for on, off in ((2.0, 3.6), (4.0, 5.6), (6.0, 6.6), (7.0, 9.8)))
        # Wheels clicking over rail joints, a pair every 25 m of track.
        clicks = np.zeros_like(tau)
        for k in range(int(tau.max() / 0.4545) + 2):
            for offset in (0.0, 0.05):
                at = k * 0.4545 + offset
                since = np.maximum(tau - at, 0)
                clicks += (1 - np.exp(-since / 0.0005)) * np.exp(-since / 0.004) * (tau >= at)
        rumble = noise(tau, 40, 500)
        return 0.28 * chord * blasts + 0.5 * clicks * noise(tau, 800, 4000) + 0.3 * rumble
    if kind == "jet":
        # A jet engine: a roar of low noise with a whine riding on top.
        return 1.0 * noise(tau, 30, 900) + 0.15 * tone(tau, 1150, [1, .3])
    raise ValueError(kind)


def boom(seconds):
    """A sonic boom: an N-wave, a sudden rise, a fall, a sudden return, and its echo off the land."""
    t = np.arange(int(RATE * seconds)) / RATE
    n = np.where(t < 0.12, 1 - t / 0.06, 0.0)
    rumble = noise(t, 20, 160) * np.exp(-t / 0.7) * 0.25
    out = n + rumble
    return np.convolve(out, np.ones(24) / 24, "same")         # the air softens the edges a little


def render():
    """The minute as int16 stereo: every chapter heard through the retarded-time equation."""
    mix = np.zeros((2, N))
    for ch in CHAPTERS:
        first, last = int(ch["start"] * RATE), int(ch["end"] * RATE)
        t = np.arange(last - first) / RATE                     # time within the chapter
        tau1, tau2, ok1, ok2 = retarded(ch, t)
        # The source's own sound, made over every moment we might need to read.
        taus = [x[ok] for x, ok in ((tau1, ok1), (tau2, ok2)) if x is not None and ok.any()]
        lo = min(x.min() for x in taus) - 0.1 if taus else 0
        hi = max(x.max() for x in taus) + 0.1 if taus else 1
        grid = np.arange(lo, hi, 1 / RATE)
        source = emitted(ch["kind"], grid)
        reach = {"horn": 30.0, "car": 12.0, "train": 30.0, "jet": 420.0}[ch["kind"]]
        out = np.zeros((2, len(t)))
        bt = boom_time(ch)
        for tau, ok in ((tau1, ok1), (tau2, ok2)):
            if tau is None or not ok.any():
                continue
            r, pan, _ = heard(ch, tau)
            signal = np.interp(tau, grid, source) * reach / np.maximum(r, 6.0) * ok
            if bt is not None:
                # Right at the cone's edge the pitch races upward without limit;
                # the boom covers that instant.
                signal *= np.clip((t - bt) / 0.35, 0, 1)
            angle = (np.clip(pan, -1, 1) * 0.8 + 1) * np.pi / 4
            out[0] += np.cos(angle) * signal
            out[1] += np.sin(angle) * signal
        # Each pass is levelled on its own, keeping its swell as it comes close;
        # otherwise the boom would make everything before it a whisper.
        loudest = {"horn": 0.22, "car": 0.6, "train": 0.65, "jet": 0.55}[ch["kind"]]
        out *= loudest / max(1e-9, np.percentile(np.abs(out), 99.7))
        if bt is not None:
            b = boom(3.0) * 0.95
            at = int(bt * RATE)
            span = min(len(b), len(t) - at)
            out[:, at:at + span] += b[:span]
        edge = np.clip(t / 0.4, 0, 1) * np.clip((t[-1] - t) / 0.6, 0, 1)
        mix[:, first:last] += out * edge
    # Open air: a soft, steady breeze under everything, so that the jet's
    # silence sounds like silence outdoors, not a gap in the recording.
    air = np.arange(N) / RATE
    mix += 0.012 * np.vstack([noise(air, 80, 900), noise(air, 80, 900)]) * (0.7 + 0.3 * np.sin(TAU * air / 20))
    mix = np.tanh(1.1 * mix)
    return (mix.T * 0.98 * 32767).round().astype("<i2")
