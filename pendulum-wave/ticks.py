"""Pendulum Wave: the sound.

MIT License. Copyright (c) 2026 Rari-One.

Each pendulum plays one soft wooden note every time it reaches the left-hand end
of its swing. The twelve notes climb a minor pentatonic scale from the longest
pendulum (low) to the shortest (high), and each is panned to where its pendulum
hangs. Because the swing counts are 24, 25, ... 35 per loop, the notes form a
polyrhythm of 24 against 25 against ... against 35. At the very start and end of
the loop all twelve land on the same instant and sound as one chord. Then they
drift apart into a rolling pattern and come back.

Needs NumPy. Every random choice uses a fixed seed, so the audio is the same on
every run. Run `python ticks.py` to print the loudness figures.
"""
import numpy as np

from pendulums import BASE, FPS, FRAMES, N, SWINGS

RATE = 48000
LOOP = RATE * FRAMES // FPS                       # 1,536,000 sample pairs, exactly one visual loop
SEMITONES = [0, 3, 5, 7, 10, 12, 15, 17, 19, 22, 24, 27]   # A minor pentatonic, A3 up to C6
TARGET_RMS_DB = -14.0                             # mean level of the finished mix
CEILING_DB = -1.5                                 # no sample goes above this


def hz(i):
    return 220.0 * 2 ** (SEMITONES[i] / 12)


def pan(i):
    """-0.72 (left) for the longest pendulum to +0.72 (right) for the shortest."""
    return -0.72 + 1.44 * i / (N - 1)


def tick_times(i):
    """Sample positions of every left-hand turn of pendulum i in one loop.
    A turn happens once per swing, so the times are k / swings of the loop (k = 0 ... swings - 1).
    k = 0 is the start of the loop, which every pendulum shares: that is the chord."""
    return [LOOP * k / SWINGS[i] for k in range(SWINGS[i])]


def voice(i):
    """One wooden bar: a fundamental, a fast-dying partial near 4x for the 'wood', and a
    tiny noise click. Low notes ring longer than high ones."""
    rng = np.random.default_rng(1000 + i)
    ring = 0.34 - 0.16 * i / (N - 1)                           # decay time in seconds
    t = np.arange(int(RATE * ring * 7)) / RATE
    tone = np.sin(2 * np.pi * hz(i) * t) * np.exp(-t / ring)
    tone += 0.32 * np.sin(2 * np.pi * hz(i) * 3.97 * t) * np.exp(-t / (ring * 0.16))
    click = rng.standard_normal(len(t)) * np.exp(-t / 0.0025) * 0.10
    attack = np.minimum(t / 0.0012, 1.0)                       # 1.2 ms ramp, so no click at the start
    return (tone + click) * attack * (440.0 / hz(i)) ** 0.18   # even out low and high a little


def place(buf, wave, at):
    """Add `wave` into the circular buffer `buf` starting at sample `at`.
    Anything past the end wraps round to the start: this is what makes the loop seamless."""
    start = int(round(at)) % len(buf)
    end = start + len(wave)
    if end <= len(buf):
        buf[start:end] += wave
    else:
        cut = len(buf) - start
        buf[start:] += wave[:cut]
        buf[:end - len(buf)] += wave[cut:]


def circular_room(dry):
    """A small room made of delayed copies. np.roll wraps, so the echoes of the last
    notes land on the first ones, the same way the notes themselves wrap."""
    out = dry.copy()
    for delay, gain, flip in ((0.029, 0.30, 1), (0.047, 0.24, -1), (0.083, 0.17, 1), (0.131, 0.12, -1), (0.197, 0.07, 1)):
        copy = np.roll(dry, int(delay * RATE), axis=0) * gain
        out += copy[:, ::flip]                                  # alternate sides for width
    return out


def air():
    """A very quiet low hush. Noise is filtered in the frequency domain over exactly one
    loop, so it is periodic: its end is its beginning."""
    rng = np.random.default_rng(2026)
    spectrum = np.fft.rfft(rng.standard_normal((LOOP, 2)), axis=0)
    freq = np.fft.rfftfreq(LOOP, 1 / RATE)[:, None]
    spectrum *= 1.0 / (1.0 + (freq / 350.0) ** 2)
    return np.fft.irfft(spectrum, n=LOOP, axis=0)


def soft_limit(x, ceiling):
    """Round off the few peaks (the all-twelve chord) instead of clipping them.
    Smooth and instant, so it is also periodic."""
    knee = 0.55 * ceiling
    over = np.abs(x) - knee
    squash = np.where(over > 0, knee + (ceiling - knee) * np.tanh(np.maximum(over, 0) / (ceiling - knee)), np.abs(x))
    return np.sign(x) * squash


def db(x):
    return 20 * np.log10(max(x, 1e-12))


def render():
    """The stereo track for one loop, as an array of shape (LOOP, 2) with values in -1 ... 1."""
    dry = np.zeros((LOOP, 2))
    for i in range(N):
        wave = voice(i)
        left, right = np.sqrt((1 - pan(i)) / 2), np.sqrt((1 + pan(i)) / 2)   # equal-power pan
        stereo = np.stack([wave * left, wave * right], axis=1)
        for at in tick_times(i):
            place(dry, stereo, at)
    mix = circular_room(dry)
    hush = air()
    mix += hush * (0.05 * np.std(mix) / np.std(hush))          # a low hush about 26 dB under the notes
    # Set the mean level, then round off whatever pokes above the ceiling.
    mix *= 10 ** (TARGET_RMS_DB / 20) / np.sqrt(np.mean(mix ** 2))
    return soft_limit(mix, 10 ** (CEILING_DB / 20))


def to_pcm(mix):
    """Headerless signed 16-bit little-endian stereo, the layout the player expects."""
    return np.clip(np.round(mix * 32767), -32768, 32767).astype("<i2").tobytes()


if __name__ == "__main__":
    m = render()
    print(f"{LOOP:,} sample pairs = {LOOP / RATE:.1f} s, {sum(SWINGS):,} notes")
    print(f"mean level {db(np.sqrt(np.mean(m ** 2))):.1f} dB, peak {db(np.abs(m).max()):.2f} dB")
