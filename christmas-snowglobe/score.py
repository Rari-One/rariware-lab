"""The Christmas Snowglobe — original 12-bar festive holiday score in G major.

Synthesizes celesta, sleigh bells, pizzicato bass, warm strings, chapel chimes,
and a distant miniature train whistle at 48 kHz stereo using NumPy only.
"""
import math
import numpy as np

RATE = 48000
FPS = 24
FRAMES = 576                        # 24.0 s exact (12 bars x 48 frames/bar)
BAR_SEC = 2.0                       # 120 BPM in bright 4/4 with festive bounce
BARS = 12
BAR_SAMPLES = int(RATE * BAR_SEC)   # 96,000 stereo sample pairs per bar
BEAT_SAMPLES = BAR_SAMPLES // 4     # 24,000 samples per quarter note
TOTAL = BARS * BAR_SAMPLES          # 1,152,000 sample pairs = 4,608,000 bytes

# Original 12-bar holiday progression in G major:
# (bass_midi, chord_midis, melody_notes_of_(beat_offset, midi, dur_beats))
BARS_DATA = [
    # Phrase A (bars 0-3): twinkling village waking inside the snowglobe.
    (43, (55, 59, 62, 67), ((0.0, 79, 0.75), (0.75, 83, 0.25), (1.0, 86, 1.0), (2.0, 88, 1.0), (3.0, 86, 1.0))),
    (42, (54, 57, 62, 66), ((0.0, 83, 1.0),  (1.0, 81, 0.5),  (1.5, 79, 0.5), (2.0, 78, 1.5), (3.5, 81, 0.5))),
    (40, (52, 55, 59, 64), ((0.0, 79, 0.75), (0.75, 76, 0.25), (1.0, 79, 1.0), (2.0, 83, 1.0), (3.0, 81, 1.0))),
    (38, (50, 54, 57, 62), ((0.0, 78, 1.5),  (1.5, 79, 0.5),  (2.0, 81, 2.0))),

    # Phrase B (bars 4-7): warm chorus as the snow swirls and the chapel bells ring.
    (48, (55, 60, 64, 67), ((0.0, 84, 1.0),  (1.0, 83, 0.5),  (1.5, 81, 0.5), (2.0, 79, 1.0), (3.0, 84, 1.0))),
    (43, (55, 59, 62, 67), ((0.0, 86, 1.0),  (1.0, 83, 1.0),  (2.0, 79, 1.5), (3.5, 83, 0.5))),
    (45, (52, 57, 60, 64), ((0.0, 81, 0.75), (0.75, 84, 0.25), (1.0, 88, 1.0), (2.0, 86, 1.0), (3.0, 84, 1.0))),
    (38, (50, 54, 57, 60), ((0.0, 83, 1.0),  (1.0, 81, 1.0),  (2.0, 78, 2.0))),

    # Phrase C (bars 8-11): joyful reprise with high glockenspiel sparkles resolving home to G.
    (43, (55, 59, 62, 67), ((0.0, 86, 0.75), (0.75, 88, 0.25), (1.0, 91, 1.0), (2.0, 88, 1.0), (3.0, 86, 1.0))),
    (48, (55, 60, 64, 67), ((0.0, 84, 1.0),  (1.0, 86, 0.5),  (1.5, 84, 0.5), (2.0, 83, 1.0), (3.0, 79, 1.0))),
    (45, (54, 57, 60, 62), ((0.0, 81, 1.0),  (1.0, 83, 0.5),  (1.5, 81, 0.5), (2.0, 78, 1.0), (3.0, 81, 1.0))),
    (43, (55, 59, 62, 67), ((0.0, 79, 2.5),  (2.5, 83, 0.5),  (3.0, 86, 1.0))),
]

# Village chapel chime hits on the chorus and joyful finale (bar, midi, amplitude).
CHAPEL_CHIMES = [
    (4, 60, 0.85),
    (5, 67, 0.80),
    (8, 67, 0.95),
    (11, 67, 1.00),
]


