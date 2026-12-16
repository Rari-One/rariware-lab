"""Kingfisher's sound: a bright chiptune groove, built from numbers.

    python synth.py                          # writes kingfisher.wav
    python synth.py --key millpond --out millpond.wav
    python synth.py --seed 4 --bpm 112 --out slower.wav

Needs NumPy. Every instrument is a formula: pulse waves for the lead and
the falling dive, a triangle for the bass, swept sines for the kick, the
bird's call and the bloop underwater, and seeded noise for the hats, the
snap and the splashes. A small feedback delay network makes the room.
Writes one 48 kHz, 16-bit stereo WAV that lasts exactly one picture loop.
"""
import argparse
import wave

import numpy as np

import score

SR = score.SAMPLE_RATE


# ------------------------------------------------------------------ building blocks

def times(n):
    return np.arange(n) / SR


def envelope(n, attack, decay):
    """A fast linear rise, then an exponential fall with time constant decay."""
    t = times(n)
    rise = np.clip(t / max(attack, 1e-4), 0, 1)
    return rise * np.exp(-np.maximum(0, t - attack) / decay)


def release(n, length):
    """Fade the last few milliseconds of a note to zero so it never clicks."""
    k = min(n, int(length * SR))
    gain = np.ones(n)
    if k:
        gain[-k:] = np.linspace(1, 0, k)
    return gain


def phase(freq):
    """Running phase for a frequency that may change every sample."""
    return 2 * np.pi * np.cumsum(freq / SR)


def pulse(ph, duty, freq_top):
    """A band-limited pulse wave: the Fourier series of a rectangle wave,
    stopped below 9 kHz so the sweep never aliases. Duty 0.25 is the thin,
    nasal tone of old game consoles."""
    out = np.zeros_like(ph)
    k = 1
    while k * freq_top < 9000 and k <= 24:
        out += np.sin(np.pi * k * duty) / k * np.cos(k * ph)
        k += 1
    return out * 1.2


def triangle(ph, freq):
    """Odd harmonics falling as 1/k^2 with alternating signs."""
    out = np.zeros_like(ph)
    for i, k in enumerate(range(1, 16, 2)):
        if k * freq > 9000:
            break
        out += (-1) ** i * np.sin(k * ph) / (k * k)
    return out * 8 / np.pi ** 2


def pan(signal, position):
    """Equal-power panning: -1 is hard left, +1 hard right."""
    angle = (position + 1) * np.pi / 4
    return np.cos(angle) * signal, np.sin(angle) * signal


def smooth(x, width):
    """A moving average: the simplest low-pass filter."""
    if width <= 1:
        return x
    return np.convolve(x, np.ones(width) / width, mode="same")


def brighten(x):
    """A first difference: keeps the hiss, drops the rumble."""
    return np.diff(x, prepend=0.0)


# ------------------------------------------------------------------ instruments

def lead(e, rng):
    """The melody: a 25% pulse wave with a quick octave blip at the start
    (a chiptune trick for a sharper attack) and a little late vibrato."""
    n = int((e["dur"] + 0.25) * SR)
    t = times(n)
    f0 = score.hz(e["pitch"])
    vibrato = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.12) / 0.2, 0, 1)
    freq = f0 * vibrato * np.where(t < 0.018, 2.0, 1.0)
    tone = pulse(phase(freq), 0.25, f0 * 2)
    env = envelope(n, 0.004, 0.22) * (0.75 + 0.25 * (t < e["dur"]))
    return 0.2 * e["vel"] * tone * env * release(n, 0.05)


def pad(e, rng):
    """Two softly detuned additive tones per note, slow to rise."""
    n = int((e["dur"] + 0.6) * SR)
    t = times(n)
    f0 = score.hz(e["pitch"])
    tone = np.zeros(n)
    for cents in (-7, 7):
        f = f0 * 2 ** (cents / 1200)
        for k in range(1, 7):
            tone += np.sin(2 * np.pi * f * k * t + k) / k ** 1.6
    rise = np.clip(t / 0.35, 0, 1)
    fall = np.clip((e["dur"] + 0.6 - t) / 0.6, 0, 1)
    return 0.028 * e["vel"] * tone * rise * fall


def bass(e, rng):
    n = int((e["dur"] + 0.05) * SR)
    f0 = score.hz(e["pitch"])
    ph = phase(np.full(n, f0))
    tone = triangle(ph, f0) + 0.35 * np.sin(ph)          # plus a solid fundamental
    env = envelope(n, 0.006, 0.35) * release(n, 0.04)
    return 0.26 * e["vel"] * tone * env


