"""Murmuration — the sound of wind and wings.

No melody, no voice. Three layers, all looped exactly once per visual
loop (1,024,000 stereo pairs at 48 kHz):

- a wind bed, lowpassed noise that breathes twice per loop;
- wing flutters, band-passed noise whose loudness follows the flock —
  it swells when the flock balls up at a turn or splits, and it pans
  across the stereo field as the flock sweeps left and right;
- a low drone, three sines tuned to whole cycles of the loop so the
  last sample flows into the first.

Technique: the wind and the flutter are made periodic on purpose.
Their noise is synthesised in the frequency domain, where every
component completes a whole number of cycles in the loop, and every
envelope is sampled once per video frame and wrapped around, so the
seam is continuous by construction rather than by a fade.

Run from this folder (Python 3.10+, NumPy 1.26.4):

    python score.py

That writes rwl/audio.pcm. The picture comes from murmuration.py.
"""

import numpy as np
from pathlib import Path

from murmuration import FRAMES, FPS, flock_state

SR = 48000
N = SR * FRAMES // FPS  # 1,024,000 stereo pairs, exactly one loop
SEED = 4217
HERE = Path(__file__).resolve().parent


def frame_grid():
    """Sample positions of the 512 video frames across the audio."""
    return np.arange(FRAMES)


def envelopes():
    """Per-frame envelopes, all periodic in 512 frames.

    Returns (wind_swell, flutter_env, drone_swell, pan), each 512 long.
    The flutter follows the flock: it swells when the flock is compact
    (balled up at a turn) and while it is split, and it pans with the
    flock's sweep across the sky.
    """
    t = frame_grid()
    xs = np.empty(FRAMES)
    compact = np.empty(FRAMES)
    split = np.empty(FRAMES)
    for i in range(FRAMES):
        x, _y, _speed, s, _sx, _sy, c = flock_state(i)
        xs[i] = x
        compact[i] = c
        split[i] = s
    ph = 2.0 * np.pi * t / FRAMES
    wind_swell = (0.62 + 0.38 * np.sin(2.0 * ph + 0.9)) * (
        0.85 + 0.15 * np.sin(ph)
    )
    flutter_env = 0.35 + 0.65 * (0.6 * compact + 0.4 * split)
    drone_swell = 0.8 + 0.2 * np.sin(ph + 2.0)
    pan = (xs - 60.0) / 42.0
    return wind_swell, flutter_env, drone_swell, pan


def periodic_noise(rng, shape):
    """Noise whose every component completes whole cycles in the loop.

    shape is an amplitude per FFT bin; random phases from the seeded
    generator. The inverse transform is exactly periodic over N.
    """
    freqs = np.fft.rfftfreq(N, 1.0 / SR)
    amp = shape(freqs)
    amp[0] = 0.0
    phase = rng.uniform(0.0, 2.0 * np.pi, size=amp.shape)
    spec = amp * np.exp(1j * phase)
    out = np.fft.irfft(spec, n=N)
    return out / np.sqrt(np.mean(out ** 2))


def wind_bed(rng):
    """Low wind: two independent periodic streams, one per ear."""
    shape = lambda f: 1.0 / np.sqrt(1.0 + (f / 220.0) ** 2)
    left = periodic_noise(rng, shape)
    right = periodic_noise(rng, shape)
    return left, right


def flutter(rng):
    """Wing noise: white noise band-passed to 350–750 Hz, periodic."""
    white = rng.standard_normal(N)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(N, 1.0 / SR)
    mask = np.zeros_like(freqs)
    lo = (freqs >= 300.0) & (freqs < 400.0)
    mid = (freqs >= 400.0) & (freqs <= 700.0)
    hi = (freqs > 700.0) & (freqs <= 800.0)
    mask[lo] = (freqs[lo] - 300.0) / 100.0
    mask[mid] = 1.0
    mask[hi] = (800.0 - freqs[hi]) / 100.0
    out = np.fft.irfft(spec * mask, n=N)
    return out / np.sqrt(np.mean(out ** 2))


def drone(n):
    """Low sines at whole cycles of the loop, so the seam is exact.

    1173, 1759 and 2347 cycles per loop: about 55, 82 and 110 Hz.
    """
    out = np.zeros(N)
    for cycles, amp in ((1173, 0.10), (1759, 0.06), (2347, 0.035)):
        out += amp * np.sin(2.0 * np.pi * cycles * n / N)
    return out


def render():
    """Mix the three layers and write rwl/audio.pcm (16-bit stereo)."""
    rng = np.random.default_rng(SEED)
    n = np.arange(N)
    wind_swell, flutter_env, drone_swell, pan = envelopes()

    def at_frame(values):
        """Lift a 512-point periodic envelope to all N samples."""
        xp = np.arange(FRAMES + 1)
        fp = np.concatenate([values, values[:1]])
        return np.interp(n * FRAMES / N, xp, fp)

    wind_l, wind_r = wind_bed(rng)
    flut = flutter(rng)
    # Wingbeat shimmer: exactly 150 cycles per loop, about 7 Hz.
    shimmer = 0.55 + 0.45 * np.sin(2.0 * np.pi * 150.0 * n / N)
    env = at_frame(flutter_env)
    swell = at_frame(wind_swell)
    dswell = at_frame(drone_swell)
    p = at_frame(pan)
    gl = np.cos((p + 1.0) * np.pi / 4.0)
    gr = np.sin((p + 1.0) * np.pi / 4.0)

    low = drone(n) * dswell
    left = 0.5 * wind_l * swell + 0.9 * flut * env * shimmer * gl + low
    right = 0.5 * wind_r * swell + 0.9 * flut * env * shimmer * gr + low
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)))
    gain = 0.85 / peak
    left *= gain
    right *= gain
    pcm = np.empty((N, 2), dtype=np.int16)
    pcm[:, 0] = np.clip(np.round(left * 32767.0), -32768, 32767)
    pcm[:, 1] = np.clip(np.round(right * 32767.0), -32768, 32767)
    data = pcm.astype("<i2").tobytes()
    (HERE / "rwl" / "audio.pcm").write_bytes(data)
    # Seam: the periodic construction means the end flows into the
    # start. Report the step across the boundary against the usual
    # step between neighbouring samples.
    step_l = abs(left[-1] - left[0])
    step_r = abs(right[-1] - right[0])
    typical = float(np.percentile(np.abs(np.diff(left)), 99))
    print(f"pairs: {N} ({N / SR:.3f} s @ {SR} Hz, stereo 16-bit)")
    print(f"bytes: {len(data)} (expected {N * 4})")
    print(f"peak before normalise: {peak:.3f}, gain: {gain:.3f}")
    print(f"seam step left: {step_l:.4f}, right: {step_r:.4f} "
          f"(99th-percentile step: {typical:.4f}, peak 0.85)")
    return data


if __name__ == "__main__":
    render()
