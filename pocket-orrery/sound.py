"""Pure standard-library stereo synthesizer for Pocket Orrery.

Reads the orbital event timeline from score.py and renders 24 seconds of
48 kHz 16-bit stereo PCM. Every decay tail wraps around the end of the buffer
using modular indexing so the loop seam (sample N-1 -> 0) is completely silent
of clicks or jumps.
"""

from __future__ import annotations

import array
import math
import wave
from pathlib import Path

from score import CHORDS, EVENTS, NOTE_HZ, SAMPLE_RATE, SECONDS, TOTAL_SAMPLES

# A 4096-entry lookup table turns expensive per-sample trig into fast indexing,
# keeping pure-Python synthesis down to a few seconds with no third-party libs.
TABLE_SIZE = 4096
TABLE_MASK = TABLE_SIZE - 1
SIN_TABLE = [math.sin(2.0 * math.pi * i / TABLE_SIZE) for i in range(TABLE_SIZE)]


def _pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power stereo panning (-1 = left, +1 = right)."""
    angle = (pan + 1.0) * (math.pi * 0.25)
    return math.cos(angle), math.sin(angle)


def _add_pad(left: array.array, right: array.array) -> None:
    """Render four 6-second lush brass-string chords with raised-cosine crossfades."""
    chord_samples = TOTAL_SAMPLES // len(CHORDS)
    fade = int(SAMPLE_RATE * 1.1)  # Smooth 1.1 s overlap across chord changes
    sin_tbl = SIN_TABLE
    mask = TABLE_MASK
    scale = TABLE_SIZE / SAMPLE_RATE

    for c_idx, (_, notes) in enumerate(CHORDS):
        start = c_idx * chord_samples
        length = chord_samples + fade
        freqs = [NOTE_HZ[n] for n in notes]
        # Slight stereo detune (+0.35% / -0.35%) creates warm chorus width.
        steps_l = [f * 0.9985 * scale for f in freqs]
        steps_r = [f * 1.0015 * scale for f in freqs]
        gains = [0.062, 0.048, 0.036, 0.030, 0.026]

        phases_l = [0.0] * len(freqs)
        phases_r = [0.0] * len(freqs)

        for i in range(length):
            # Raised-cosine fade in and fade out for seamless chord overlap.
            if i < fade:
                env = 0.5 - 0.5 * math.cos(math.pi * i / fade)
            elif i > length - fade:
                env = 0.5 - 0.5 * math.cos(math.pi * (length - i) / fade)
            else:
                env = 1.0

            # Gentle breathing LFO tied to the 24 s loop (4 swells per loop).
            idx = (start + i) % TOTAL_SAMPLES
            swell = 0.85 + 0.15 * sin_tbl[int((idx * 4 * TABLE_SIZE) // TOTAL_SAMPLES) & mask]
            amp = env * swell

            sl = 0.0
            sr = 0.0
            for v in range(len(freqs)):
                pl = phases_l[v]
                pr = phases_r[v]
                g = gains[v]
                # Fundamental + gentle second harmonic for warm brass body.
                sl += g * (sin_tbl[int(pl) & mask] + 0.22 * sin_tbl[int(pl * 2.0) & mask])
                sr += g * (sin_tbl[int(pr) & mask] + 0.22 * sin_tbl[int(pr * 2.0) & mask])
                phases_l[v] = pl + steps_l[v]
                phases_r[v] = pr + steps_r[v]

            left[idx] += sl * amp
            right[idx] += sr * amp


def _add_voice(
    left: array.array,
    right: array.array,
    start_sec: float,
    freq: float,
    pan: float,
    gain: float,
    decay: float,
    kind: str,
) -> None:
    """Synthesize one plucked, struck, or ticking voice with circular wrap."""
    start = int(round(start_sec * SAMPLE_RATE)) % TOTAL_SAMPLES
    gl, gr = _pan_gains(pan)
    sin_tbl = SIN_TABLE
    mask = TABLE_MASK
    scale = TABLE_SIZE / SAMPLE_RATE

    # Voice-specific harmonic recipes (additive + simple FM bell modulation).
    if kind == "celesta":
        duration = min(decay * 3.8, 4.5)
        attack = int(SAMPLE_RATE * 0.005)
        step1 = freq * scale
        step2 = freq * 2.0 * scale
        step3 = freq * 4.02 * scale  # Slight metallic glass overtone
    elif kind == "harp":
        duration = min(decay * 3.5, 5.5)
        attack = int(SAMPLE_RATE * 0.008)
        step1 = freq * scale
        step2 = freq * 2.0 * scale
        step3 = freq * 3.0 * scale
    elif kind == "moon":
        duration = min(decay * 3.8, 3.2)
        attack = int(SAMPLE_RATE * 0.004)
        step1 = freq * scale
        step2 = freq * 2.756 * scale  # Inharmonic silver-bell partial
        step3 = freq * 5.404 * scale
    elif kind == "syzygy":
        duration = min(decay * 3.2, 8.0)
        attack = int(SAMPLE_RATE * 0.045)
        step1 = freq * scale
        step2 = freq * 2.002 * scale
        step3 = freq * 3.005 * scale
    else:  # "tick" — crisp clockwork escapement impulse
        duration = 0.09
        attack = int(SAMPLE_RATE * 0.001)
        step1 = freq * scale
        step2 = freq * 2.41 * scale
        step3 = freq * 4.17 * scale

    n_samples = int(duration * SAMPLE_RATE)
    decay_rate = math.exp(-1.0 / max(1.0, decay * SAMPLE_RATE))
    fast_rate = math.exp(-1.0 / max(1.0, decay * 0.28 * SAMPLE_RATE))

    env = 1.0
    bright = 1.0
    p1 = p2 = p3 = 0.0
    inv_attack = 1.0 / max(1, attack)

    for i in range(n_samples):
        a = (i * inv_attack) if i < attack else 1.0
        if kind == "celesta":
            s = (
                sin_tbl[int(p1) & mask]
                + 0.35 * bright * sin_tbl[int(p2) & mask]
                + 0.16 * bright * sin_tbl[int(p3) & mask]
            )
        elif kind == "harp":
            s = (
                sin_tbl[int(p1) & mask]
                + 0.42 * bright * sin_tbl[int(p2) & mask]
                + 0.18 * bright * bright * sin_tbl[int(p3) & mask]
            )
        elif kind == "moon":
            s = (
                0.78 * sin_tbl[int(p1) & mask]
                + 0.26 * bright * sin_tbl[int(p2) & mask]
                + 0.08 * bright * sin_tbl[int(p3) & mask]
            )
        elif kind == "syzygy":
            # Slow shimmer on the grand alignment chord
            shimmer = 0.85 + 0.15 * sin_tbl[int(i * 3.5 * scale) & mask]
            s = shimmer * (
                sin_tbl[int(p1) & mask]
                + 0.32 * bright * sin_tbl[int(p2) & mask]
                + 0.14 * bright * sin_tbl[int(p3) & mask]
            )
        else:  # tick
            s = (
                0.55 * sin_tbl[int(p1) & mask]
                + 0.35 * sin_tbl[int(p2) & mask]
                + 0.20 * sin_tbl[int(p3) & mask]
            )

        val = s * a * env * gain
        idx = (start + i) % TOTAL_SAMPLES
        left[idx] += val * gl
        right[idx] += val * gr

        env *= decay_rate
        bright *= fast_rate
        p1 += step1
        p2 += step2
        p3 += step3


def render_pcm() -> bytes:
    """Render the full 24-second stereo loop as signed 16-bit little-endian PCM."""
    left = array.array("d", [0.0]) * TOTAL_SAMPLES
    right = array.array("d", [0.0]) * TOTAL_SAMPLES

    # 1. Warm four-chord astronomical pad
    _add_pad(left, right)

    # 2. All planetary chimes, moon bells, syzygy swells, and escapement ticks
    for ev in EVENTS:
        _add_voice(left, right, ev.time, ev.freq, ev.pan, ev.gain, ev.decay, ev.kind)

    # 3. Gentle tanh soft-limiter and normalization to ~-1.5 dBFS peak headroom
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-6)
    drive = 0.86 / peak
    pcm = array.array("h", [0]) * (TOTAL_SAMPLES * 2)
    tanh = math.tanh
    for i in range(TOTAL_SAMPLES):
        sl = tanh(left[i] * drive * 1.12) / tanh(1.12)
        sr = tanh(right[i] * drive * 1.12) / tanh(1.12)
        pcm[i * 2] = int(max(-32767, min(32767, round(sl * 30500.0))))
        pcm[i * 2 + 1] = int(max(-32767, min(32767, round(sr * 30500.0))))

    if pcm.itemsize != 2:
        raise RuntimeError("Expected 16-bit signed array")
    return pcm.tobytes()


def write_wav(path: Path) -> None:
    """Write the rendered loop as a standard stereo WAV file."""
    pcm = render_pcm()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)
    print(f"Wrote {path} ({len(pcm):,} PCM bytes, {SECONDS}s @ {SAMPLE_RATE} Hz)")


if __name__ == "__main__":
    write_wav(Path(__file__).with_name("pocket-orrery.wav"))