def midi_hz(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def melody_pulse(frame):
    """Return a [0, 1] sparkle impulse synchronized to every celesta melody attack."""
    t = frame / FPS
    bar = int(t // BAR_SEC) % BARS
    bar_t = t % BAR_SEC
    best = 0.0
    for off, midi, _ in BARS_DATA[bar][2]:
        dt = bar_t - off * 0.5
        if 0.0 <= dt < 0.8:
            val = math.exp(-4.2 * dt)
            if val > best:
                best = val
    return best


def _wrap_add(bus, start, stereo):
    """Add stereo samples modulo TOTAL so ringing tails cross the loop seam smoothly."""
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


def _celesta(midi, dur_s=2.1):
    # Modal synthesis of a celesta / glockenspiel bar: bright octave and 2.756x overtone.
    f = midi_hz(midi)
    t = np.arange(int(RATE * dur_s)) / RATE
    w = 2.0 * np.pi * f * t
    tone = (
        1.00 * np.sin(w) * np.exp(-2.1 * t)
        + 0.34 * np.sin(2.00 * w) * np.exp(-4.4 * t)
        + 0.16 * np.sin(2.756 * w) * np.exp(-8.0 * t)
        + 0.07 * np.sin(5.40 * w) * np.exp(-16.0 * t)
    )
    env = (1.0 - np.exp(-360.0 * t)) * np.minimum(1.0, (dur_s - t) * 12.0)
    return tone * env


def _pizzicato(midi, dur_s=0.75):
    # Warm plucked upright bass / cello pizzicato with quick harmonic roll-off.
    f = midi_hz(midi)
    t = np.arange(int(RATE * dur_s)) / RATE
    w = 2.0 * np.pi * f * t
    tone = (
        1.00 * np.sin(w) * np.exp(-3.8 * t)
        + 0.48 * np.sin(2.0 * w) * np.exp(-6.5 * t)
        + 0.18 * np.sin(3.0 * w) * np.exp(-11.0 * t)
    )
    env = (1.0 - np.exp(-260.0 * t)) * np.minimum(1.0, (dur_s - t) * 18.0)
    return tone * env


def _string_pad(chord_midis, dur_s=2.35):
    # Cozy detuned stereo string ensemble swelling softly behind the melody.
    n = int(RATE * dur_s)
    t = np.arange(n) / RATE
    swell = np.sin(np.pi * np.arange(n) / n) ** 0.85
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    for idx, m in enumerate(chord_midis):
        f = midi_hz(m)
        det = 1.0014 if (idx % 2 == 0) else 0.9986
        vib = 0.0020 * np.sin(2.0 * np.pi * 4.8 * t + idx)
        pl = 2.0 * np.pi * f * (t + vib / (2.0 * np.pi * 4.8))
        pr = 2.0 * np.pi * (f * det) * (t - vib / (2.0 * np.pi * 4.8))
        left += 0.24 * (np.sin(pl) + 0.28 * np.sin(2.0 * pl) + 0.08 * np.sin(3.0 * pl))
        right += 0.24 * (np.sin(pr) + 0.28 * np.sin(2.0 * pr) + 0.08 * np.sin(3.0 * pr))
    return np.column_stack((left * swell, right * swell))


def _sleigh_bell(rng, dur_s=0.22):
    # Sleigh bells: a cluster of inharmonic high metallic partials modulated by shaken grain.
    n = int(RATE * dur_s)
    t = np.arange(n) / RATE
    shimmer = np.zeros(n, dtype=np.float64)
    for freq in (4280.0, 5190.0, 6130.0, 7420.0, 8640.0, 9780.0):
        ph = rng.uniform(0.0, 2.0 * np.pi)
        shimmer += np.sin(2.0 * np.pi * freq * t + ph)
    grain = 0.55 + 0.45 * np.abs(np.convolve(rng.standard_normal(n), np.ones(16) / 16.0, mode="same"))
    env = (1.0 - np.exp(-190.0 * t)) * np.exp(-17.0 * t)
    return shimmer * grain * env / 6.0


def _chapel_chime(midi, dur_s=4.5):
    # Warm village chapel bell ringing from the right side of the snowglobe.
    f = midi_hz(midi)
    t = np.arange(int(RATE * dur_s)) / RATE
    wave = np.zeros_like(t)
    for ratio, amp, dec in ((0.5, 0.42, 0.65), (1.0, 1.00, 0.95), (1.5, 0.30, 1.8), (2.0, 0.45, 2.3), (2.76, 0.16, 4.2)):
        wave += amp * np.sin(2.0 * np.pi * (f * ratio) * t) * np.exp(-dec * t)
    env = (1.0 - np.exp(-320.0 * t)) * np.minimum(1.0, (dur_s - t) * 4.0)
    return wave * env


def _train_whistle(dur_s=0.68):
    # Cozy wooden toy-train whistle (soft two-note major third D5 + F#5 with gentle breath).
    n = int(RATE * dur_s)
    t = np.arange(n) / RATE
    env = (1.0 - np.exp(-26.0 * t)) * np.clip((dur_s - t) / 0.18, 0.0, 1.0) ** 1.4
    f1, f2 = midi_hz(74), midi_hz(78)
    w1, w2 = 2.0 * np.pi * f1 * t, 2.0 * np.pi * f2 * t
    return (0.60 * np.sin(w1) + 0.14 * np.sin(3.0 * w1) + 0.48 * np.sin(w2) + 0.10 * np.sin(3.0 * w2)) * env


def render():
    """Synthesize the 24-second 48 kHz 16-bit stereo PCM festive soundtrack."""
    dry = np.zeros((TOTAL, 2), dtype=np.float64)
    wet = np.zeros((TOTAL, 2), dtype=np.float64)
    rng = np.random.default_rng(1225)

    jingle_a = _sleigh_bell(rng, 0.22)
    jingle_b = _sleigh_bell(rng, 0.16)
    whistle = _train_whistle(0.68)

    # Cozy steam-train chug pulse following the circling locomotive around the tree.
    t_chug = np.arange(int(RATE * 0.09)) / RATE
    chug_wave = np.convolve(rng.standard_normal(len(t_chug)), np.ones(20) / 20.0, mode="same") * np.exp(-38.0 * t_chug)

    for bar, (bass, chord, melody) in enumerate(BARS_DATA):
        bar_start = bar * BAR_SAMPLES

        # Warm holiday string pad swelling under each measure.
        _wrap_add(wet, bar_start, 0.26 * _string_pad(chord, 2.35))

        # Bouncy pizzicato bass on beats 1 and 3 (walking fifth on beat 3).
        _place(dry, bar_start, 0.34 * _pizzicato(bass, 0.85), -0.18)
        _place(dry, bar_start + 2 * BEAT_SAMPLES, 0.28 * _pizzicato(bass + 7, 0.72), -0.12)

        # Gentle harp/celesta chord accompaniment on the upbeats.
        for step in range(4):
            note = chord[step % len(chord)]
            _place(wet, bar_start + step * BEAT_SAMPLES + BEAT_SAMPLES // 2,
                   0.11 * _celesta(note + 12, 1.4), -0.35 + 0.24 * step)

        # Playful sleigh bells bouncing on every quarter note and sparkling on the offbeat.
        train_pan = 0.55 * math.sin(2.0 * math.pi * (bar / 6.0))
        for b in range(4):
            amp = 0.17 if (b % 2 == 1) else 0.11
            _place(dry, bar_start + b * BEAT_SAMPLES, amp * jingle_a, train_pan * 0.7)
            _place(dry, bar_start + b * BEAT_SAMPLES + BEAT_SAMPLES // 2, 0.075 * jingle_b, -train_pan * 0.5)
            # Soft miniature steam-train chug tracking the locomotive's stereo position.
            _place(dry, bar_start + b * BEAT_SAMPLES, 0.065 * chug_wave, train_pan)

        # Sparkling celesta / glockenspiel festive melody!
        for off, midi, dur in melody:
            onset = bar_start + int(round(off * BEAT_SAMPLES))
            pan = 0.22 * math.sin(bar * 0.8 + off)
            _place(wet, onset, 0.30 * _celesta(midi, 2.2), pan)
            # Double the joyful chorus & finale an octave brighter on quiet glockenspiel.
            if bar >= 4:
                _place(wet, onset + 220, 0.09 * _celesta(midi + 12, 1.5), -pan * 1.2)

    # Village chapel chimes ringing from the right spire on key festive downbeats.
    for bar, midi, amp in CHAPEL_CHIMES:
        _place(wet, bar * BAR_SAMPLES, 0.24 * amp * _chapel_chime(midi, 4.6), 0.48)

    # Sweet two-note toy-train whistle as the locomotive rounds the front of the snowglobe.
    _place(wet, int(RATE * 5.25), 0.12 * whistle, -0.32)
    _place(wet, int(RATE * 5.95), 0.09 * whistle, -0.18)
    _place(wet, int(RATE * 17.25), 0.11 * whistle, 0.28)

    # Circular-buffer stereo hall reverb so ringing bells wrap cleanly across the 24s seam.
    mix = dry + wet
    mix += 0.22 * np.roll(wet[:, ::-1], int(RATE * 0.21), axis=0)
    mix += 0.12 * np.roll(wet, int(RATE * 0.38), axis=0)

    peak = np.max(np.abs(mix))
    if peak > 0:
        mix = mix / peak
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)
    return np.round(25600.0 * mix).astype("<i2")
