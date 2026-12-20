"""Pure-stdlib stereo synthesizer for The Star-Builder's Tree.

Synthesizes a 42.0-second upbeat G-major winter waltz at 48 kHz 16-bit stereo
with circular buffer wrapping so every note tail, pad crossfade, and stereo
shimmer reflection flows across frame 839 -> frame 0 with zero click and no
volume dip.

    python3 sound.py    # synthesize and print RMS / seam diagnostics

Standard library only. Writes no files and uses no network.
"""

from __future__ import annotations

import array
import math
import random

from score import (
    BAR_SEC,
    CHORDS,
    EVENTS,
    LOOP,
    SAMPLE_RATE,
    TOTAL_SAMPLES,
)

TWO_PI = 2.0 * math.pi


def midi_to_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power stereo pan law for pan in [-1, 1]."""
    angle = (pan + 1.0) * (math.pi * 0.25)
    return math.cos(angle), math.sin(angle)


def _add_circular(
    buf_l: array.array,
    buf_r: array.array,
    start: int,
    mono: list[float],
    gl: float,
    gr: float,
) -> None:
    """Mix a mono voice into the stereo buffer with circular loop wrapping."""
    n = TOTAL_SAMPLES
    pos = start % n
    for s in mono:
        buf_l[pos] += s * gl
        buf_r[pos] += s * gr
        pos += 1
        if pos == n:
            pos = 0


def _synth_celesta(hz: float, dur: float, vel: float) -> list[float]:
    """Warm glassy celesta: pure bell-like fundamental with gentle upper shimmer."""
    total = int((dur + 0.65) * SAMPLE_RATE)
    out = [0.0] * total
    w1 = TWO_PI * hz / SAMPLE_RATE
    w2 = w1 * 2.0
    w3 = w1 * 3.004
    w4 = w1 * 4.012
    attack = int(0.008 * SAMPLE_RATE)
    amp = 0.24 * vel
    for i in range(total):
        t = i / SAMPLE_RATE
        env_a = (i / attack) if i < attack else 1.0
        d1 = math.exp(-t * 2.6)
        d2 = math.exp(-t * 5.2)
        d3 = math.exp(-t * 9.0)
        d4 = math.exp(-t * 14.0)
        s = (
            1.00 * d1 * math.sin(w1 * i)
            + 0.34 * d2 * math.sin(w2 * i)
            + 0.14 * d3 * math.sin(w3 * i)
            + 0.06 * d4 * math.sin(w4 * i)
        )
        out[i] = s * env_a * amp
    return out


def _synth_glock(hz: float, dur: float, vel: float) -> list[float]:
    """Sparkling crystalline glockenspiel chime with classic metallic bar overtone."""
    total = int((dur + 0.70) * SAMPLE_RATE)
    out = [0.0] * total
    w1 = TWO_PI * hz / SAMPLE_RATE
    w2 = w1 * 2.756   # classic glockenspiel bar 2nd mode
    w3 = w1 * 5.404   # crystalline upper sparkle
    attack = int(0.003 * SAMPLE_RATE)
    amp = 0.20 * vel
    for i in range(total):
        t = i / SAMPLE_RATE
        env_a = (i / attack) if i < attack else 1.0
        d1 = math.exp(-t * 3.4)
        d2 = math.exp(-t * 9.5)
        d3 = math.exp(-t * 18.0)
        s = (
            1.00 * d1 * math.sin(w1 * i)
            + 0.26 * d2 * math.sin(w2 * i)
            + 0.08 * d3 * math.sin(w3 * i)
        )
        out[i] = s * env_a * amp
    return out


def _synth_bass(hz: float, dur: float, vel: float) -> list[float]:
    """Warm plucked pizzicato cello/bass grounding beat 1 of the winter waltz."""
    total = int((dur + 0.35) * SAMPLE_RATE)
    out = [0.0] * total
    w1 = TWO_PI * hz / SAMPLE_RATE
    w2 = w1 * 2.0
    w3 = w1 * 3.0
    attack = int(0.006 * SAMPLE_RATE)
    amp = 0.34 * vel
    for i in range(total):
        t = i / SAMPLE_RATE
        env_a = (i / attack) if i < attack else 1.0
        d1 = math.exp(-t * 3.8)
        d2 = math.exp(-t * 8.2)
        d3 = math.exp(-t * 15.0)
        s = (
            1.00 * d1 * math.sin(w1 * i)
            + 0.42 * d2 * math.sin(w2 * i)
            + 0.14 * d3 * math.sin(w3 * i)
        )
        out[i] = s * env_a * amp
    return out


def _synth_sleigh_bell(vel: float, seed: int) -> list[float]:
    """Light, cheery winter sleigh-bell shimmer using deterministic metallic modes."""
    total = int(0.24 * SAMPLE_RATE)
    out = [0.0] * total
    rng = random.Random(seed)
    # 6 bright inharmonic jingle bell partials in 3.6..7.8 kHz
    modes = [
        (TWO_PI * rng.uniform(3600.0, 7800.0) / SAMPLE_RATE, rng.uniform(0.0, TWO_PI), rng.uniform(16.0, 28.0))
        for _ in range(6)
    ]
    attack = int(0.012 * SAMPLE_RATE)
    amp = 0.052 * vel
    for i in range(total):
        t = i / SAMPLE_RATE
        env_a = (i / attack) if i < attack else 1.0
        # Soft double-shake envelope
        shake = 0.72 + 0.28 * math.sin(TWO_PI * 19.0 * t)
        s = 0.0
        for w, ph, dec in modes:
            s += math.sin(w * i + ph) * math.exp(-t * dec)
        out[i] = (s / len(modes)) * env_a * shake * amp
    return out


def _add_winter_pad(buf_l: array.array, buf_r: array.array) -> None:
    """Warm, gently breathing winter string pad across all 28 bars (circular)."""
    bar_samples = int(round(BAR_SEC * SAMPLE_RATE))
    xfade = int(0.32 * SAMPLE_RATE)
    total_bar = bar_samples + xfade

    for bar, (_, _, midis) in enumerate(CHORDS):
        # Pad stays gently warm across the whole loop (including Bar 27 -> Bar 0!)
        # and swells richly for the crowning star climax (Bars 17-24).
        if bar == 17:
            level = 0.145
        elif 18 <= bar <= 24:
            level = 0.150
        elif 12 <= bar <= 16:
            level = 0.110
        elif 4 <= bar <= 11:
            level = 0.095
        else:
            # Bars 0-3 and 25-27: gentle, continuous cozy winter bed across seam
            level = 0.082

        start = bar * bar_samples
        n = TOTAL_SAMPLES
        # Precompute angular velocities for detuned stereo pair per chord tone
        voices = []
        for idx, m in enumerate(midis):
            hz = midi_to_hz(m)
            pan = -0.45 + 0.90 * (idx / max(1, len(midis) - 1))
            gl, gr = pan_gains(pan)
            voices.append((
                TWO_PI * hz * 0.9985 / SAMPLE_RATE,
                TWO_PI * hz * 1.0015 / SAMPLE_RATE,
                gl,
                gr,
            ))

        scale = level / len(voices)
        pos = start % n
        for i in range(total_bar):
            # Smooth raised-cosine crossfade at bar edges
            if i < xfade:
                env = 0.5 - 0.5 * math.cos(math.pi * i / xfade)
            elif i >= bar_samples:
                env = 0.5 + 0.5 * math.cos(math.pi * (i - bar_samples) / xfade)
            else:
                env = 1.0
            # Brief breathable dip on Bar 17 beat 0 right before star ignition!
            if bar == 17 and i < int(0.48 * SAMPLE_RATE):
                env *= 0.35

            sl = 0.0
            sr = 0.0
            for wa, wb, gl, gr in voices:
                v = 0.55 * math.sin(wa * i) + 0.45 * math.sin(wb * i)
                sl += v * gl
                sr += v * gr
            g = env * scale
            buf_l[pos] += sl * g
            buf_r[pos] += sr * g
            pos += 1
            if pos == n:
                pos = 0


def _apply_circular_shimmer(buf_l: array.array, buf_r: array.array) -> None:
    """Add gentle stereo winter-hall shimmer delay wrapped modulo TOTAL_SAMPLES."""
    n = TOTAL_SAMPLES
    taps = (
        (int(0.089 * SAMPLE_RATE), 0.16, 0.07),
        (int(0.173 * SAMPLE_RATE), 0.07, 0.13),
        (int(0.281 * SAMPLE_RATE), 0.09, 0.06),
    )
    src_l = array.array("d", buf_l)
    src_r = array.array("d", buf_r)
    for delay, wl, wr in taps:
        for i in range(n):
            j = (i - delay) % n
            buf_l[i] += src_r[j] * wl + src_l[j] * (wr * 0.4)
            buf_r[i] += src_l[j] * wr + src_r[j] * (wl * 0.4)


def render_pcm() -> bytes:
    """Synthesize the complete 42.0 s 48 kHz 16-bit stereo PCM audio track."""
    buf_l = array.array("d", [0.0]) * TOTAL_SAMPLES
    buf_r = array.array("d", [0.0]) * TOTAL_SAMPLES

    # 1. Lush circular winter string pad
    _add_winter_pad(buf_l, buf_r)

    # 2. All timed note events (celesta, glockenspiel, pizzicato bass, sleigh bells)
    bell_idx = 0
    for ev in EVENTS:
        start = int(round(ev.time * SAMPLE_RATE)) % TOTAL_SAMPLES
        gl, gr = pan_gains(ev.pan)
        if ev.voice == "celesta":
            mono = _synth_celesta(midi_to_hz(ev.midi), ev.dur, ev.vel)
        elif ev.voice == "glock":
            mono = _synth_glock(midi_to_hz(ev.midi), ev.dur, ev.vel)
        elif ev.voice == "bass":
            mono = _synth_bass(midi_to_hz(ev.midi), ev.dur, ev.vel)
        else:
            bell_idx += 1
            mono = _synth_sleigh_bell(ev.vel, 1000 + bell_idx)
        _add_circular(buf_l, buf_r, start, mono, gl, gr)

    # 3. Circular stereo winter-hall shimmer
    _apply_circular_shimmer(buf_l, buf_r)

    # 4. Warm soft-clipping + peak normalization to -1.5 dBFS (0.84)
    peak = 1e-9
    for i in range(TOTAL_SAMPLES):
        al = abs(buf_l[i])
        ar = abs(buf_r[i])
        if al > peak:
            peak = al
        if ar > peak:
            peak = ar

    drive = 1.15 / peak if peak > 0.0 else 1.0
    norm_peak = math.tanh(1.15)
    scale = (0.84 * 32767.0) / norm_peak

    pcm = array.array("h", [0]) * (TOTAL_SAMPLES * 2)
    for i in range(TOTAL_SAMPLES):
        sl = int(round(math.tanh(buf_l[i] * drive) * scale))
        sr = int(round(math.tanh(buf_r[i] * drive) * scale))
        pcm[i * 2] = max(-32768, min(32767, sl))
        pcm[i * 2 + 1] = max(-32768, min(32767, sr))

    # Lab Player expects little-endian signed 16-bit PCM
    if array.array("h", [1]).tobytes() != b"\x01\x00":
        pcm.byteswap()
    return pcm.tobytes()


if __name__ == "__main__":
    import struct
    raw = render_pcm()
    samples = struct.unpack(f"<{len(raw)//2}h", raw)
    # Check seam continuity and RMS of last 0.5 s vs first 0.5 s
    half_sec = int(0.5 * SAMPLE_RATE) * 2
    rms_start = math.sqrt(sum(s * s for s in samples[:half_sec]) / half_sec) / 32768.0
    rms_end = math.sqrt(sum(s * s for s in samples[-half_sec:]) / half_sec) / 32768.0
    seam_jump_l = abs(samples[0] - samples[-2]) / 32768.0
    seam_jump_r = abs(samples[1] - samples[-1]) / 32768.0
    print(f"PCM bytes: {len(raw):,} ({LOOP:.1f} s @ {SAMPLE_RATE} Hz stereo)")
    print(f"RMS first 0.5 s: {20*math.log10(max(1e-9, rms_start)):.2f} dBFS | last 0.5 s: {20*math.log10(max(1e-9, rms_end)):.2f} dBFS")
    print(f"Seam sample delta: L={seam_jump_l:.5f}, R={seam_jump_r:.5f}")
