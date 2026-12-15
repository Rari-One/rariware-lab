"""Heron at Dawn's sound: a dawn pad, soft water, birdsong, one splash.

    python sound.py       # writes heron-at-dawn.wav, the 20-second loop

Standard library only. Everything is synthesized: detuned sine pads for the
chords, filtered noise for the water and the splash, and frequency-swept
sines for the birds. Sounds are written into the loop with wrap-around, so
anything ringing past the end carries on at the start and the seam is silent.
"""
import math
import random
import struct
import sys
import wave

SAMPLE_RATE = 48000
LOOP = 20.0
STRIKE_T = 8.1

# Four chords, one per five seconds: Dmaj9, Bm9, Gmaj9, Aadd9. Notes are
# MIDI numbers; hz() turns them into frequencies.
CHORDS = [
    (50, [62, 66, 69, 73, 76]),   # D2, then D F# A C# E
    (47, [59, 62, 66, 69, 73]),   # B1, then B D F# A C#
    (43, [55, 59, 62, 66, 69]),   # G1, then G B D F# A
    (45, [57, 61, 64, 69, 71]),   # A1, then A C# E A B
]
# A D-major pentatonic ladder for the ripple notes after the strike.
LADDER = [74, 76, 78, 81, 83, 86]


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


class Mix:
    """A stereo loop buffer. add() wraps around the end, which is what
    makes reverb tails and long notes loop without a click."""

    def __init__(self):
        self.n = int(SAMPLE_RATE * LOOP)
        self.left = [0.0] * self.n
        self.right = [0.0] * self.n

    def add(self, start, samples, pan=0.0, gain=1.0):
        # Equal-power panning: constant loudness as a sound crosses.
        angle = (pan + 1) * math.pi / 4
        gl, gr = math.cos(angle) * gain, math.sin(angle) * gain
        for i, s in enumerate(samples):
            j = (start + i) % self.n
            self.left[j] += s * gl
            self.right[j] += s * gr


def pad_note(freq, seconds):
    """One pad voice: two slightly detuned sines with a slow swell in and
    out, so chords breathe into each other instead of switching."""
    n = int(SAMPLE_RATE * seconds)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * i / n) ** 1.5
        out.append(env * 0.16 * (math.sin(math.tau * freq * t)
                                 + 0.7 * math.sin(math.tau * freq * 1.003 * t)
                                 + 0.25 * math.sin(math.tau * freq * 2 * t)))
    return out


def drone(freq, seconds):
    """The root note, with harmonics. Phone speakers barely reach below
    about 150 Hz, so strong second and third harmonics let the ear hear
    the low note anyway (the missing fundamental)."""
    n = int(SAMPLE_RATE * seconds)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * i / n) ** 1.2
        out.append(env * 0.20 * (math.sin(math.tau * freq * t)
                                 + 0.8 * math.sin(math.tau * freq * 2 * t)
                                 + 0.45 * math.sin(math.tau * freq * 3 * t)))
    return out


def water():
    """Pond water: white noise through a one-pole low-pass filter, swelling
    slowly. The filter's memory is primed by running it twice, so the loop
    point has no step in the noise."""
    rng = random.Random(20261215)          # fixed seed: same water every run
    n = int(SAMPLE_RATE * LOOP)
    noise = [rng.uniform(-1, 1) for _ in range(n)]
    out, state = [0.0] * n, 0.0
    for _ in range(2):
        for i in range(n):
            state += 0.045 * (noise[i] - state)
            swell = 0.55 + 0.45 * math.sin(math.tau * 2 * i / n + 1.0)
            out[i] = state * swell * 0.5
    return out


def chirp(start_note, sweep, seconds=0.16):
    """A birdsong syllable: a sine whose pitch glides, with a soft envelope.
    Real songbirds do exactly this with their syrinx, at higher speed."""
    n = int(SAMPLE_RATE * seconds)
    out, phase = [], 0.0
    for i in range(n):
        f = i / n
        freq = hz(start_note) * (1 + sweep * math.sin(math.pi * f))
        phase += math.tau * freq / SAMPLE_RATE
        out.append(math.sin(math.pi * f) ** 2 * 0.10 * math.sin(phase))
    return out


