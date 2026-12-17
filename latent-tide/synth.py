"""Latent Tide's sound: the score rendered as one 48 kHz stereo loop.

    python synth.py                          # writes latent-tide.wav
    python synth.py --key lydian --out lydian.wav
    python synth.py --seed 3 --out other-rain.wav

Needs NumPy. Every instrument is built from sine waves; there are no
samples or audio files. Notes that ring past the end of the loop wrap
around to its start, and the echo and the room are computed over three
loops with the middle one kept, so the sound joins itself seamlessly.
"""
import argparse
import wave

import numpy as np

import score

SR = score.SAMPLE_RATE
TAU = 2 * np.pi


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def times(n):
    return np.arange(n) / SR


def envelope(n, attack, hold, release):
    """Raised-cosine attack, a hold, then a raised-cosine release: no clicks."""
    t = times(n)
    env = np.ones(n)
    a = t < attack
    env[a] = 0.5 - 0.5 * np.cos(np.pi * t[a] / attack)
    r = t > hold
    env[r] = 0.5 + 0.5 * np.cos(np.pi * np.minimum(1.0, (t[r] - hold) / release))
    return env


def pan(signal, position):
    """Equal-power panning: -1 is hard left, +1 hard right."""
    angle = (position + 1) * np.pi / 4
    return np.cos(angle) * signal, np.sin(angle) * signal


def strike(t, decay):
    """A struck note: a 4 ms rise, then an exponential fade."""
    return (1 - np.exp(-t / 0.004)) * np.exp(-t / decay)


def act_curve(points):
    """A level over the loop from (seconds, level) points, the same at 0 and 26 s."""
    t = times(score.total_samples())
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


# ------------------------------------------------------------------ instruments

def carrier(e, rng):
    """The sleeping hum: a low sine on the tonic with its octave below and a
    touch of the octave above. Each frequency is nudged to a whole, even
    number of cycles per loop, so the wave meets itself at the seam. The
    right side runs one cycle per loop faster, a slow drift across the
    stereo field. It breathes once a bar and thins out under the rain."""
    n = score.total_samples()
    t = times(n)
    cycles = 2 * round(hz(e["midi"]) * score.LOOP / 2)
    breath = 0.72 + 0.28 * np.cos(TAU * t / score.BAR)
    level = act_curve([(0, 1.0), (6, 1.0), (9, 0.7), (13, 0.55), (20.5, 0.55), (23, 1.0), (26, 1.0)])

    def hum(c):
        f = c / score.LOOP
        return (0.55 * np.sin(TAU * f * t) + 0.42 * np.sin(TAU * f / 2 * t)
                + 0.1 * np.sin(TAU * 2 * f * t + 0.6))
    g = 0.14 * breath * level
    return g * hum(cycles), g * hum(cycles + 2)


def pad(e, rng):
    """A warm analog pad: per note, two detuned sawtooth waves made from
    their first harmonics, rolled off gently like a low-pass filter. Slow
    attack and release, so each chord melts into the next."""
    hold = e["dur"]
    n = int((hold + 1.6) * SR)
    t = times(n)
    env = envelope(n, 0.9, hold, 1.6)
    left, right = np.zeros(n), np.zeros(n)
    for i, m in enumerate(e["midi"]):
        f = hz(m)
        for side, cents in ((left, -6), (right, 6)):
            g = f * 2 ** (cents / 1200)
            wave_ = np.zeros(n)
            for k in range(1, min(10, int(9000 / g)) + 1):
                wave_ += np.sin(TAU * k * g * t + 0.7 * k * (i + 1)) / k * np.exp(-(k - 1) / 2.6)
            side += wave_
    g = 0.032 * e["vel"] * env
    return g * left, g * right


def ping(e, rng):
    """A crystalline ping: a few inharmonic partials, the high ones fading
    first, like a small glass bowl."""
    n = int(3.0 * SR)
    t = times(n)
    f = hz(e["midi"])
    sig = np.zeros(n)
    for ratio, amp, decay in ((1.0, 1.0, 1.5), (2.0, 0.32, 0.9), (2.76, 0.22, 0.55), (5.4, 0.1, 0.25)):
        sig += amp * np.sin(TAU * f * ratio * t) * strike(t, decay)
    return pan(0.16 * e["vel"] * sig, e["pan"])


