"""Holiday Carousel — original 16-bar upbeat Christmas waltz in F major (144 BPM, 3/4).

Synthesizes fairground calliope pipes, sparkling glockenspiel, bouncy oom-pah-pah
brass bass and accordion chords, bright sleigh bells, and a festive triangle at
48 kHz stereo using NumPy only.
"""
import math
import numpy as np

RATE = 48000
FPS = 24
FRAMES = 480                        # 20.0 s exact (16 bars x 30 frames/bar)
BARS = 16
BAR_SEC = 1.25                      # 144 BPM in brisk, joyful 3/4 waltz time
BAR_SAMPLES = int(RATE * BAR_SEC)   # 60,000 stereo sample pairs per bar
BEAT_SAMPLES = BAR_SAMPLES // 3     # 20,000 samples per quarter-note beat
TOTAL = BARS * BAR_SAMPLES          # 960,000 sample pairs = 3,840,000 bytes

# Original 16-bar festive waltz in bright F major:
# (bass_midi, chord_midis, melody_of_(beat_offset, midi, dur_beats))
WALTZ = [
    # Phrase A (bars 0-3): bouncy carousel theme opening in bright F major.
    (41, (57, 60, 65), ((0.0, 77, 1.0), (1.0, 81, 0.5), (1.5, 84, 0.5), (2.0, 86, 1.0))),
    (48, (55, 60, 64), ((0.0, 84, 1.5), (1.5, 81, 0.5), (2.0, 79, 1.0))),
    (46, (53, 58, 62), ((0.0, 82, 1.0), (1.0, 81, 0.5), (1.5, 79, 0.5), (2.0, 77, 1.0))),
    (48, (55, 58, 64), ((0.0, 79, 2.0), (2.0, 81, 1.0))),

    # Phrase B (bars 4-7): skipping higher into the glockenspiel sparkle, resolving to F.
    (41, (57, 60, 65), ((0.0, 81, 1.0), (1.0, 84, 0.5), (1.5, 86, 0.5), (2.0, 89, 1.0))),
    (46, (53, 58, 62), ((0.0, 86, 1.5), (1.5, 84, 0.5), (2.0, 82, 1.0))),
    (48, (55, 58, 64), ((0.0, 84, 1.0), (1.0, 82, 0.5), (1.5, 81, 0.5), (2.0, 79, 1.0))),
    (41, (57, 60, 65), ((0.0, 77, 2.0), (2.0, 84, 1.0))),

    # Phrase C (bars 8-11): joyful soaring bridge over Bb and C with brass fanfare.
    (46, (53, 58, 62), ((0.0, 86, 1.5), (1.5, 89, 0.5), (2.0, 86, 1.0))),
    (41, (57, 60, 65), ((0.0, 84, 1.5), (1.5, 86, 0.5), (2.0, 84, 1.0))),
    (43, (55, 58, 62), ((0.0, 82, 1.0), (1.0, 81, 0.5), (1.5, 79, 0.5), (2.0, 81, 1.0))),
    (48, (55, 58, 64), ((0.0, 84, 2.0), (2.0, 86, 1.0))),

    # Phrase D (bars 12-15): triumphant holiday reprise dancing right back into bar 0!
    (41, (57, 60, 65), ((0.0, 89, 1.0), (1.0, 86, 0.5), (1.5, 84, 0.5), (2.0, 81, 1.0))),
    (46, (53, 58, 62), ((0.0, 82, 1.0), (1.0, 86, 0.5), (1.5, 84, 0.5), (2.0, 82, 1.0))),
    (48, (55, 58, 64), ((0.0, 81, 1.0), (1.0, 79, 0.5), (1.5, 81, 0.5), (2.0, 84, 1.0))),
    (41, (57, 60, 65), ((0.0, 77, 2.0), (2.0, 79, 0.5), (2.5, 81, 0.5))),
]

# Festive brass counter-fanfare entering on the second half (bar, beat_off, midi, dur_beats).
FANFARE = [
    (8,  0.0, 70, 1.5), (8,  2.0, 74, 1.0),
    (9,  0.0, 72, 1.5), (9,  2.0, 77, 1.0),
    (10, 0.0, 70, 1.5), (10, 2.0, 67, 1.0),
    (11, 0.0, 72, 2.5),
    (12, 0.0, 77, 1.5), (12, 2.0, 72, 1.0),
    (13, 0.0, 74, 1.5), (13, 2.0, 70, 1.0),
    (14, 0.0, 72, 1.5), (14, 2.0, 76, 1.0),
    (15, 0.0, 77, 2.5),
]


