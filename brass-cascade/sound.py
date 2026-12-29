"""Stereo sound synthesizer for Brass Cascade (48 kHz, 16-bit PCM, seamless loop).

    python sound.py                  # writes brass-cascade.wav
    python sound.py --seed 42        # render a different seeded cascade
    python sound.py --out custom.wav # write to a chosen path

Standard library only. Synthesizes tuned vibraphone/metallophone bar strikes
for every brass pin impact, warm marimba resonator catches at the bottom row,
a 100 BPM pizzicato cello-register bass, soft mechanical escapement ticks,
an airy G-major pad, and a circular wrap-around Schroeder reverb.
"""
import argparse
import math
import random
import struct
import wave
from array import array
from pathlib import Path

import score

SR = score.SAMPLE_RATE
N_SAMPLES = int(round(score.LOOP * SR))   # 1,152,000 stereo pairs = 24.0 s
TABLE_SIZE = 2048


def make_wavetable(harmonics):
    """Build a normalized single-cycle wavetable from (harmonic, amplitude) pairs."""
    table = [0.0] * TABLE_SIZE
    for k, amp in harmonics:
        step = math.tau * k / TABLE_SIZE
        for i in range(TABLE_SIZE):
            table[i] += amp * math.sin(step * i)
    peak = max(abs(v) for v in table) or 1.0
    return [v / peak for v in table]


PAD_TABLE = make_wavetable([(1, 1.0), (2, 0.14), (3, 0.04)])
BASS_TABLE = make_wavetable([(1, 1.0), (2, 0.34), (3, 0.08)])


class LoopMix:
    """Stereo mixing buffer that wraps samples past N_SAMPLES back to index 0."""

    def __init__(self, length=N_SAMPLES):
        self.n = length
        self.left = array("d", [0.0]) * length
        self.right = array("d", [0.0]) * length

    def add_mono(self, start_sec, samples, gain=1.0, pan=0.0):
        """Mix a mono buffer into stereo using equal-power panning and wrap-around."""
        angle = (pan + 1.0) * (math.pi * 0.25)
        gl = gain * math.cos(angle)
        gr = gain * math.sin(angle)
        n = self.n
        left = self.left
        right = self.right
        idx = int(round(start_sec * SR)) % n
        for s in samples:
            left[idx] += s * gl
            right[idx] += s * gr
            idx += 1
            if idx == n:
                idx = 0

    def add_stereo(self, start_sec, left_s, right_s, gain=1.0):
        n = self.n
        left = self.left
        right = self.right
        idx = int(round(start_sec * SR)) % n
        for ls, rs in zip(left_s, right_s):
            left[idx] += ls * gain
            right[idx] += rs * gain
            idx += 1
            if idx == n:
                idx = 0


def pin_chime(freq, velocity):
    """Synthesize a tuned brass chime pin strike (undercut vibraphone bar model).

    Real vibraphone bars are arch-cut underneath so their second bending mode
    tunes to exactly 4.0x the fundamental (two octaves up), producing a bright,
    crystalline ring without muddy inharmonicity.
    """
    dur = 0.92
    count = int(SR * dur)
    out = array("d", [0.0]) * count

    w1 = math.tau * freq / SR
    w4 = math.tau * (freq * 4.0) / SR
    w_tap = math.tau * min(3800.0, freq * 2.756) / SR

    d1 = math.exp(-1.0 / (SR * 0.28))
    d4 = math.exp(-1.0 / (SR * 0.055))
    d_tap = math.exp(-1.0 / (SR * 0.008))

    e1 = 0.85 * velocity
    e4 = 0.24 * velocity
    e_tap = 0.16 * velocity
    att = int(SR * 0.002)

    for i in range(count):
        # Gentle 5.2 Hz vibraphone motor-vane tremolo on the sustaining tail.
        trem = 0.92 + 0.08 * math.sin(math.tau * 5.2 * i / SR)
        s = (e1 * math.sin(w1 * i) * trem
             + e4 * math.sin(w4 * i)
             + e_tap * math.sin(w_tap * i))
        e1 *= d1
        e4 *= d4
        e_tap *= d_tap
        if i < att:
            s *= i / att
        out[i] = s

    tail = int(SR * 0.025)
    for k in range(tail):
        out[count - 1 - k] *= k / tail
    return out