def kick(e, rng):
    """A sine that sweeps from 140 Hz down to 48 Hz as it fades."""
    n = int(0.35 * SR)
    t = times(n)
    freq = 48 + 92 * np.exp(-t / 0.035)
    body = np.sin(phase(freq)) * np.exp(-t / 0.16)
    click = rng.standard_normal(n) * np.exp(-t / 0.002) * 0.3
    return 0.38 * e["vel"] * (body + click)


def hat(e, rng):
    n = int(0.09 * SR)
    noise = brighten(brighten(rng.standard_normal(n)))
    return 0.035 * e["vel"] * noise * envelope(n, 0.001, 0.025)


def snap(e, rng):
    """A finger snap: three tiny bursts of mid-range noise, then a tail."""
    n = int(0.2 * SR)
    t = times(n)
    noise = brighten(smooth(rng.standard_normal(n), 4))
    bursts = sum(np.exp(-np.maximum(0, t - d) / 0.004) * (t >= d) for d in (0, 0.009, 0.019))
    return 0.16 * e["vel"] * noise * (0.6 * bursts + np.exp(-t / 0.06))


def chirp(e, rng):
    """The kingfisher's call: three quick rising whistles."""
    n = int(0.42 * SR)
    t = times(n)
    out = np.zeros(n)
    f0 = score.hz(e["pitch"])
    for k, start in enumerate((0.0, 0.12, 0.24)):
        local = t - start
        on = (local >= 0) & (local < 0.09)
        freq = f0 * (1 + 0.28 * np.clip(local / 0.09, 0, 1)) * (1 + 0.02 * k)
        out += np.sin(phase(freq)) * on * np.sin(np.pi * np.clip(local / 0.09, 0, 1)) ** 2
    return 0.16 * e["vel"] * out


def dive(e, rng):
    """The dive: a pulse wave sweeping down three octaves, faster and faster."""
    n = int(e["dur"] * SR)
    t = times(n) / e["dur"]
    f_top = score.hz(e["pitch"])
    freq = f_top * 2 ** (-3 * t ** 1.6)
    tone = pulse(phase(freq), 0.125, f_top)
    return 0.14 * e["vel"] * tone * (0.4 + 0.6 * t) * release(n, 0.02)


def rise(e, rng):
    """The climb back out: a pulse sweeping up two octaves."""
    n = int(e["dur"] * SR)
    t = times(n) / e["dur"]
    f_low = score.hz(e["pitch"])
    freq = f_low * 2 ** (2 * t)
    tone = pulse(phase(freq), 0.25, f_low * 4)
    return 0.09 * e["vel"] * tone * np.sin(np.pi * np.clip(t * 1.1, 0, 1)) * release(n, 0.02)


def splash(e, rng):
    """A splash: a burst of noise that loses its high end as it dies away,
    with a few droplets (short high pings) scattered through it."""
    n = int(e["dur"] * SR)
    t = times(n)
    noise = rng.standard_normal(n)
    bright = brighten(noise) * np.exp(-t / 0.06)
    dull = smooth(noise, 12) * np.exp(-t / 0.25) * 2.5
    drops = np.zeros(n)
    for _ in range(9):
        start = rng.uniform(0.05, e["dur"] * 0.7)
        f = rng.uniform(1400, 3200)
        local = np.maximum(t - start, 0)
        drops += (t >= start) * np.sin(2 * np.pi * f * (1 + 2 * local) * local) * np.exp(-local / 0.02)
    out = (bright + dull) * np.clip(t / 0.004, 0, 1) + 0.25 * drops
    return 0.11 * e["vel"] * out * release(n, 0.1)


def bloop(e, rng):
    """A muffled gulp underwater: a sine bending upward."""
    n = int(e["dur"] * SR)
    t = times(n)
    freq = 220 + 700 * (t / e["dur"]) ** 2
    return 0.25 * e["vel"] * np.sin(phase(freq)) * np.sin(np.pi * t / e["dur"])


def knock(e, rng):
    """A fish knocked on a branch: three damped sines, like a woodblock."""
    n = int(e["dur"] * SR)
    t = times(n)
    out = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d)
              for f, a, d in ((340, 1.0, 0.05), (720, 0.6, 0.03), (1190, 0.3, 0.015)))
    return 0.2 * e["vel"] * out


INSTRUMENTS = dict(lead=lead, pad=pad, bass=bass, kick=kick, hat=hat, snap=snap,
                   chirp=chirp, dive=dive, rise=rise, splash=splash, bloop=bloop,
                   knock=knock)
EFFECTS = ("chirp", "dive", "rise", "splash", "bloop", "knock")


# ------------------------------------------------------------------ effects

