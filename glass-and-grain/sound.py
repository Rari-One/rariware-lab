"""Stereo sound synthesizer for Glass & Grain (48 kHz, 16-bit PCM, seamless loop).

    python sound.py                  # writes glass-and-grain.wav
    python sound.py --seed 19        # render a different seeded cascade
    python sound.py --out custom.wav # write to a chosen path

Standard library only. Uses Karplus-Strong plucked strings blended with modal
glass partials for each falling mineral grain, filtered noise shaped by
Beverloo's law for the pouring sand, a phone-friendly missing-fundamental bass
and glass-harmonica pad, a warm brass resonance during the 180-degree turn,
and a circular wrap-around Schroeder reverb so the loop has no seam.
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


# Soft bowed-glass timbre for the chord pad.
GLASS_TABLE = make_wavetable([(1, 1.0), (2, 0.14), (3, 0.04)])

# Warm cello-like bass: pure fundamental with a gentle 2nd harmonic so phone
# speakers still perceive the root via the missing fundamental without buzz.
BASS_TABLE = make_wavetable([(1, 1.0), (2, 0.36), (3, 0.09)])

# Warm brass timbre for the 180-degree frame turn.
BRASS_TABLE = make_wavetable([(1, 1.0), (2, 0.42), (3, 0.16), (4, 0.06)])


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


def grain_strike(freq, velocity, rng):
    """Synthesize one mineral grain impact: Karplus-Strong pluck + modal glass ping.

    Karplus-Strong models a vibrating string with a short delay line and a
    two-point averaging low-pass filter, giving a warm organic decay. Blending
    a brief inharmonic partial at 2.756x (the first free-bar glass mode) adds
    the crisp tap of quartz striking blown glass.
    """
    dur = 1.35
    count = int(SR * dur)
    period = max(8, int(round(SR / freq)))

    # Excite the delay line with a warm half-sine impulse plus light noise.
    buf = [0.0] * period
    for i in range(period):
        shape = math.sin(math.pi * i / period)
        buf[i] = 0.65 * shape + 0.35 * rng.uniform(-1.0, 1.0) * shape
    # Remove DC offset from the excitation burst.
    mean = sum(buf) / period
    buf = [v - mean for v in buf]

    # Slightly higher damping for lower notes so the mix stays airy and clear.
    damp = 0.9968 if freq > 500.0 else 0.9958
    glass_w = math.tau * (freq * 2.756) / SR
    glass_decay = math.exp(-1.0 / (SR * 0.085))
    shimmer_w = math.tau * (freq * 2.0) / SR
    shimmer_decay = math.exp(-1.0 / (SR * 0.28))

    out = array("d", [0.0]) * count
    p = 0
    g_env = 0.26 * velocity
    s_env = 0.14 * velocity
    attack_len = int(SR * 0.0025)

    for i in range(count):
        nxt = p + 1
        if nxt == period:
            nxt = 0
        val = damp * 0.5 * (buf[p] + buf[nxt])
        buf[p] = val
        p = nxt

        # Add brief glass tap and octave shimmer.
        tap = g_env * math.sin(glass_w * i) + s_env * math.sin(shimmer_w * i)
        g_env *= glass_decay
        s_env *= shimmer_decay

        sample = (val * 0.85 * velocity) + tap
        if i < attack_len:
            sample *= i / attack_len
        out[i] = sample

    # Gentle fade-out over the last 40 ms to guarantee zero click.
    tail = int(SR * 0.04)
    for k in range(tail):
        out[count - 1 - k] *= k / tail
    return out


def render_wavetable_note(table, freq, dur, amp, detune=0.0014, att_sec=0.45, rel_sec=0.55):
    """Render a stereo detuned-chorus note from a wavetable with a raised-cosine envelope."""
    count = int(SR * dur)
    size = len(table)
    inc_l = freq * (1.0 - detune) * size / SR
    inc_r = freq * (1.0 + detune) * size / SR
    ph_l = 0.0
    ph_r = size * 0.27  # phase offset widens the stereo image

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
    """Lay down the eight-bar E-Lydian glass pad and warm cello-register bass."""
    for bar, (_, bass_midi, voices) in enumerate(score.CHORDS):
        start = bar * score.BAR_SEC

        # Bass ends cleanly at the bar line so adjacent roots never clash;
        # the Schroeder reverb carries the warmth across the change.
        bass_freq = score.hz(bass_midi)
        bl, br = render_wavetable_note(
            BASS_TABLE, bass_freq, score.BAR_SEC, amp=0.115,
            detune=0.0006, att_sec=0.30, rel_sec=0.50,
        )
        mix.add_stereo(start, bl, br)

        # Open 4-voice glass-harmonica pad with gentle breathing between bars.
        pad_dur = score.BAR_SEC + 0.20
        for vi, midi in enumerate(voices):
            freq = score.hz(midi)
            gain = 0.044 if vi < 2 else 0.034
            pl, pr = render_wavetable_note(
                GLASS_TABLE, freq, pad_dur, amp=gain,
                detune=0.0016, att_sec=0.50, rel_sec=0.60,
            )
            mix.add_stereo(start, pl, pr)


def add_sand_flow(mix, seed):
    """Synthesize the soft, silky whisper of fine quartz pouring inside glass.

    Uses a three-stage cascaded one-pole low-pass filter plus a gentle high-pass
    so all brittle high-frequency static above ~1.4 kHz is rolled off, leaving
    a warm, tactile rustle shaped by score.flow_rate(t).
    """
    rng = random.Random(seed + 101)
    left = mix.left
    right = mix.right

    # Precompute flow envelope at 60 Hz control rate for speed.
    ctrl_step = SR // 60
    ctrl_n = N_SAMPLES // ctrl_step + 2
    env_ctrl = [score.flow_rate(i * ctrl_step / SR) for i in range(ctrl_n)]

    # Three cascaded low-pass poles (~1.1 kHz rolloff) + gentle high-pass (~260 Hz)
    # turns raw white noise into a warm, velvety sand rustle without harsh static.
    lp_a = 0.14
    hp_a = 0.965
    l1 = l2 = l3 = 0.0
    r1 = r2 = r3 = 0.0
    hp_l = hp_r = 0.0
    prev_l = prev_r = 0.0

    for i in range(N_SAMPLES):
        ci = i // ctrl_step
        frac = (i - ci * ctrl_step) / ctrl_step
        e = env_ctrl[ci] + frac * (env_ctrl[ci + 1] - env_ctrl[ci])
        if e < 1e-4:
            continue

        shimmer = 0.90 + 0.10 * math.sin(math.tau * 3.0 * i / N_SAMPLES)
        g = 0.042 * e * shimmer

        wl = rng.uniform(-1.0, 1.0)
        wr = 0.60 * wl + 0.40 * rng.uniform(-1.0, 1.0)

        # Remove rumble below ~260 Hz, then smooth sharply with 3 low-pass stages.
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


def add_turn_resonance(mix, seed):
    """Synthesize the 180-degree flip: warm brass swell, sliding grain shimmer and landing."""
    rng = random.Random(seed + 303)

    # Warm brass resonance during the rotation (20.9 s -> 23.85 s).
    turn_dur = score.FLIP_END - score.FLIP_START + 0.6
    bl, br = render_wavetable_note(BRASS_TABLE, score.hz(52), turn_dur, amp=0.075, detune=0.0026)
    mix.add_stereo(score.FLIP_START, bl, br)
    b2l, b2r = render_wavetable_note(BRASS_TABLE, score.hz(59), turn_dur, amp=0.048, detune=0.0031)
    mix.add_stereo(score.FLIP_START + 0.15, b2l, b2r)

    # Nine delicate glass-bead glints as the sand slides across the turning glass wall.
    shimmer_notes = [76, 78, 80, 83, 85, 88, 83, 80, 76]
    for k, midi in enumerate(shimmer_notes):
        t = score.FLIP_START + 0.45 + k * 0.24
        pan = -0.55 + 1.10 * (k / (len(shimmer_notes) - 1))
        note = grain_strike(score.hz(midi), velocity=0.36, rng=rng)
        mix.add_mono(t, note, gain=0.14, pan=pan)

    # Soft resonant wood-and-brass seating thud as the turn completes at 23.85 s.
    thud_len = int(SR * 0.35)
    thud = array("d", [0.0]) * thud_len
    phase = 0.0
    for i in range(thud_len):
        t = i / SR
        f = 190.0 * math.exp(-t * 14.0) + 92.0
        phase += math.tau * f / SR
        env = math.exp(-t * 16.0) * (1.0 - math.exp(-t * 280.0))
        thud[i] = 0.24 * env * (math.sin(phase) + 0.45 * math.sin(2.0 * phase))
    mix.add_mono(score.FLIP_END - 0.03, thud, gain=0.65, pan=0.0)


def schroeder_reverb(left, right, wet=0.26):
    """Circular wrap-around Schroeder reverb (4 comb + 2 all-pass filters).

    Running a short pre-roll from the end of the loop into the start ensures
    that reverb tails cross the 24-second loop seam with zero discontinuity.
    """
    n = len(left)
    comb_delays_l = [1557, 1617, 1491, 1422]
    comb_delays_r = [1580, 1640, 1514, 1445]
    comb_gains = [0.74, 0.72, 0.75, 0.73]
    ap_delays = [225, 556]
    ap_gain = 0.5

    def process_channel(src, delays):
        # Pre-roll 1.2 s from the end of the loop to prime the filter state.
        preroll = int(SR * 1.2)
        acc = array("d", [0.0]) * n
        for d, g in zip(delays, comb_gains):
            buf = [0.0] * d
            p = 0
            # Prime state using the tail of the loop.
            start = n - preroll
            for i in range(start, n):
                y = buf[p]
                buf[p] = src[i] + g * y
                p += 1
                if p == d:
                    p = 0
            # Process full loop.
            for i in range(n):
                y = buf[p]
                buf[p] = src[i] + g * y
                acc[i] += y * 0.25
                p += 1
                if p == d:
                    p = 0

        # Two series all-pass diffusers.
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
    grains = score.compose(seed)
    rng = random.Random(seed + 77)

    add_pad_and_bass(mix)
    add_sand_flow(mix, seed)
    add_turn_resonance(mix, seed)

    for g in grains:
        note = grain_strike(score.hz(g.midi), g.velocity, rng)
        mix.add_mono(g.impact, note, gain=0.25, pan=g.pan)

    left, right = schroeder_reverb(mix.left, mix.right, wet=0.28)

    # Gentle soft-clipping (tanh) and normalization to -1 dBFS (~0.891).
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
    parser = argparse.ArgumentParser(description="Synthesize the Glass & Grain stereo WAV.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "glass-and-grain.wav")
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