def resonator_hit(freq, velocity):
    """Synthesize a bottom brass resonator catch (warm marimba tube an octave down)."""
    dur = 0.78
    count = int(SR * dur)
    out = array("d", [0.0]) * count

    w1 = math.tau * freq / SR
    w2 = math.tau * (freq * 2.0) / SR
    w4 = math.tau * (freq * 3.98) / SR

    d1 = math.exp(-1.0 / (SR * 0.22))
    d2 = math.exp(-1.0 / (SR * 0.11))
    d4 = math.exp(-1.0 / (SR * 0.032))

    e1 = 0.95 * velocity
    e2 = 0.30 * velocity
    e4 = 0.16 * velocity
    att = int(SR * 0.003)

    for i in range(count):
        s = e1 * math.sin(w1 * i) + e2 * math.sin(w2 * i) + e4 * math.sin(w4 * i)
        e1 *= d1
        e2 *= d2
        e4 *= d4
        if i < att:
            s *= i / att
        out[i] = s

    tail = int(SR * 0.02)
    for k in range(tail):
        out[count - 1 - k] *= k / tail
    return out


def pizzicato_bass(freq, velocity):
    """Warm plucked cello-register bass note (no bar-overlap mud)."""
    dur = 0.65
    count = int(SR * dur)
    size = len(BASS_TABLE)
    inc = freq * size / SR
    ph = 0.0
    decay = math.exp(-1.0 / (SR * 0.21))
    env = velocity
    att = int(SR * 0.006)
    out = array("d", [0.0]) * count

    for i in range(count):
        idx = int(ph)
        frac = ph - idx
        idx2 = (idx + 1) & (size - 1)
        val = BASS_TABLE[idx] + frac * (BASS_TABLE[idx2] - BASS_TABLE[idx])
        ph = (ph + inc) % size
        s = val * env
        env *= decay
        if i < att:
            s *= i / att
        out[i] = s
    return out


def escapement_tick(accent=False):
    """Crisp, woody clockwork tick (pure damped sine burst, zero noise static)."""
    dur = 0.035
    count = int(SR * dur)
    out = array("d", [0.0]) * count
    f = 1320.0 if accent else 980.0
    w = math.tau * f / SR
    d = math.exp(-1.0 / (SR * 0.0045))
    env = 0.22 if accent else 0.12
    for i in range(count):
        out[i] = env * math.sin(w * i)
        env *= d
    return out