def glass(e, rng):
    """FM glass: a sine whose phase is pushed by another sine at twice its
    frequency. The push (the modulation index) starts strong and settles,
    so the note starts bright and rings out pure. A second, slightly sharp
    voice at three times the frequency adds the shimmer."""
    n = int(3.2 * SR)
    t = times(n)
    f = hz(e["midi"])
    index = 2.2 * np.exp(-t / 0.18) + 0.35
    a = np.sin(TAU * f * t + index * np.sin(TAU * 2 * f * t))
    b = 0.45 * np.sin(TAU * f * 1.0035 * t + 0.8 * index * np.sin(TAU * 3 * f * t))
    sig = (a + b) * strike(t, 1.3)
    return pan(0.11 * e["vel"] * sig, e["pan"])


def memory(e, rng):
    """A warm memory bell: FM at the inharmonic ratio 1 : 1.4, which sounds
    like a bell, over a soft sine an octave down. Long and golden."""
    n = int(4.5 * SR)
    t = times(n)
    f = hz(e["midi"])
    index = 3.2 * np.exp(-t / 0.6) + 0.5
    bell = np.sin(TAU * f * t + index * np.sin(TAU * 1.4 * f * t))
    low = 0.6 * np.sin(TAU * f / 2 * t)
    sig = (bell * strike(t, 2.6) + low * strike(t, 3.4))
    return pan(0.16 * e["vel"] * sig, e["pan"])


def pluck(e, rng):
    """A crystalline raindrop: six slightly stretched harmonics, the higher
    ones dying faster, plus a sparkle two octaves up that lasts a moment."""
    n = int(1.8 * SR)
    t = times(n)
    f = hz(e["midi"])
    sig = np.zeros(n)
    for k in range(1, 7):
        fk = k * f * np.sqrt(1 + 0.0008 * k * k)
        if fk > 18000:
            break
        sig += np.sin(TAU * fk * t) / k ** 1.3 * strike(t, 0.9 / k ** 0.8)
    sig += 0.25 * np.sin(TAU * 4 * f * t) * strike(t, 0.05)
    return pan(0.17 * e["vel"] * sig, e["pan"])


def bass(e, rng):
    """A warm swelling bass: a sine with a little second and third harmonic,
    rounded by tanh so it stays soft."""
    hold = score.BAR
    n = int((hold + 1.0) * SR)
    t = times(n)
    f = hz(e["midi"])
    raw = np.sin(TAU * f * t) + 0.35 * np.sin(TAU * 2 * f * t) + 0.12 * np.sin(TAU * 3 * f * t)
    sig = np.tanh(1.5 * raw) / np.tanh(1.5) * envelope(n, 0.7, hold, 1.0)
    return 0.09 * e["vel"] * sig, 0.09 * e["vel"] * sig


FORMANTS = ((750, 130, 1.0), (1150, 160, 0.6), (2600, 250, 0.25))   # an open "ah"


def choir(e, rng):
    """An airy choir: harmonics shaped by the three formants of an open
    "ah", with a slow vibrato that grows in, two voices per note."""
    hold = e["dur"]
    n = int((hold + 1.4) * SR)
    t = times(n)
    env = envelope(n, 1.0, hold, 1.4)
    depth = 0.004 * np.minimum(1, t / 1.0)
    left, right = np.zeros(n), np.zeros(n)
    for i, m in enumerate(e["midi"]):
        f = hz(m)
        for side, rate, cents in ((left, 5.1, -5), (right, 4.7, 5)):
            g = f * 2 ** (cents / 1200)
            phase = TAU * g * (t + depth * np.sin(TAU * rate * t + i) / (TAU * rate))
            for k in range(1, int(3500 / g) + 1):
                amp = sum(w * np.exp(-((k * g - c) / b) ** 2) for c, b, w in FORMANTS) + 0.02 / k
                side += amp * np.sin(k * phase)
    g = 0.03 * e["vel"] * env
    return g * left, g * right


INSTRUMENTS = dict(carrier=carrier, pad=pad, ping=ping, glass=glass, memory=memory,
                   pluck=pluck, bass=bass, choir=choir)
BUS = dict(carrier="low", bass="low", pad="pad", choir="pad",
           ping="bells", glass="bells", memory="bells", pluck="bells")


# ------------------------------------------------------------------ effects

def wrap_add(buffer, signal, start):
    """Add a signal into the loop at start; whatever rings past the end
    comes back in at the beginning."""
    n = len(buffer)
    start %= n
    first = min(len(signal), n - start)
    buffer[start:start + first] += signal[:first]
    rest = signal[first:]
    while len(rest):
        buffer[:min(n, len(rest))] += rest[:n]
        rest = rest[n:]


