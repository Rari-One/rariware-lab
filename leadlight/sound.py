"""Leadlight, the music: glass, harp, a low sea and one whale.

Everything is additive synthesis (sums of sine waves) plus filtered noise,
written into a buffer that is exactly one loop long. Anything that rings past
the end is folded back to the start, so the last echo of the night is already
in the first bar of the morning.

Needs NumPy. Run `python sound.py soundtrack.wav` to write the 60 s stereo WAV.
"""
import math
import sys
import wave

import numpy as np

import score

RATE = 48000
N = RATE * score.SECONDS
TAU = math.tau


def hertz(pitch):
    return 440 * 2 ** ((pitch - 69) / 12)


def place(bus, start, sound, gain=1.0, pan=0.0):
    """Mix a mono sound in at a time, wrapping around the loop. Equal-power pan."""
    at = (int(round(start * RATE)) + np.arange(len(sound))) % N
    angle = (pan + 1) * math.pi / 4
    bus[0, at] += sound * gain * math.cos(angle)
    bus[1, at] += sound * gain * math.sin(angle)


def clock(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def ease(t, attack, hold, release):
    """An envelope that swells, holds and fades without corners."""
    up = np.clip(t / attack, 0, 1)
    down = np.clip((hold + release - t) / release, 0, 1)
    return np.sin(up * math.pi / 2) ** 2 * np.sin(down * math.pi / 2) ** 2


def glass_note(pitch, seconds):
    """GLASS HARMONICA: a wet finger on a rim. Slow start, nearly pure tone."""
    t = clock(seconds + 1.5)
    f = hertz(pitch)
    vibrato = .0022 * np.sin(TAU * 4.8 * t) * np.clip(t / .8, 0, 1)
    phase = TAU * np.cumsum(f * (1 + vibrato)) / RATE
    tone = np.sin(phase) + .20 * np.sin(2 * phase + .4) + .07 * np.sin(3 * phase) + .025 * np.sin(4.02 * phase)
    strike = np.exp(-t * 9) * (.20 * np.sin(2.76 * phase) + .08 * np.sin(5.4 * phase))    # the tap of the pane lighting
    return tone * ease(t, .07, seconds, 1.4) * (.82 + .18 * np.exp(-t * 2)) + strike


def harp_note(pitch):
    """A plucked string: higher partials start weaker and die sooner."""
    t = clock(2.6)
    f = hertz(pitch)
    out = np.zeros_like(t)
    for k in range(1, 9):
        if f * k < 12000:
            out += np.sin(TAU * f * k * t * (1 + .00008 * k * k)) * math.sin(k * math.pi * .28) / k ** 1.25 * np.exp(-t * (1.7 + .9 * k))
    return out * np.clip(t / .003, 0, 1) * np.clip((2.6 - t) / .2, 0, 1)


def bass_note(pitch, seconds):
    t = clock(seconds + .5)
    f = hertz(pitch)
    tone = np.sin(TAU * f * t) + .42 * np.sin(TAU * 2 * f * t) + .14 * np.sin(TAU * 3 * f * t)
    return tone * ease(t, .06, seconds, .5) * (.55 + .45 * np.exp(-t * 1.4))


def pad_note(pitch, seconds, seed):
    """Three slightly mistuned voices beat against each other like a small choir."""
    t = clock(seconds + 1.2)
    out = np.zeros_like(t)
    rng = np.random.default_rng(seed)
    for cents in (-6, 0, 7):
        f = hertz(pitch) * 2 ** (cents / 1200)
        for k in range(1, 6):
            out += np.sin(TAU * f * k * t + rng.uniform(0, TAU)) / k ** 2.1
    return out * ease(t, .9, seconds, 1.2) / 3


def whale_call(points, seconds):
    """A voice sliding between pitches. Its overtones open as it gets louder."""
    t = clock(seconds)
    when, notes = zip(*points)
    glide = np.interp(t, when, [math.log2(hertz(score.midi(n))) for n in notes])
    kernel = np.hanning(RATE // 4)
    padded = np.pad(glide, len(kernel) // 2, mode="edge")
    glide = np.convolve(padded, kernel / kernel.sum(), "valid")[:len(t)]
    phase = TAU * np.cumsum(2 ** glide * (1 + .006 * np.sin(TAU * 5.2 * t))) / RATE
    loud = np.sin(np.clip(t / seconds, 0, 1) * math.pi) ** .8
    return sum(np.sin(k * phase) * loud ** (1 + .45 * k) / k ** 1.3 for k in range(1, 8)) * loud


def noise(rng, low, high, length):
    """White noise shaped in the frequency domain. The FFT is circular, so it loops."""
    spectrum = np.fft.rfft(rng.standard_normal(length))
    f = np.fft.rfftfreq(length, 1 / RATE)
    spectrum *= np.exp(-(np.maximum(f - high, 0) / (high * .6)) ** 2) * (1 - np.exp(-(f / low) ** 2)) / np.sqrt(1 + f / 200)
    out = np.fft.irfft(spectrum, length)
    return out / np.abs(out).max()


def room(bus, seconds=3.4, seed=5):
    """REVERB: convolve with decaying noise. A circular FFT wraps the tail."""
    rng = np.random.default_rng(seed)
    t = clock(seconds)
    wet = np.empty_like(bus)
    for side in range(2):
        echo = np.zeros(N)
        tail = rng.standard_normal(len(t)) * np.exp(-t * 6.9 / seconds) * np.clip(t / .02, 0, 1)
        tail = np.convolve(tail, np.hanning(9) / np.hanning(9).sum(), "same")       # soften the top
        echo[:len(tail)] = tail / math.sqrt((tail ** 2).sum())
        source = .75 * bus[side] + .25 * bus[1 - side]
        wet[side] = np.fft.irfft(np.fft.rfft(source) * np.fft.rfft(echo), N)
    return wet


def render():
    dry, far = np.zeros((2, N)), np.zeros((2, N))
    rng = np.random.default_rng(3)

    for start, length, pitch in score.melody():
        bar = int(start / score.BAR)
        level = .30 if bar in (18, 19) else .235
        place(far, start, glass_note(pitch, length * .92), level, .22)
        if bar in (18, 19):                                     # the leap is sung in octaves
            place(far, start, glass_note(pitch - 12, length * .92), .15, -.2)
    for i, (start, _, pitch) in enumerate(score.harp()):
        accent = 1.15 if i % 3 == 0 else .85
        place(far, start, harp_note(pitch), .20 * accent, -.42 + .16 * (i % 6))
    for start, length, pitch in score.bass():
        place(dry, start, bass_note(pitch, length), .20)
    for bar, (_, chord) in enumerate(score.CHORDS):
        level = .030 + .022 * math.sin(math.pi * bar / 24) + (.030 if bar in (18, 19) else 0)
        for i, name in enumerate(chord.split()):
            place(far, bar * score.BAR - .25, pad_note(score.midi(name), score.BAR, bar * 9 + i), level, -.6 + .4 * i)

    # The whale: an answer in the bass by day, then a rising call before the leap.
    place(far, 8.75, whale_call([(0, "D3"), (1.2, "A3"), (2.6, "F#3"), (3.6, "D3")], 3.6), .15, -.5)
    place(far, 13.75, whale_call([(0, "A2"), (1.4, "E3"), (3.2, "D3")], 3.2), .13, .4)
    place(far, 41.25, whale_call([(0, "D2"), (1.6, "D3"), (2.7, "G3"), (3.75, "F4")], 3.9), .24, -.4)

    # Loudness by bar: hushed at dawn, open by noon, nearly silent before the
    # leap, full on the splash. It ends where it began, for the loop.
    t = np.arange(N) / RATE
    level = np.interp(t / score.BAR, [0, 5, 9, 12, 15.5, 17, 18, 18.3, 20.5, 23, 24], [.42, .60, .74, .74, .52, .40, .52, .95, .95, .52, .42])
    dry *= level
    far *= level

    # The sea, breathing in whole cycles per loop.
    for side in range(2):
        surf = noise(rng, 90, 700, N)
        swell = .55 + .45 * np.sin(TAU * 12 * t / score.SECONDS + side * 1.1) * np.sin(TAU * t / score.SECONDS * 5 + .7)
        dry[side] += surf * swell * .06

    # Out of the water, back into it, and the tail a moment later.
    for when, size, pan, dark in ((score.BREACH, .22, -.45, 2400), (score.SPLASH, .46, .4, 1700), (score.SPLASH + .9, .15, .5, 2600)):
        s = clock(3.2)
        burst = noise(rng, 60, dark, len(s)) * np.clip(s / .012, 0, 1) * (np.exp(-s * 2.2) + .5 * np.exp(-s * 9))
        place(far, when, burst * np.clip((3.2 - s) / .4, 0, 1), size, pan)
    s = clock(2.8)                                              # a drum under the splash, falling in pitch
    drum = np.sin(TAU * (73.4 * s + 2.2 * (1 - np.exp(-s * 18)))) * np.exp(-s * 2.1) * np.clip(s / .004, 0, 1)
    place(dry, score.SPLASH, drum, .42)
    for i, name in enumerate("D5 F#5 A5 D6 F#6 A6".split()):    # spray falling as bells
        place(far, score.SPLASH + .16 * i + .1, harp_note(score.midi(name)), .15, .6 - .2 * i)

    mix = dry + far * .80 + room(far) * .42
    mix -= mix.mean(axis=1, keepdims=True)
    mix = np.tanh(mix / np.abs(mix).max() * 1.15)                # gentle limiting at the splash
    return mix / np.abs(mix).max() * .84


def write_wav(path):
    pcm = np.round(render() * 32767).astype("<i2").T.tobytes()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "soundtrack.wav"
    write_wav(target)
    print(f"wrote {target}: {score.SECONDS} s, 48 kHz stereo")
