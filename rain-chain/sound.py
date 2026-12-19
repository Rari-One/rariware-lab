"""The sound of Rain Chain: link notes, splashes and soft rain.

    python sound.py     # writes rain-chain.wav, the 20-second loop

Standard library only. Every sound is written into the loop with
wrap-around, so a note ringing past the end carries on at the start
without a click at the loop boundary.
"""
import math
import random
import struct
import wave
from pathlib import Path

import score

HERE = Path(__file__).resolve().parent
N = int(score.LOOP * score.SAMPLE_RATE)


class Mix:
    """A stereo loop buffer that wraps: writing past the end wraps."""

    def __init__(self):
        self.left = [0.0] * N
        self.right = [0.0] * N

    def add(self, start, samples, pan=0.0):
        # Equal-power panning: constant loudness as a sound moves.
        gl = math.cos((pan + 1) * math.pi / 4)
        gr = math.sin((pan + 1) * math.pi / 4)
        for i, s in enumerate(samples):
            j = (start + i) % N
            self.left[j] += s * gl
            self.right[j] += s * gr


def release(i, n, seconds=0.025):
    """Taper the last samples rather than cut a ringing wave mid-cycle."""
    return min(1.0, (n - 1 - i) / (seconds * score.SAMPLE_RATE))


def link_note(freq, size):
    """One link ringing: a damped sine with two quiet partials.

    Metal links ring with inharmonic partials (not whole-number
    multiples), which is why this sounds like a chain and not a flute.
    Bigger droplets hit harder and ring longer.
    """
    dur = 0.55 + 0.18 * size
    n = int(dur * score.SAMPLE_RATE)
    decay = 3.2 - 0.35 * size
    out = []
    for i in range(n):
        t = i / score.SAMPLE_RATE
        env = math.exp(-decay * t) * min(1.0, t / 0.004)
        s = (math.sin(math.tau * freq * t)
             + 0.35 * math.sin(math.tau * freq * 2.76 * t) * math.exp(-3 * t)
             + 0.12 * math.sin(math.tau * freq * 5.4 * t) * math.exp(-6 * t))
        out.append(0.16 * size * env * s * release(i, n))
    return out


def splash(size, rng):
    """A droplet landing in the basin: filtered noise, falling pitch.

    The classic water-drop 'bloop' is a sine whose frequency sweeps
    down quickly; a breath of noise on top makes it wet.
    """
    dur = 0.28
    n = int(dur * score.SAMPLE_RATE)
    out = []
    phase = 0.0
    lp = 0.0
    for i in range(n):
        t = i / score.SAMPLE_RATE
        freq = 620 * math.exp(-9 * t) + 180
        phase += math.tau * freq / score.SAMPLE_RATE
        lp += 0.18 * (rng.uniform(-1, 1) - lp)   # one-pole low-pass
        env = math.exp(-11 * t) * min(1.0, t / 0.006)
        out.append(env * release(i, n) * (0.22 * size * math.sin(phase) + 0.10 * lp))
    return out


def rain_bed(rng):
    """Soft rain: white noise through a one-pole low-pass, breathing.

    The level swells slowly twice per loop, so the weather feels alive
    without ever covering the link notes.
    """
    out = []
    lp = 0.0
    for i in range(N):
        t = i / score.SAMPLE_RATE
        lp += 0.06 * (rng.uniform(-1, 1) - lp)
        swell = 0.75 + 0.25 * math.sin(math.tau * 2 * t / score.LOOP)
        fade = min(1.0, i / (0.025 * score.SAMPLE_RATE), release(i, N))
        out.append(0.05 * swell * lp * fade)
    return out


def render():
    """Mix the whole loop. Returns (left, right) float lists."""
    mix = Mix()
    rng = random.Random(score.SEED + 1)
    bed = rain_bed(rng)
    mix.add(0, bed, pan=-0.25)
    mix.add(N // 2, bed, pan=0.25)       # decorrelated second layer
    for droplet in score.compose():
        _start, _speed, size = droplet
        for when, link in score.link_times(droplet):
            at = int(when * score.SAMPLE_RATE) % N
            # Notes drift slightly right as the droplet descends.
            pan = -0.15 + 0.3 * link / (score.LINKS - 1)
            mix.add(at, link_note(score.hz(link), size), pan=pan)
        at = int(score.splash_time(droplet) * score.SAMPLE_RATE) % N
        mix.add(at, splash(size, rng), pan=0.1)
    # Gentle master: scale so the peak sits near -1 dBFS.
    peak = max(max(abs(x) for x in mix.left), max(abs(x) for x in mix.right))
    gain = 0.89 / peak if peak > 0 else 1.0
    return ([x * gain for x in mix.left], [x * gain for x in mix.right])


def to_pcm16(left, right):
    """Interleaved signed 16-bit little-endian stereo, as .rwl wants."""
    frames = []
    for l, r in zip(left, right):
        frames.append(struct.pack("<hh",
                                  max(-32768, min(32767, int(l * 32767))),
                                  max(-32768, min(32767, int(r * 32767)))))
    return b"".join(frames)


if __name__ == "__main__":
    left, right = render()
    with wave.open(str(HERE / "rain-chain.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(score.SAMPLE_RATE)
        w.writeframes(to_pcm16(left, right))
    print("rain-chain.wav: %.1f s stereo" % score.LOOP)
