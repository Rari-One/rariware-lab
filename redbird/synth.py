"""Redbird's sound: turns the events in score.py into a stereo track.

Needs NumPy (tested with numpy==2.5.3). No samples or recordings: every
voice is built from sine waves and seeded noise.

    python synth.py                         # writes redbird.wav (journey, full)
    python synth.py --progression macro --out macro.wav
    python synth.py --seed 9 --bpm 118 --intensity sparse --bars 8 --out calm.wav

Writes one 48 kHz, 16-bit stereo WAV file (or raw PCM with --pcm). The
same flags always give the same bytes.
"""
import argparse
import wave

import numpy as np

import score

SR = score.SAMPLE_RATE


def midi_hz(n):
    return 440.0 * 2.0 ** ((n - 69) / 12.0)


def envelope(n, attack, release_at, release):
    """Attack-hold-release envelope, n samples long, times in seconds.

    Raised-cosine ramps instead of straight lines keep every edge smooth,
    so no note starts or stops with a click.
    """
    t = np.arange(n) / SR
    env = np.ones(n)
    a = t < attack
    env[a] = 0.5 - 0.5 * np.cos(np.pi * t[a] / attack)
    r = t >= release_at
    env[r] *= 0.5 + 0.5 * np.cos(np.pi * np.minimum(1.0, (t[r] - release_at) / release))
    return env


def additive(freq, n, partials):
    """Sum of harmonics: partials is a list of (harmonic, amplitude, decay).

    Additive synthesis: a sound is built from sine waves at whole-number
    multiples of the pitch. Fading the upper harmonics faster than the
    fundamental makes a note start bright and mellow out, the way a
    plucked string does. Harmonics above 18 kHz are skipped, so nothing
    aliases.
    """
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, amp, decay in partials:
        if freq * k > 18000:
            continue
        wave_ = np.sin(2 * np.pi * freq * k * t)
        out += amp * (wave_ * np.exp(-t * decay) if decay else wave_)
    return out


# ------------------------------------------------------------------ voices

def pad(e):
    """Warm pad: two slightly detuned soft saws per note, one per side.

    The saw keeps only its first eight harmonics and rolls them off
    quickly, which sounds like a saw through a low-pass filter. Detuning
    the left and right copies by a few cents makes them beat slowly,
    which is the classic chorus shimmer.
    """
    n = int((e["dur"] + 0.6) * SR)
    env = envelope(n, 0.35, e["dur"], 0.6)
    f = midi_hz(e["pitch"])
    saw = [(k, (1.0 / k) * np.exp(-k / 2.5), 0) for k in range(1, 9)]
    left = additive(f * 2 ** (-6 / 1200), n, saw)
    right = additive(f * 2 ** (6 / 1200), n, saw)
    g = 0.17 * e["vel"]
    return g * left * env, g * right * env


def pluck(e):
    """Chiptune-flavoured pluck: odd harmonics (a soft square) that decay
    fast, the higher ones faster, with an octave sparkle on top."""
    n = int((e["dur"] + 0.25) * SR)
    f = midi_hz(e["pitch"])
    partials = [(1, 1.0, 5.0), (2, 0.18, 14.0), (3, 0.33, 11.0),
                (5, 0.14, 18.0), (7, 0.07, 26.0)]
    tone = additive(f, n, partials) * envelope(n, 0.004, e["dur"], 0.2)
    return pan(0.30 * e["vel"] * tone, e["pan"])


def bass(e):
    """Round bass: a sine with a little second and third harmonic, softly
    saturated with tanh so it sits warm under the pad."""
    n = int((e["dur"] + 0.08) * SR)
    f = midi_hz(e["pitch"])
    tone = additive(f, n, [(1, 1.0, 1.2), (2, 0.3, 4.0), (3, 0.12, 6.0)])
    tone = np.tanh(1.6 * tone) / np.tanh(1.6)
    tone *= envelope(n, 0.008, e["dur"], 0.08)
    return pan(0.17 * e["vel"] * tone, 0.0)


