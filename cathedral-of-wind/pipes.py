"""Cathedral of Wind — multi-rank additive pipe-organ synthesizer and stereo stone reverb.

Synthesizes six authentic organ stops (Bourdon 16', Gedackt 8', Principal 8',
Octave 4', Mixture III, and Trumpet 8' reed) with chiffy pipe-speech transients,
natural per-pipe tuning offsets, and a circular-buffer cathedral acoustic tail.
"""
import math
import numpy as np

from score import EVENTS, RATE, TOTAL, midi_hz, registration_at

# Harmonic recipes for each organ stop: tuple of (harmonic_multiple, amplitude).
# Stopped wood pipes favor odd harmonics; open tin principals are balanced; reeds blaze high.
STOP_RECIPES = {
    "bourdon16": ((0.5, 1.00), (1.0, 0.34), (1.5, 0.24), (2.0, 0.08)),
    "gedackt8":  ((1.0, 1.00), (2.0, 0.14), (3.0, 0.32), (5.0, 0.11)),
    "principal": ((1.0, 1.00), (2.0, 0.56), (3.0, 0.34), (4.0, 0.20), (5.0, 0.10)),
    "octave4":   ((2.0, 0.72), (4.0, 0.36), (6.0, 0.18), (8.0, 0.08)),
    "mixture":   ((4.0, 0.34), (6.0, 0.24), (8.0, 0.16)),
    "trumpet8":  ((1.0, 0.90), (2.0, 0.78), (3.0, 0.64), (4.0, 0.52),
                  (5.0, 0.38), (6.0, 0.26), (7.0, 0.16), (8.0, 0.10)),
}


def _wrap_add(bus, start, stereo):
    """Add a stereo slice modulo TOTAL so cathedral reverb tails cross the seam cleanly."""
    s = int(round(start)) % TOTAL
    n = len(stereo)
    first = min(TOTAL - s, n)
    bus[s:s + first] += stereo[:first]
    if first < n:
        bus[:n - first] += stereo[first:]


def _place(bus, start, wave, pan):
    pan = max(-0.85, min(0.85, float(pan)))
    gains = np.sqrt([(1.0 - pan) * 0.5, (1.0 + pan) * 0.5])
    _wrap_add(bus, start, wave[:, None] * gains[None, :])


def _pipe_note(midi, dur_s, stops, is_pedal, rng):
    """Synthesize one multi-rank organ pipe event with natural speech chiff and wind steadiness."""
    release_s = 0.24 if is_pedal else 0.16
    n = max(1, int(RATE * (dur_s + release_s)))
    t = np.arange(n) / RATE
    f0 = midi_hz(midi)

    # Gentle organic wind-chest breathing (~0.15% pitch warmth) so pipes feel alive.
    wind_vib = 0.0014 * np.sin(2.0 * np.pi * (4.1 + (midi % 5) * 0.2) * t)
    base_phase = 2.0 * np.pi * f0 * (t + wind_vib / (2.0 * np.pi * 4.5))

    wave = np.zeros(n, dtype=np.float64)
    nyquist_cap = RATE * 0.42

    for stop_name, gain in stops:
        if gain <= 0.0:
            continue
        # Slight per-rank tuning offset (+/- 1.5 cents) gives authentic pipe-chest chorus.
        detune = 1.0 + rng.uniform(-0.0009, 0.0009)
        for mult, amp in STOP_RECIPES[stop_name]:
            freq = f0 * mult * detune
            if freq > nyquist_cap:
                continue
            ph0 = rng.uniform(0.0, 2.0 * np.pi)
            # Higher partials speak slightly faster than the fundamental ("chiff" bloom).
            p_att = 1.0 - np.exp(-(26.0 + 18.0 * mult) * t)
            wave += gain * amp * p_att * np.sin(base_phase * mult * detune + ph0)

    # Subtle pipe-mouth air chiff at the very beginning of each note.
    chiff_len = min(n, int(RATE * 0.055))
    chiff_t = t[:chiff_len]
    chiff_noise = np.convolve(rng.standard_normal(chiff_len), np.ones(10) / 10.0, mode="same")
    chiff_env = (1.0 - np.exp(-320.0 * chiff_t)) * np.exp(-68.0 * chiff_t)
    wave[:chiff_len] += (0.045 if is_pedal else 0.085) * chiff_noise * chiff_env

    # Smooth pneumatic key attack and gentle pallet release.
    att_rate = 22.0 if is_pedal else 48.0
    attack = 1.0 - np.exp(-att_rate * t)
    rel_env = np.clip((dur_s + release_s - t) / release_s, 0.0, 1.0) ** 1.35
    return wave * attack * rel_env


