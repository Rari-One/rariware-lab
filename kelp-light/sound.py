"""Kelp Light's sound: a soft pad, a sub bass, the swell of the sea and a
ringing note for every bubble, rendered from score.py with the standard library.

    python sound.py                 # writes kelp-light.wav in this folder
    python sound.py loop.wav        # or anywhere you like

The WAV is 24 seconds of 48 kHz 16-bit stereo, exactly one loop: play it on
repeat and the end runs into the start with no click. Rendering takes about
ten seconds, because every sample is computed in plain Python.
"""
import math
import random
import struct
import sys
from array import array
from pathlib import Path

import score

SR = score.SAMPLE_RATE
N = round(score.LOOP * SR)          # samples in one loop


class Mix:
    """Three loop-length buffers. Everything is written with wrap-around
    (index modulo N), so a note that rings past the end of the loop carries
    on at the start. That is what makes the loop seamless."""

    def __init__(self):
        self.left = array("d", bytes(8 * N))
        self.right = array("d", bytes(8 * N))
        self.send = array("d", bytes(8 * N))      # mono feed to the reverb

    def add(self, start, samples, pan=0.0, gain=1.0, wet=0.0):
        # Equal-power panning: cos and sin of an angle keep the total
        # loudness the same wherever the sound sits between the speakers.
        angle = (pan + 1) * math.pi / 4
        gl, gr = gain * math.cos(angle), gain * math.sin(angle)
        gw = gain * wet
        left, right, send = self.left, self.right, self.send
        i = start % N
        for v in samples:
            left[i] += v * gl
            right[i] += v * gr
            send[i] += v * gw
            i += 1
            if i == N:
                i = 0


def wavetable(partials, size=2048):
    """One cycle of a tone built from sine waves (additive synthesis).
    partials is a list of (harmonic number, amplitude)."""
    return [sum(a * math.sin(math.tau * h * n / size) for h, a in partials)
            for n in range(size)]


PAD_TONE = wavetable([(1, 1.0), (2, 0.30), (3, 0.10), (4, 0.04)])
# Phone speakers can barely play below about 150 Hz. The sub bass has strong
# 2nd and 3rd harmonics, so on a phone your ear still hears its pitch from
# them (the "missing fundamental"); on headphones you also feel the low root.
SUB_TONE = wavetable([(1, 1.0), (2, 0.55), (3, 0.30)])


def envelope(length, attack, release):
    """A slow fade in and out, shaped by a raised cosine so it never clicks."""
    a, r = int(attack * SR), int(release * SR)
    env = []
    for n in range(length):
        if n < a:
            env.append(0.5 - 0.5 * math.cos(math.pi * n / a))
        elif n >= length - r:
            env.append(0.5 + 0.5 * math.cos(math.pi * (n - (length - r)) / r))
        else:
            env.append(1.0)
    return env


def drone(freq, env, table, detune_cents=0.0, phase=0.0):
    """Two copies of a wavetable tone, detuned a few cents apart. Their slow
    beating (a chorus) makes the pad shimmer like light through water."""
    size = len(table)
    mask = size - 1
    spread = 2 ** (detune_cents / 1200)
    inc1, inc2 = freq * size / SR * spread, freq * size / SR / spread
    p1, p2 = phase * size, (phase + 0.37) * size
    out = []
    for e in env:
        out.append(e * (table[int(p1) & mask] + table[int(p2) & mask]))
        p1 += inc1
        p2 += inc2
    return out


def pad_and_sub(mix, rng):
    """Each chord fades in a second before its swell begins and fades out
    over the start of the next, so the chords overlap like slow waves."""
    phrase = score.LOOP / score.SWELLS
    length = int((phrase + 2.5) * SR)
    env = envelope(length, attack=2.0, release=2.5)
    for p, (name, notes) in enumerate(score.CHORDS):
        start = int((p * phrase - 1.0) * SR)
        for k, midi in enumerate(notes):
            pan = -0.5 + k / (len(notes) - 1)          # spread the voicing
            tone = drone(score.hz(midi), env, PAD_TONE, detune_cents=4,
                         phase=rng.random())
            mix.add(start, tone, pan=pan, gain=0.026, wet=0.45)
        root = notes[0] - 12
        mix.add(start, drone(score.hz(root), env, SUB_TONE, detune_cents=1), gain=0.055)


def ping(freq, radius_mm):
    """The sound a bubble makes as it breaks free: a damped sine wave.

    Big bubbles ring longer. As the bubble leaves the seabed its pitch
    rises a little (by about 1%), which gives the ping its watery chirp.
    """
    tau = 0.10 + 0.06 * radius_mm               # decay time, in seconds
    length = int(tau * 6 * SR)
    out, phase = [], 0.0
    for n in range(length):
        t = n / SR
        f = freq * (1 + 0.012 * (1 - math.exp(-t / 0.03)))
        phase += math.tau * f / SR
        attack = min(1.0, t / 0.003)            # 3 ms, so the start doesn't click
        out.append(attack * math.exp(-t / tau) * math.sin(phase))
    return out