def echo(left, right, delay, feedback=0.38, taps=4):
    """A ping-pong delay: each repeat jumps to the other side, quieter."""
    d = int(delay * SR)
    out_l, out_r = np.zeros_like(left), np.zeros_like(right)
    mono = (left + right) * 0.5
    gain = feedback
    for k in range(1, taps + 1):
        shifted = np.zeros_like(left)
        shifted[d * k:] = mono[:len(mono) - d * k]
        if k % 2:
            out_r += gain * shifted
        else:
            out_l += gain * shifted
        gain *= feedback
    return out_l, out_r


def duck(n, kicks, depth=0.45, recover=0.18):
    """Sidechain ducking: the pad dips on every kick and swells back."""
    gain = np.ones(n)
    dip = 1 - depth * np.exp(-times(int(recover * 4 * SR)) / recover)
    for start in kicks:
        a = int(start * SR)
        b = min(n, a + len(dip))
        if a < n:
            gain[a:b] = np.minimum(gain[a:b], dip[:b - a])
    return gain


def room(left, right, mix=0.22, decay=0.62):
    """A feedback delay network: four delay lines whose outputs are mixed
    by a Hadamard matrix and fed back in. Mixing every line into every
    other one spreads each echo into a dense, smooth tail.

    Because every delay is longer than a block, a whole block can be
    computed at once from what the lines held earlier.
    """
    n = len(left)
    delays = [1931, 2357, 2797, 3251]
    h = np.array([[1, 1, 1, 1], [1, -1, 1, -1], [1, 1, -1, -1], [1, -1, -1, 1]]) * 0.5
    block = 1024
    lines = np.zeros((4, n))
    feed = np.stack([left, right, left, right])
    for a in range(0, n, block):
        b = min(n, a + block)
        idx = np.arange(a, b)
        delayed = np.zeros((4, b - a))
        for i, d in enumerate(delays):
            src = idx - d
            ok = src >= 1
            # Average two neighbouring samples: a gentle low-pass, so the
            # tail darkens as it fades, as real rooms do.
            delayed[i, ok] = 0.5 * (lines[i, src[ok]] + lines[i, src[ok] - 1])
        lines[:, a:b] = feed[:, a:b] + decay * (h @ delayed)
    wet_l = lines[0] - lines[2]
    wet_r = lines[1] - lines[3]
    return left + mix * wet_l * 0.5, right + mix * wet_r * 0.5


# ------------------------------------------------------------------ mixing

def render(**overrides):
    s, chords, events, st = score.compose(**overrides)
    n = score.total_samples(s)
    rng = np.random.default_rng(s["seed"])
    buses = {name: [np.zeros(n), np.zeros(n)] for name in ("pad", "lead", "dry", "fx")}
    for e in events:
        a = int(round(e["t"] * SR))
        if a >= n:
            continue
        sig = INSTRUMENTS[e["voice"]](e, rng)
        b = min(n, a + len(sig))
        voice = e["voice"]
        bus = voice if voice in ("pad", "lead") else ("fx" if voice in EFFECTS else "dry")
        l, r = pan(sig[:b - a], e["pan"])
        buses[bus][0][a:b] += l
        buses[bus][1][a:b] += r

    gain = duck(n, [e["t"] for e in events if e["voice"] == "kick"])
    beat = 60.0 / s["bpm"]
    lead_l, lead_r = buses["lead"]
    el, er = echo(lead_l, lead_r, beat * 0.75)
    left = buses["pad"][0] * gain + lead_l + 0.5 * el + buses["dry"][0] + buses["fx"][0]
    right = buses["pad"][1] * gain + lead_r + 0.5 * er + buses["dry"][1] + buses["fx"][1]
    left, right = room(left, right)

    # Fade the last 0.4 s so the loop starts again from silence.
    k = int(0.4 * SR)
    fade = np.linspace(1, 0, k) ** 2
    left[-k:] *= fade
    right[-k:] *= fade
    mix = np.stack([left, right], axis=1)
    mix /= np.max(np.abs(mix))
    # A soft clipper: tanh rounds off the few loudest peaks (the kick and
    # the splash) so the whole mix can sit louder without distorting.
    mix = np.tanh(1.3 * mix) / np.tanh(1.3)
    mix *= 10 ** (-1 / 20) / np.max(np.abs(mix))          # peak at -1 dBFS
    return s, mix


def to_pcm16(mix):
    """Interleaved signed 16-bit little-endian samples, left then right."""
    return (np.clip(mix, -1, 1) * 32767).round().astype("<i2").tobytes()


def main():
    ap = argparse.ArgumentParser(description="Render Kingfisher's sound.")
    for flag, kind in (("--seed", int), ("--bpm", float), ("--bars", int)):
        ap.add_argument(flag, type=kind)
    ap.add_argument("--key", choices=sorted(score.KEYS))
    ap.add_argument("--out", default="kingfisher.wav")
    a = ap.parse_args()
    s, mix = render(seed=a.seed, bpm=a.bpm, bars=a.bars, key=a.key)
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