def render_pad_note(freq, dur, amp, detune=0.0014):
    """Render a stereo detuned pad voice with a raised-cosine envelope."""
    count = int(SR * dur)
    size = len(PAD_TABLE)
    inc_l = freq * (1.0 - detune) * size / SR
    inc_r = freq * (1.0 + detune) * size / SR
    ph_l = 0.0
    ph_r = size * 0.28

    left = array("d", [0.0]) * count
    right = array("d", [0.0]) * count
    att = min(count // 2, int(SR * 0.45))
    rel = min(count // 2, int(SR * 0.55))
    sustain_end = max(att, count - rel)

    for i in range(count):
        if i < att:
            env = 0.5 - 0.5 * math.cos(math.pi * i / att)
        elif i >= sustain_end:
            env = 0.5 + 0.5 * math.cos(math.pi * (i - sustain_end) / max(1, count - sustain_end))
        else:
            env = 1.0
        g = amp * env

        il = int(ph_l)
        fl = ph_l - il
        il2 = (il + 1) & (size - 1)
        left[i] = g * (PAD_TABLE[il] + fl * (PAD_TABLE[il2] - PAD_TABLE[il]))

        ir = int(ph_r)
        fr = ph_r - ir
        ir2 = (ir + 1) & (size - 1)
        right[i] = g * (PAD_TABLE[ir] + fr * (PAD_TABLE[ir2] - PAD_TABLE[ir]))

        ph_l = (ph_l + inc_l) % size
        ph_r = (ph_r + inc_r) % size

    return left, right


def add_groove_and_pad(mix):
    """Lay down the 10-bar pizzicato bass, soft escapement pulse and airy pad."""
    tick_hi = escapement_tick(accent=True)
    tick_lo = escapement_tick(accent=False)

    for bar, (_, bass_midi, voices) in enumerate(score.CHORDS):
        bar_start = bar * score.BAR_SEC
        bass_f = score.hz(bass_midi)
        fifth_f = score.hz(bass_midi + 7)

        # Bouncy pizzicato bass on beat 1, beat 3, and a light fifth pickup on beat 4.5.
        mix.add_mono(bar_start, pizzicato_bass(bass_f, 0.85), gain=0.22, pan=0.0)
        mix.add_mono(bar_start + 2.0 * score.BEAT_SEC, pizzicato_bass(bass_f, 0.68), gain=0.20, pan=0.0)
        if 2 <= bar <= 7:
            mix.add_mono(bar_start + 3.5 * score.BEAT_SEC, pizzicato_bass(fifth_f, 0.52), gain=0.18, pan=0.0)

        # Soft wooden clockwork tick on quarter-note beats (stronger during Cascade climax).
        tick_gain = 0.14 if (2 <= bar <= 7) else 0.08
        for beat in range(4):
            t_tick = bar_start + beat * score.BEAT_SEC
            mix.add_mono(t_tick, tick_hi if beat in (1, 3) else tick_lo, gain=tick_gain, pan=0.12 if beat % 2 else -0.12)

        # Subtle open-voicing harmonic pad lifting Acts II and III.
        pad_scale = 1.0 if (2 <= bar <= 7) else 0.62
        pad_dur = score.BAR_SEC + 0.18
        for vi, midi in enumerate(voices):
            gain = (0.032 if vi < 2 else 0.024) * pad_scale
            pl, pr = render_pad_note(score.hz(midi), pad_dur, amp=gain)
            mix.add_stereo(bar_start, pl, pr)


def schroeder_reverb(left, right, wet=0.24):
    """Circular wrap-around Schroeder reverb (4 comb + 2 all-pass filters)."""
    n = len(left)
    comb_delays_l = [1557, 1617, 1491, 1422]
    comb_delays_r = [1580, 1640, 1514, 1445]
    comb_gains = [0.72, 0.70, 0.73, 0.71]
    ap_delays = [225, 556]
    ap_gain = 0.5

    def process_channel(src, delays):
        preroll = int(SR * 1.1)
        acc = array("d", [0.0]) * n
        for d, g in zip(delays, comb_gains):
            buf = [0.0] * d
            p = 0
            for i in range(n - preroll, n):
                y = buf[p]
                buf[p] = src[i] + g * y
                p += 1
                if p == d:
                    p = 0
            for i in range(n):
                y = buf[p]
                buf[p] = src[i] + g * y
                acc[i] += y * 0.25
                p += 1
                if p == d:
                    p = 0

        sig = acc
        for d in ap_delays:
            buf = [0.0] * d
            p = 0
            out = array("d", [0.0]) * n
            for i in range(n - preroll, n):
                x = sig[i]
                delayed = buf[p]
                buf[p] = x + ap_gain * delayed
                p += 1
                if p == d:
                    p = 0
            for i in range(n):
                x = sig[i]
                delayed = buf[p]
                y = -ap_gain * x + delayed
                buf[p] = x + ap_gain * delayed
                out[i] = y
                p += 1
                if p == d:
                    p = 0
            sig = out
        return sig

    wet_l = process_channel(left, comb_delays_l)
    wet_r = process_channel(right, comb_delays_r)
    dry = 1.0 - wet * 0.42
    out_l = array("d", [0.0]) * n
    out_r = array("d", [0.0]) * n
    for i in range(n):
        out_l[i] = left[i] * dry + wet_l[i] * wet
        out_r[i] = right[i] * dry + wet_r[i] * wet
    return out_l, out_r


def render(seed=score.DEFAULT_SEED):
    """Render the full 24-second stereo loop as two normalized float arrays."""
    mix = LoopMix(N_SAMPLES)
    marbles = score.compose(seed)
    bounces = score.all_bounces(marbles)

    add_groove_and_pad(mix)

    # Cache synthesized pin chimes by (row==ROWS, midi, round(vel, 2)) for speed.
    cache = {}
    for b in bounces:
        is_res = (b.row >= score.ROWS)
        key = (is_res, b.midi, round(b.velocity, 2))
        if key not in cache:
            f = score.hz(b.midi)
            cache[key] = resonator_hit(f, b.velocity) if is_res else pin_chime(f, b.velocity)
        gain = 0.20 if is_res else 0.15
        mix.add_mono(b.time, cache[key], gain=gain, pan=b.pan)

    left, right = schroeder_reverb(mix.left, mix.right, wet=0.24)

    peak = max(max(abs(v) for v in left), max(abs(v) for v in right)) or 1.0
    drive = 1.15 / peak
    norm = 0.891 / math.tanh(1.15)
    for i in range(N_SAMPLES):
        left[i] = math.tanh(left[i] * drive) * norm
        right[i] = math.tanh(right[i] * drive) * norm
    return left, right


def to_pcm16(left, right):
    """Pack stereo float arrays in [-1, 1] to interleaved little-endian 16-bit PCM."""
    interleaved = array("h", [0]) * (len(left) * 2)
    for i, (ls, rs) in enumerate(zip(left, right)):
        il = int(max(-32767, min(32767, round(ls * 32767.0))))
        ir = int(max(-32767, min(32767, round(rs * 32767.0))))
        interleaved[i * 2] = il
        interleaved[i * 2 + 1] = ir
    if struct.pack("=h", 1) != struct.pack("<h", 1):
        interleaved.byteswap()
    return interleaved.tobytes()


def main():
    parser = argparse.ArgumentParser(description="Synthesize the Brass Cascade stereo WAV.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "brass-cascade.wav")
    args = parser.parse_args()

    left, right = render(args.seed)
    pcm = to_pcm16(left, right)
    with wave.open(str(args.out), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm)
    print(f"Wrote {args.out} ({len(pcm):,} bytes, {score.LOOP:.1f} s stereo @ {SR} Hz)")


if __name__ == "__main__":
    main()