def echo(left, right, delay, feedback=0.4, taps=5):
    """A ping-pong delay that wraps around the loop: each repeat jumps to
    the other side, quieter."""
    d = int(round(delay * SR))
    mono = (left + right) * 0.5
    out_l, out_r = np.zeros_like(left), np.zeros_like(right)
    gain = feedback
    for k in range(1, taps + 1):
        shifted = np.roll(mono, d * k)
        if k % 2:
            out_r += gain * shifted
        else:
            out_l += gain * shifted
        gain *= feedback
    return out_l, out_r


def room(left, right, decay=0.8):
    """A long, soft hall: a feedback delay network of four lines mixed by a
    Hadamard matrix. It runs over three copies of the loop and keeps the
    middle one, so the tail of the end of the loop falls into its start.

    Because every delay is longer than a block, a whole block can be
    computed at once from what the lines held earlier."""
    n = len(left)
    feed = np.stack([np.tile(left, 3), np.tile(right, 3)] * 2)
    total = feed.shape[1]
    delays = [2203, 2797, 3391, 4111]
    h = np.array([[1, 1, 1, 1], [1, -1, 1, -1], [1, 1, -1, -1], [1, -1, -1, 1]]) * 0.5
    block = 2048
    lines = np.zeros((4, total))
    for a in range(0, total, block):
        b = min(total, a + block)
        idx = np.arange(a, b)
        delayed = np.zeros((4, b - a))
        for i, d in enumerate(delays):
            src = idx - d
            ok = src >= 1
            # Average two neighbouring samples: the tail darkens as it fades.
            delayed[i, ok] = 0.5 * (lines[i, src[ok]] + lines[i, src[ok] - 1])
        lines[:, a:b] = feed[:, a:b] + decay * (h @ delayed)
    wet_l = (lines[0] - lines[2])[n:2 * n]
    wet_r = (lines[1] - lines[3])[n:2 * n]
    return wet_l * 0.5, wet_r * 0.5


# ------------------------------------------------------------------ mixing

def render(**overrides):
    s, chords, events, story = score.compose(**overrides)
    n = score.total_samples()
    rng = np.random.default_rng(s["seed"])
    buses = {name: [np.zeros(n), np.zeros(n)] for name in ("low", "pad", "bells")}
    for e in events:
        left, right = INSTRUMENTS[e["voice"]](e, rng)
        bus = buses[BUS[e["voice"]]]
        a = int(round(e["t"] * SR))
        wrap_add(bus[0], left, a)
        wrap_add(bus[1], right, a)

    bells_l, bells_r = buses["bells"]
    el, er = echo(bells_l, bells_r, 0.75 * score.BEAT)
    pad_l, pad_r = buses["pad"]
    low_l, low_r = buses["low"]
    send_l = 0.6 * pad_l + bells_l + 0.5 * el + 0.15 * low_l
    send_r = 0.6 * pad_r + bells_r + 0.5 * er + 0.15 * low_r
    wet_l, wet_r = room(send_l, send_r)
    left = low_l + pad_l + bells_l + 0.32 * el + 0.42 * wet_l
    right = low_r + pad_r + bells_r + 0.32 * er + 0.42 * wet_r

    mix = np.stack([left, right], axis=1)
    mix -= mix.mean(axis=0)                                 # no DC offset
    mix /= np.max(np.abs(mix))
    # A soft clipper: tanh rounds off the few loudest peaks so the whole
    # mix can sit louder without distorting.
    mix = np.tanh(1.25 * mix) / np.tanh(1.25)
    mix *= 10 ** (-1 / 20) / np.max(np.abs(mix))          # peak at -1 dBFS
    return s, mix


def to_pcm16(mix):
    """Interleaved signed 16-bit little-endian samples, left then right."""
    return (np.clip(mix, -1, 1) * 32767).round().astype("<i2").tobytes()


def main():
    ap = argparse.ArgumentParser(description="Render Latent Tide's sound.")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--key", choices=sorted(score.KEYS))
    ap.add_argument("--out", default="latent-tide.wav")
    a = ap.parse_args()
    s, mix = render(seed=a.seed, key=a.key)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(to_pcm16(mix))
    rms = np.sqrt(np.mean(mix ** 2))
    print("%s: %.3f s, %s, seed %d, average %.1f dBFS"
          % (a.out, len(mix) / SR, s["key"], s["seed"], 20 * np.log10(rms)))


if __name__ == "__main__":
    main()