def pop(rng):
    """A bubble bursting at the surface: 25 ms of decaying noise. Subtracting
    each sample from the one before (a first difference) removes the low
    rumble and leaves a bright tick."""
    out, prev = [], 0.0
    for n in range(int(0.025 * SR)):
        x = rng.uniform(-1, 1)
        out.append((x - prev) * math.exp(-n / (0.006 * SR)))
        prev = x
    return out


def bubbles(mix, rng):
    for b in score.compose():
        at = int(b["t"] * SR)
        mix.add(at, ping(b["freq"], b["radius"]), pan=b["pan"], gain=0.30 * b["loud"], wet=0.6)
        mix.add(at + int(b["rise"] * SR), pop(rng), pan=b["pan"] * 0.6, gain=0.035, wet=0.3)


def swell(mix, rng):
    """The sea: noise smoothed by two low-pass filters (brown-ish noise),
    getting louder and quieter once per swell, in step with the kelp.

    A filter remembers its past, so its first samples would not match its
    last. Running the noise through the filters twice and keeping the
    second lap fixes that: by then the filter state at the start of the lap
    is exactly what the end of the loop leaves behind.
    """
    for pan in (-0.7, 0.7):
        noise = [rng.uniform(-1, 1) for _ in range(N)]
        a = 1 - math.exp(-math.tau * 380 / SR)        # one-pole low-pass at 380 Hz
        y1 = y2 = 0.0
        out = []
        for lap in range(2):
            out = []
            for x in noise:
                y1 += a * (x - y1)
                y2 += a * (y1 - y2)
                out.append(y2)
        for n in range(N):
            # Loudest half-way through each swell. sin^4 makes the surge
            # rise and fall gently, with a quiet moment between swells.
            out[n] *= math.sin(math.pi * score.SWELLS * n / N) ** 4
        mix.add(0, out, pan=pan, gain=0.55, wet=0.2)


def reverb(send):
    """A Schroeder-style reverb (as in Freeverb): four comb filters in
    parallel, each a short delay line that feeds back into itself through a
    gentle low-pass, then two all-pass filters per side to thicken the echo.
    Left and right use slightly different all-pass delays, so the room
    sounds wide. Like the swell, it runs over two laps and keeps the second,
    so the reverb tail of the end of the loop rings into its start.
    """
    scale = SR / 44100
    combs = [int(d * scale) for d in (1557, 1617, 1491, 1422)]
    feedback, damp = 0.86, 0.3
    lines = [[0.0] * d for d in combs]
    stores = [0.0] * 4
    heads = [0] * 4
    wet = []
    for lap in range(2):
        wet = []
        for x in send:
            total = 0.0
            for c in range(4):
                line, h = lines[c], heads[c]
                y = line[h]
                stores[c] = y * (1 - damp) + stores[c] * damp
                line[h] = x + stores[c] * feedback
                heads[c] = h + 1 if h + 1 < len(line) else 0
                total += y
            wet.append(total * 0.25)

    def allpass(signal, delays):
        for d in delays:
            line, h = [0.0] * d, 0
            for lap in range(2):
                out = []
                for x in signal:
                    b = line[h]
                    y = b - 0.5 * x
                    line[h] = x + 0.5 * b
                    h = h + 1 if h + 1 < d else 0
                    out.append(y)
            signal = out
        return signal

    spread = int(23 * scale)
    return (allpass(wet, [int(556 * scale), int(441 * scale)]),
            allpass(wet, [int(556 * scale) + spread, int(441 * scale) + spread]))


def render(seed=score.SEED):
    """Returns the finished loop as two lists of floats, peaking at -1 dBFS."""
    rng = random.Random(seed)
    mix = Mix()
    pad_and_sub(mix, rng)
    bubbles(mix, rng)
    swell(mix, rng)
    wet_l, wet_r = reverb(mix.send)
    left = [d + 0.9 * w for d, w in zip(mix.left, wet_l)]
    right = [d + 0.9 * w for d, w in zip(mix.right, wet_r)]
    peak = max(max(map(abs, left)), max(map(abs, right)))
    gain = 10 ** (-1 / 20) / peak
    return [v * gain for v in left], [v * gain for v in right]


def to_pcm16(left, right):
    """Interleave left and right as signed 16-bit little-endian samples."""
    out = array("h", (0 for _ in range(2 * len(left))))
    for n, (l, r) in enumerate(zip(left, right)):
        out[2 * n] = max(-32767, min(32767, round(l * 32767)))
        out[2 * n + 1] = max(-32767, min(32767, round(r * 32767)))
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()


def write_wav(path, pcm):
    header = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(pcm), b"WAVE",
                         b"fmt ", 16, 1, 2, SR, SR * 4, 4, 16, b"data", len(pcm))
    Path(path).write_bytes(header + pcm)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent / "kelp-light.wav")
    write_wav(out, to_pcm16(*render()))
    print("%s: %.1f s, 48 kHz stereo" % (out, N / SR))