def midi_hz(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def beat_pulse(frame):
    """Return a crisp [0, 1] bounce impulse synced to every waltz beat (10 frames/beat)."""
    beat_phase = (frame % 10) / 10.0
    is_downbeat = (frame % 30) < 10
    return (1.0 if is_downbeat else 0.72) * math.exp(-4.5 * beat_phase)


def _wrap_add(bus, start, stereo):
    """Add stereo samples modulo TOTAL so ringing tails cross the loop seam cleanly."""
    s = int(round(start)) % TOTAL
    n = len(stereo)
    first = min(TOTAL - s, n)
    bus[s:s + first] += stereo[:first]
    if first < n:
        bus[:n - first] += stereo[first:]


def _place(bus, start, wave, pan):
    pan = max(-0.88, min(0.88, float(pan)))
    gains = np.sqrt([(1.0 - pan) * 0.5, (1.0 + pan) * 0.5])
    _wrap_add(bus, start, wave[:, None] * gains[None, :])


def _calliope(midi, dur_s, rng):
    # Classic carousel calliope pipe: bright flute fundamental, warm 2nd/3rd harmonics,
    # gentle fairground vibrato, and a tiny chiffy air-attack at pipe onset.
    f = midi_hz(midi)
    n = max(1, int(RATE * (dur_s + 0.08)))
    t = np.arange(n) / RATE
    vib = 0.0045 * np.minimum(1.0, t / 0.14)
    ph = 2.0 * np.pi * f * t + (f * vib / 5.8) * np.sin(2.0 * np.pi * 5.8 * t)
    pipe = (
        1.00 * np.sin(ph)
        + 0.42 * np.sin(2.0 * ph)
        + 0.18 * np.sin(3.0 * ph)
        + 0.07 * np.sin(4.0 * ph)
    )
    chiff = np.convolve(rng.standard_normal(n), np.ones(8) / 8.0, mode="same") * np.exp(-95.0 * t)
    attack = 1.0 - np.exp(-95.0 * t)
    release = np.clip((dur_s + 0.08 - t) / 0.07, 0.0, 1.0) ** 1.3
    return (pipe + 0.14 * chiff) * attack * release


def _glockenspiel(midi, dur_s=1.25):
    # Sparkling holiday glockenspiel bar: bright fundamental + 2.756x metallic overtone.
    f = midi_hz(midi)
    t = np.arange(int(RATE * dur_s)) / RATE
    w = 2.0 * np.pi * f * t
    bar = (
        1.00 * np.sin(w) * np.exp(-3.2 * t)
        + 0.30 * np.sin(2.756 * w) * np.exp(-7.5 * t)
        + 0.10 * np.sin(5.40 * w) * np.exp(-15.0 * t)
    )
    env = (1.0 - np.exp(-420.0 * t)) * np.minimum(1.0, (dur_s - t) * 14.0)
    return bar * env


def _tuba_oom(midi, dur_s=0.38):
    # Bouncy brass tuba "oom" on beat 1 with warm brassy harmonic bloom.
    f = midi_hz(midi)
    t = np.arange(int(RATE * dur_s)) / RATE
    w = 2.0 * np.pi * f * t
    brass = (
        1.00 * np.sin(w)
        + 0.58 * np.sin(2.0 * w) * np.exp(-2.2 * t)
        + 0.28 * np.sin(3.0 * w) * np.exp(-4.5 * t)
        + 0.10 * np.sin(4.0 * w) * np.exp(-8.0 * t)
    )
    env = (1.0 - np.exp(-85.0 * t)) * np.exp(-3.6 * t) * np.minimum(1.0, (dur_s - t) * 22.0)
    return brass * env


def _accordion_pah(chord_midis, dur_s=0.26):
    # Crisp staccato fairground accordion / reed chord on beats 2 and 3 ("pah-pah").
    n = int(RATE * dur_s)
    t = np.arange(n) / RATE
    wave = np.zeros(n, dtype=np.float64)
    for m in chord_midis:
        f = midi_hz(m)
        w = 2.0 * np.pi * f * t
        # Slight musette detuning between twin reeds gives classic carousel cheer!
        w2 = 2.0 * np.pi * (f * 1.0028) * t
        wave += 0.55 * (np.sin(w) + np.sin(w2)) + 0.28 * np.sin(2.0 * w) + 0.12 * np.sin(3.0 * w)
    env = (1.0 - np.exp(-140.0 * t)) * np.exp(-5.8 * t) * np.minimum(1.0, (dur_s - t) * 24.0)
    return (wave / len(chord_midis)) * env


def _brass_horn(midi, dur_s):
    # Warm festive French horn / trumpet counter-fanfare in the second half.
    f = midi_hz(midi)
    n = max(1, int(RATE * (dur_s + 0.12)))
    t = np.arange(n) / RATE
    w = 2.0 * np.pi * f * t
    bloom = 1.0 - np.exp(-14.0 * t)
    horn = (
        1.00 * np.sin(w)
        + 0.55 * bloom * np.sin(2.0 * w)
        + 0.30 * bloom * np.sin(3.0 * w)
        + 0.14 * bloom * np.sin(4.0 * w)
    )
    env = (1.0 - np.exp(-42.0 * t)) * np.clip((dur_s + 0.12 - t) / 0.11, 0.0, 1.0) ** 1.3
    return horn * env


def _sleigh_bell(rng, dur_s=0.18):
    # Crisp cluster of high metallic sleigh-bell partials with bright shaken shimmer.
    n = int(RATE * dur_s)
    t = np.arange(n) / RATE
    shimmer = np.zeros(n, dtype=np.float64)
    for freq in (4420.0, 5360.0, 6290.0, 7610.0, 8820.0, 9950.0):
        shimmer += np.sin(2.0 * np.pi * freq * t + rng.uniform(0.0, 2.0 * np.pi))
    grain = 0.55 + 0.45 * np.abs(np.convolve(rng.standard_normal(n), np.ones(14) / 14.0, mode="same"))
    env = (1.0 - np.exp(-240.0 * t)) * np.exp(-19.0 * t)
    return (shimmer / 6.0) * grain * env


def _triangle(dur_s=0.65):
    # Sparkling orchestral triangle ding on bright phrase downbeats.
    t = np.arange(int(RATE * dur_s)) / RATE
    wave = (
        0.55 * np.sin(2.0 * np.pi * 5180.0 * t) * np.exp(-6.5 * t)
        + 0.40 * np.sin(2.0 * np.pi * 7620.0 * t) * np.exp(-9.0 * t)
        + 0.25 * np.sin(2.0 * np.pi * 10340.0 * t) * np.exp(-13.0 * t)
    )
    env = (1.0 - np.exp(-600.0 * t)) * np.minimum(1.0, (dur_s - t) * 16.0)
    return wave * env


def render():
    """Synthesize the 20-second 48 kHz 16-bit stereo PCM festive carousel soundtrack."""
    dry = np.zeros((TOTAL, 2), dtype=np.float64)
    wet = np.zeros((TOTAL, 2), dtype=np.float64)
    rng = np.random.default_rng(1224)

    bell_a = _sleigh_bell(rng, 0.18)
    bell_b = _sleigh_bell(rng, 0.13)
    tri = _triangle(0.65)

    for bar, (bass, chord, melody) in enumerate(WALTZ):
        bar_start = bar * BAR_SAMPLES

        # Classic oom-pah-pah waltz accompaniment: tuba on beat 1, accordion chords on 2 & 3.
        _place(dry, bar_start, 0.36 * _tuba_oom(bass, 0.40), -0.14)
        pah = _accordion_pah(chord, 0.26)
        _place(wet, bar_start + BEAT_SAMPLES, 0.24 * pah, -0.34)
        _place(wet, bar_start + 2 * BEAT_SAMPLES, 0.22 * pah, 0.34)

        # Upbeat sleigh bells sparkling on every waltz beat + lilting eighth-note pickup.
        _place(dry, bar_start, 0.13 * bell_a, 0.42)
        _place(dry, bar_start + BEAT_SAMPLES, 0.19 * bell_a, -0.42)
        _place(dry, bar_start + 2 * BEAT_SAMPLES, 0.16 * bell_a, 0.36)
        _place(dry, bar_start + 2 * BEAT_SAMPLES + BEAT_SAMPLES // 2, 0.08 * bell_b, -0.28)

        # Crisp festive triangle sparkle at the start of every 4-bar phrase.
        if bar % 4 == 0:
            _place(wet, bar_start, 0.14 * tri, 0.52 if (bar % 8 == 0) else -0.52)

        # Joyful calliope lead melody + bright glockenspiel sparkle!
        for off, midi, dur in melody:
            onset = bar_start + int(round(off * BEAT_SAMPLES))
            dur_s = dur * (BAR_SEC / 3.0)
            pan = 0.20 * math.sin(bar * 0.7 + off)
            _place(wet, onset, 0.28 * _calliope(midi, dur_s, rng), pan)
            _place(wet, onset, 0.17 * _glockenspiel(midi, 1.25), -pan * 1.1)

    # Festive brass counter-fanfare lifting the second half of the waltz.
    for bar, off, midi, dur in FANFARE:
        onset = bar * BAR_SAMPLES + int(round(off * BEAT_SAMPLES))
        dur_s = dur * (BAR_SEC / 3.0)
        _place(wet, onset, 0.20 * _brass_horn(midi, dur_s), -0.38 if (bar % 2 == 0) else 0.38)

    # Circular-buffer festive square reverb so tails wrap seamlessly across the 20s seam.
    mix = dry + wet
    mix += 0.20 * np.roll(wet[:, ::-1], int(RATE * 0.18), axis=0)
    mix += 0.10 * np.roll(wet, int(RATE * 0.33), axis=0)

    peak = np.max(np.abs(mix))
    if peak > 0:
        mix = mix / peak
    mix = np.tanh(mix * 1.14) / np.tanh(1.14)
    return np.round(25600.0 * mix).astype("<i2")