def pluck(midi, seconds=1.6):
    """A ripple note: a damped sine with a bright attack that mellows,
    like a fingertip on a string over water."""
    n = int(SAMPLE_RATE * seconds)
    freq = hz(midi)
    return [math.exp(-3.2 * i / SAMPLE_RATE) * 0.22
            * (math.sin(math.tau * freq * i / SAMPLE_RATE)
               + 0.4 * math.exp(-9 * i / SAMPLE_RATE)
               * math.sin(math.tau * freq * 2 * i / SAMPLE_RATE))
            for i in range(n)]


def splash():
    """The strike: a burst of noise, low-passed harder as it dies, with a
    low thump underneath. The filter coefficient falling over time is what
    makes it sound like water settling rather than static."""
    rng = random.Random(810)
    n = int(SAMPLE_RATE * 0.9)
    out, state = [], 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        k = 0.55 * math.exp(-6 * t) + 0.03
        state += k * (rng.uniform(-1, 1) - state)
        thump = 0.35 * math.exp(-14 * t) * math.sin(math.tau * 82 * t)
        out.append(state * 0.85 * math.exp(-3.5 * t) + thump)
    return out


def reverb(mix):
    """A small Schroeder reverb: four comb filters into two all-pass
    filters, run around the loop twice so the tail wraps seamlessly."""
    def comb(buf, delay, feedback):
        out = [0.0] * len(buf)
        for i, s in enumerate(buf):
            out[i] = s + feedback * out[i - delay]
        return out

    def allpass(buf, delay, gain):
        out = [0.0] * len(buf)
        for i, s in enumerate(buf):
            out[i] = -gain * s + buf[i - delay] + gain * out[i - delay]
        return out

    for channel in ("left", "right"):
        dry = getattr(mix, channel)
        wet = [0.0] * mix.n
        for delay_ms, fb in [(29.7, 0.72), (33.1, 0.70), (36.9, 0.68), (40.3, 0.66)]:
            delay = int(SAMPLE_RATE * delay_ms / 1000)
            for i, s in enumerate(comb(dry + dry, delay, fb)[mix.n:]):
                wet[i] += s * 0.25
        for delay_ms in (5.0, 1.7):
            wet = allpass(wet + wet, int(SAMPLE_RATE * delay_ms / 1000), 0.5)[mix.n:]
        setattr(mix, channel, [d + 0.35 * w for d, w in zip(dry, wet)])


def render():
    mix = Mix()
    # chords and roots, each five seconds, overlapping by their envelopes
    for c, (root, notes) in enumerate(CHORDS):
        start = int(c * 5 * SAMPLE_RATE)
        mix.add(start, drone(hz(root), 5.6), gain=0.9)
        for j, note in enumerate(notes):
            mix.add(start, pad_note(hz(note), 5.6),
                    pan=-0.5 + 0.25 * j, gain=0.55)
    mix.add(0, water(), gain=0.5)
    # distant birdsong, answering phrases left and right
    phrases = [(1.2, 88, 0.18, -0.6), (1.55, 91, -0.12, -0.6),
               (3.8, 86, 0.22, 0.55), (5.6, 89, 0.15, -0.4),
               (6.0, 93, -0.18, -0.4), (13.5, 88, 0.2, 0.6),
               (15.8, 91, 0.14, -0.55), (16.15, 88, -0.1, -0.55),
               (18.4, 86, 0.24, 0.45)]
    for at, note, sweep, pan in phrases:
        mix.add(int(at * SAMPLE_RATE), chirp(note, sweep), pan=pan)
    # the strike, then ripple notes climbing the ladder as rings spread
    mix.add(int(STRIKE_T * SAMPLE_RATE), splash(), pan=0.25)
    for k, note in enumerate(LADDER):
        mix.add(int((STRIKE_T + 0.35 + 0.55 * k) * SAMPLE_RATE),
                pluck(note), pan=0.3 - 0.1 * k, gain=0.8)
    reverb(mix)
    # normalize to -1 dBFS peak
    peak = max(max(abs(s) for s in mix.left), max(abs(s) for s in mix.right))
    scale = 0.891 / peak
    return ([s * scale for s in mix.left], [s * scale for s in mix.right])


def to_pcm16(left, right):
    out = bytearray()
    for l, r in zip(left, right):
        out += struct.pack("<hh", int(max(-1, min(1, l)) * 32767),
                           int(max(-1, min(1, r)) * 32767))
    return bytes(out)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "heron-at-dawn.wav"
    left, right = render()
    with wave.open(path, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(to_pcm16(left, right))
    print("%s: %.1f s stereo loop" % (path, LOOP))