def _bellows_breath(rng):
    """Quiet warm rush of cellar wind waking the organ in Chapter I and fading out at V."""
    t = np.arange(int(RATE * 10.0)) / RATE
    noise = rng.standard_normal(len(t))
    low = np.convolve(noise, np.ones(72) / 72.0, mode="same")
    swell = np.sin(np.pi * t / 10.0) ** 1.4
    return 0.08 * low * swell


def render():
    """Synthesize the 60-second 48 kHz 16-bit stereo cathedral organ soundtrack."""
    dry = np.zeros((TOTAL, 2), dtype=np.float64)
    rng = np.random.default_rng(1685)

    # Gentle cellar wind breath waking the bellows at the start of Chapter I.
    breath = _bellows_breath(rng)
    _place(dry, 0, breath, -0.22)
    _place(dry, int(RATE * 1.4), 0.75 * breath, 0.24)

    # Stereo pipe-chest placement: outer C/C# towers spread voices gracefully left & right.
    voice_pans = (0.14, -0.28, 0.26, -0.04)

    for v_idx, start_s, dur_s, midi, bar_idx in EVENTS:
        reg = registration_at(start_s + 0.05)
        is_pedal = (v_idx == 3)
        if is_pedal:
            # Pedal couples Bourdon 16', Gedackt 8', and adds Principal/Trumpet weight in Tutti.
            stops = (
                ("bourdon16", 0.56 * reg[0]),
                ("gedackt8",  0.34 * reg[1]),
                ("principal", 0.28 * reg[2]),
                ("trumpet8",  0.22 * reg[5]),
            )
        else:
            # Manual voices build from solo Gedackt -> Principal + Octave -> Mixture -> Full Trumpet!
            lead_boost = 1.15 if v_idx == 0 else 0.88
            stops = (
                ("gedackt8",  0.42 * reg[1] * lead_boost),
                ("principal", 0.36 * reg[2] * lead_boost),
                ("octave4",   0.22 * reg[3] * lead_boost),
                ("mixture",   0.16 * reg[4] * (1.2 if v_idx == 0 else 0.75)),
                ("trumpet8",  0.32 * reg[5] * (1.25 if v_idx == 0 else 0.65)),
            )

        wave = _pipe_note(midi, dur_s, stops, is_pedal, rng)
        # Alternate adjacent pipes slightly left/right like a real C-side / C#-side windchest.
        pipe_pan = voice_pans[v_idx] + (0.16 if (midi % 2 == 0) else -0.16)
        _place(dry, int(round(start_s * RATE)), 0.16 * wave, pipe_pan)

    # Lush multi-tap cathedral stone reverberation wrapped seamlessly modulo TOTAL.
    # Eight prime-spaced reflections build a realistic 2.4-second stone nave decay!
    wet = np.zeros_like(dry)
    taps = (
        (0.053, 0.28, True),
        (0.119, 0.24, False),
        (0.211, 0.20, True),
        (0.347, 0.17, False),
        (0.541, 0.14, True),
        (0.809, 0.11, False),
        (1.187, 0.08, True),
        (1.693, 0.055, False),
    )
    for delay_s, gain, swap in taps:
        shift = int(round(delay_s * RATE))
        src = dry[:, ::-1] if swap else dry
        wet += gain * np.roll(src, shift, axis=0)

    # Soften the stone reverb tail gently (warm stone absorbs ultra-high frequencies).
    kernel = np.ones(5) / 5.0
    wet[:, 0] = np.convolve(wet[:, 0], kernel, mode="same")
    wet[:, 1] = np.convolve(wet[:, 1], kernel, mode="same")

    mix = 0.72 * dry + 0.68 * wet
    peak = np.max(np.abs(mix))
    if peak > 0:
        mix = mix / peak
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)
    return np.round(25600.0 * mix).astype("<i2")
