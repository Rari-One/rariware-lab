"""Stereo sound synthesizer for Sky Lantern (48 kHz, 16-bit PCM, seamless loop).

    python sound.py                  # writes sky-lantern.wav
    python sound.py --seed 29        # render a different seeded ascent
    python sound.py --out custom.wav # write to a chosen path

Standard library only. Synthesizes koto-like Karplus-Strong plucks for every
cooling ember, four breathy bamboo-flute phrases with delayed vibrato, a warm
cello-register bass and open nocturnal pad in F major, a deeply low-passed
night breeze, and a circular wrap-around Schroeder reverb.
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


# Airy warm pad for the night sky chords.
PAD_TABLE = make_wavetable([(1, 1.0), (2, 0.12), (3, 0.04)])

# Warm cello-register bass: pure fundamental with a gentle 2nd harmonic so phone
# speakers perceive the root clearly without buzz.
BASS_TABLE = make_wavetable([(1, 1.0), (2, 0.30), (3, 0.06)])

# Hollow cylindrical bamboo-flute timbre (accentuated odd 3rd harmonic).
FLUTE_TABLE = make_wavetable([(1, 1.0), (2, 0.14), (3, 0.22), (5, 0.04)])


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


def spark_pluck(freq, velocity, rng):
    """Synthesize a warm koto-style silk-string pluck for one shedding spark.

    Uses a Karplus-Strong delay line excited by a rounded triangular pluck and
    soft noise, giving a warm wooden resonance with a gentle harmonic bloom.
    """
    dur = 1.45
    count = int(SR * dur)
    period = max(8, int(round(SR / freq)))

    buf = [0.0] * period
    for i in range(period):
        tri = 1.0 - abs(2.0 * i / period - 1.0)
        buf[i] = 0.78 * (tri - 0.5) + 0.22 * rng.uniform(-0.5, 0.5) * tri
    mean = sum(buf) / period
    buf = [v - mean for v in buf]

    damp = 0.9972 if freq > 480.0 else 0.9964
    oct_w = math.tau * (freq * 2.0) / SR
    oct_decay = math.exp(-1.0 / (SR * 0.22))
    oct_env = 0.12 * velocity

    out = array("d", [0.0]) * count
    p = 0
    att = int(SR * 0.004)
    for i in range(count):
        nxt = p + 1
        if nxt == period:
            nxt = 0
        val = damp * 0.5 * (buf[p] + buf[nxt])
        buf[p] = val
        p = nxt

        sample = val * 1.15 * velocity + oct_env * math.sin(oct_w * i)
        oct_env *= oct_decay
        if i < att:
            sample *= i / att
        out[i] = sample

    tail = int(SR * 0.05)
    for k in range(tail):
        out[count - 1 - k] *= k / tail
    return out


def bamboo_flute(freq, dur, velocity, rng):
    """Synthesize a breathy bamboo-flute note with delayed vibrato and air onset."""
    count = int(SR * dur)
    size = len(FLUTE_TABLE)
    out = array("d", [0.0]) * count
    att = int(SR * 0.34)
    rel = int(SR * 0.65)
    sustain_end = max(att, count - rel)

    ph = 0.0
    # Soft filtered breath puff at the attack.
    lp1 = lp2 = 0.0
    hp = prev_w = 0.0
    for i in range(count):
        t = i / SR
        if i < att:
            env = 0.5 - 0.5 * math.cos(math.pi * i / att)
        elif i >= sustain_end:
            env = 0.5 + 0.5 * math.cos(math.pi * (i - sustain_end) / max(1, count - sustain_end))
        else:
            env = 1.0

        # Delayed expressive vibrato (4.8 Hz) blooming after 0.35 s.
        vib_depth = 0.0065 * score.smoothstep((t - 0.30) / 0.55)
        inst_f = freq * (1.0 + vib_depth * math.sin(math.tau * 4.8 * t))
        # Subtle upward pitch scoop on the opening breath.
        if t < 0.14:
            inst_f *= 0.985 + 0.015 * score.smoothstep(t / 0.14)

        idx = int(ph)
        frac = ph - idx
        idx2 = (idx + 1) & (size - 1)
        tone = FLUTE_TABLE[idx] + frac * (FLUTE_TABLE[idx2] - FLUTE_TABLE[idx])
        ph = (ph + inst_f * size / SR) % size

        # Gentle band-limited breath noise blended softly into the tone.
        w = rng.uniform(-1.0, 1.0)
        hp = 0.94 * (hp + w - prev_w)
        prev_w = w
        lp1 += 0.18 * (hp - lp1)
        lp2 += 0.18 * (lp1 - lp2)
        breath = lp2 * (0.12 if t < 0.35 else 0.045)

        out[i] = (tone * 0.88 + breath) * env * velocity
    return out


def render_wavetable_note(table, freq, dur, amp, detune=0.0014, att_sec=0.45, rel_sec=0.55):
    """Render a stereo detuned-chorus note from a wavetable with a raised-cosine envelope."""
    count = int(SR * dur)
    size = len(table)
    inc_l = freq * (1.0 - detune) * size / SR
    inc_r = freq * (1.0 + detune) * size / SR
    ph_l = 0.0
    ph_r = size * 0.29

    left = array("d", [0.0]) * count
    right = array("d", [0.0]) * count
    att = min(count // 2, int(SR * att_sec))
    rel = min(count // 2, int(SR * rel_sec))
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
        left[i] = g * (table[il] + fl * (table[il2] - table[il]))

        ir = int(ph_r)
        fr = ph_r - ir
        ir2 = (ir + 1) & (size - 1)
        right[i] = g * (table[ir] + fr * (table[ir2] - table[ir]))

        ph_l = (ph_l + inc_l) % size
        ph_r = (ph_r + inc_r) % size

    return left, right


def add_pad_and_bass(mix):
    """Lay down the eight-bar F-major nocturnal pad and warm cello-register bass."""
    for bar, (_, bass_midi, voices) in enumerate(score.CHORDS):
        start = bar * score.BAR_SEC

        # Bass ends cleanly at the bar line so adjacent roots never clash.
        bl, br = render_wavetable_note(
            BASS_TABLE, score.hz(bass_midi), score.BAR_SEC, amp=0.11,
            detune=0.0005, att_sec=0.35, rel_sec=0.55,
        )
        mix.add_stereo(start, bl, br)

        pad_dur = score.BAR_SEC + 0.22
        for vi, midi in enumerate(voices):
            gain = 0.040 if vi < 2 else 0.030
            pl, pr = render_wavetable_note(
                PAD_TABLE, score.hz(midi), pad_dur, amp=gain,
                detune=0.0016, att_sec=0.55, rel_sec=0.65,
            )
            mix.add_stereo(start, pl, pr)


def add_night_breeze(mix, seed):
    """Synthesize a velvety low-passed night breeze that swells gently with altitude."""
    rng = random.Random(seed + 211)
    left = mix.left
    right = mix.right

    # Deep three-stage low-pass (~750 Hz) + gentle high-pass (~180 Hz): pure silk, no static.
    lp_a = 0.095
    hp_a = 0.975
    l1 = l2 = l3 = 0.0
    r1 = r2 = r3 = 0.0
    hp_l = hp_r = 0.0
    prev_l = prev_r = 0.0

    for i in range(N_SAMPLES):
        phase = math.tau * i / N_SAMPLES
        # Gentle periodic breeze swell across the 24-second ascent.
        swell = 0.55 + 0.45 * math.sin(phase - 1.1)
        g = 0.036 * swell

        wl = rng.uniform(-1.0, 1.0)
        wr = 0.65 * wl + 0.35 * rng.uniform(-1.0, 1.0)

        hp_l = hp_a * (hp_l + wl - prev_l)
        prev_l = wl
        l1 += lp_a * (hp_l - l1)
        l2 += lp_a * (l1 - l2)
        l3 += lp_a * (l2 - l3)

        hp_r = hp_a * (hp_r + wr - prev_r)
        prev_r = wr
        r1 += lp_a * (hp_r - r1)
        r2 += lp_a * (r1 - r2)
        r3 += lp_a * (r2 - r3)

        left[i] += l3 * g
        right[i] += r3 * g


def schroeder_reverb(left, right, wet=0.30):
    """Circular wrap-around Schroeder reverb (4 comb + 2 all-pass filters)."""
    n = len(left)
    comb_delays_l = [1557, 1617, 1491, 1422]
    comb_delays_r = [1580, 1640, 1514, 1445]
    comb_gains = [0.75, 0.73, 0.76, 0.74]
    ap_delays = [225, 556]
    ap_gain = 0.5

    def process_channel(src, delays):
        preroll = int(SR * 1.4)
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
    dry = 1.0 - wet * 0.45
    out_l = array("d", [0.0]) * n
    out_r = array("d", [0.0]) * n
    for i in range(n):
        out_l[i] = left[i] * dry + wet_l[i] * wet
        out_r[i] = right[i] * dry + wet_r[i] * wet
    return out_l, out_r


def render(seed=score.DEFAULT_SEED):
    """Render the full 24-second stereo loop as two normalized float arrays."""
    mix = LoopMix(N_SAMPLES)
    sparks = score.compose(seed)
    rng = random.Random(seed + 89)

    add_pad_and_bass(mix)
    add_night_breeze(mix, seed)

    for s in sparks:
        note = spark_pluck(score.hz(s.midi), s.velocity, rng)
        mix.add_mono(s.time, note, gain=0.22, pan=s.pan)

    for idx, (t_start, dur, midi, vel) in enumerate(score.FLUTE_PHRASES):
        flute = bamboo_flute(score.hz(midi), dur, vel, rng)
        pan = -0.18 if idx % 2 == 0 else 0.18
        mix.add_mono(t_start, flute, gain=0.145, pan=pan)

    left, right = schroeder_reverb(mix.left, mix.right, wet=0.30)

    # Gentle soft-clipping (tanh) and normalization to -1 dBFS (~0.891).
    peak = max(max(abs(v) for v in left), max(abs(v) for v in right)) or 1.0
    drive = 1.12 / peak
    norm = 0.891 / math.tanh(1.12)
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
    parser = argparse.ArgumentParser(description="Synthesize the Sky Lantern stereo WAV.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "sky-lantern.wav")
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