def kick(e):
    """Soft kick: a sine whose pitch falls from about 115 Hz to 45 Hz.

    The phase is the running sum of the frequency (np.cumsum), which is
    how you sweep an oscillator's pitch without jumps.
    """
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    freq = 45 + 70 * np.exp(-t / 0.03)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    tone = np.sin(phase) * np.exp(-t / 0.13) * envelope(n, 0.002, 0.3, 0.12)
    return pan(0.52 * e["vel"] * tone, 0.0)


def noise_hit(e, rng, length, decay, brightness, gain):
    """Seeded noise with a fast decay: hats, shaker and the backbeat tap.

    Taking differences of neighbouring samples is a simple high-pass
    filter: each pass removes more of the low rumble and keeps the hiss.
    A short moving average then trims the harshest top end.
    """
    n = int(length * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n + brightness)
    for _ in range(brightness):
        x = np.diff(x)
    x = np.convolve(x, np.ones(3) / 3, mode="same")
    x /= np.max(np.abs(x)) + 1e-12
    shape = np.exp(-t / decay) * envelope(n, 0.0015, length * 0.8, length * 0.2)
    return pan(gain * e["vel"] * x * shape, e["pan"])


def tap(e, rng):
    """Backbeat tap: a short body tone under a puff of noise."""
    left, right = noise_hit(e, rng, 0.16, 0.035, 1, 0.18)
    n = len(left)
    t = np.arange(n) / SR
    body = 0.18 * e["vel"] * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.03)
    return left + body, right + body


def pan(mono, p):
    """Equal-power pan: p = -1 is hard left, +1 hard right."""
    angle = (p + 1) * np.pi / 4
    return mono * np.cos(angle) * np.sqrt(2), mono * np.sin(angle) * np.sqrt(2)


# ------------------------------------------------------------------ effects

def room(n, seed, seconds=1.4, tau=0.32):
    """A synthetic room: an impulse response of decaying stereo noise.

    Convolution reverb: every sample of the dry sound triggers a copy of
    this decaying noise, which smears it into a soft room. Smoothing the
    noise more as it decays darkens the tail, like air absorbing treble.
    """
    rng = np.random.default_rng(seed + 1)
    m = int(seconds * SR)
    t = np.arange(m) / SR
    out = []
    for _ in range(2):
        x = rng.standard_normal(m)
        dark = np.convolve(x, np.ones(9) / 9, mode="same")
        mix = np.minimum(1.0, t / seconds * 2)
        ir = ((1 - mix) * x + mix * dark) * np.exp(-t / tau)
        ir[: int(0.012 * SR)] = 0  # a short gap before the first reflections
        out.append(ir / np.sqrt(np.sum(ir ** 2)))
    return out


def convolve(x, ir):
    """Fast convolution through the FFT, trimmed to the input length."""
    size = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)
    return y[: len(x)]


def echo(left, right, delay, feedback, repeats):
    """Ping-pong delay: each repeat swaps sides and gets quieter."""
    d = int(delay * SR)
    out_l, out_r = left.copy(), right.copy()
    src_l, src_r = left, right
    for i in range(1, repeats + 1):
        g = feedback ** i
        a, b = (src_r, src_l) if i % 2 else (src_l, src_r)
        out_l[i * d:] += g * a[: len(a) - i * d]
        out_r[i * d:] += g * b[: len(b) - i * d]
    return out_l, out_r


def duck(n, kick_times, depth=0.3, recover=0.18):
    """Sidechain pump: the pad dips briefly on every kick and swells back,
    which gives the groove its gentle breathing."""
    t = np.arange(n) / SR
    gain = np.ones(n)
    for k in kick_times:
        i = int(round(k * SR))
        seg = t[i:] - k
        dip = depth * np.exp(-seg / recover) * np.minimum(1.0, seg / 0.01)
        gain[i:] = np.minimum(gain[i:], 1 - dip)
    return gain


# ------------------------------------------------------------------ render

def render(**overrides):
    """Render one variant. Returns (settings, stereo float array n x 2)."""
    s, chords, events = score.compose(**overrides)
    n = score.total_samples(s)
    rng = np.random.default_rng(s["seed"])
    buses = {name: [np.zeros(n), np.zeros(n)] for name in ("pad", "pluck", "dry")}

    def place(bus, t, lr):
        i = int(round(t * SR))
        if i >= n:
            return
        for ch in range(2):
            seg = lr[ch][: n - i]
            buses[bus][ch][i:i + len(seg)] += seg

    for e in events:
        v = e["voice"]
        if v == "pad":
            place("pad", e["t"], pad(e))
        elif v == "pluck":
            place("pluck", e["t"], pluck(e))
        elif v == "bass":
            place("dry", e["t"], bass(e))
        elif v == "kick":
            place("dry", e["t"], kick(e))
        elif v == "hat":
            place("dry", e["t"], noise_hit(e, rng, 0.09, 0.018, 2, 0.30))
        elif v == "shaker":
            place("dry", e["t"], noise_hit(e, rng, 0.07, 0.022, 1, 0.10))
        elif v == "tap":
            place("dry", e["t"], tap(e, rng))

    kicks = [e["t"] for e in events if e["voice"] == "kick"]
    pump = duck(n, kicks)
    pad_l, pad_r = (ch * pump for ch in buses["pad"])
    beat = score.beat_seconds(s)
    pl_l, pl_r = echo(*buses["pluck"], delay=0.75 * beat, feedback=0.32, repeats=4)

    ir_l, ir_r = room(n, s["seed"])
    send_l = 0.5 * pad_l + 0.55 * pl_l + 0.15 * buses["dry"][0]
    send_r = 0.5 * pad_r + 0.55 * pl_r + 0.15 * buses["dry"][1]
    wet_l, wet_r = convolve(send_l, ir_l), convolve(send_r, ir_r)

    left = pad_l + pl_l + buses["dry"][0] + 0.35 * wet_l
    right = pad_r + pl_r + buses["dry"][1] + 0.35 * wet_r
    mix = np.stack([left, right], axis=1)

    # Fade the last 0.4 s to exact silence so the loop restarts cleanly,
    # then scale the loudest sample to -1 dBFS.
    fade = int(0.4 * SR)
    mix[-fade:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fade)))[:, None]
    mix *= 10 ** (-1 / 20) / np.max(np.abs(mix))
    return s, mix


def to_pcm16(mix):
    """Interleaved signed 16-bit little-endian samples, left then right."""
    return np.round(mix * 32767).astype("<i2").tobytes()


def main():
    ap = argparse.ArgumentParser(description="Render a Redbird variant.")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--progression", choices=sorted(score.PROGRESSIONS))
    ap.add_argument("--intensity", choices=("sparse", "full"))
    ap.add_argument("--bars", type=int)
    ap.add_argument("--out", default="redbird.wav", help="output file (default redbird.wav)")
    ap.add_argument("--pcm", action="store_true", help="write headerless PCM instead of WAV")
    a = ap.parse_args()
    s, mix = render(seed=a.seed, bpm=a.bpm, progression=a.progression,
                    intensity=a.intensity, bars=a.bars)
    data = to_pcm16(mix)
    if a.pcm:
        with open(a.out, "wb") as f:
            f.write(data)
    else:
        with wave.open(a.out, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(data)
    rms = np.sqrt(np.mean(mix ** 2))
    print("%s: %s, %s, seed %d, %g bpm, %d bars, %.3f s, peak -1.0 dBFS, rms %.1f dBFS"
          % (a.out, s["progression"], s["intensity"], s["seed"], s["bpm"], s["bars"],
             len(mix) / SR, 20 * np.log10(rms)))


if __name__ == "__main__":
    main()
