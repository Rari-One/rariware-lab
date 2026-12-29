"""Cinematic 6-act orchestral synthesizer for Worldseed (48 kHz stereo, 60.0 s seamless loop).

    python sound.py                  # writes worldseed.wav
    python sound.py --seed 42        # render a different seeded constellation
    python sound.py --out custom.wav # write to a chosen path

Requires NumPy (tested with numpy==2.5.5). Synthesizes:
  - Felt sub-bass heartbeat synced to the climbing trunk sap pulses
  - Driving 8th-note harp/celesta ostinato (Acts II-IV) & weeping harp teardrops (Act V)
  - Pitched orchestral frame drums, muted rim pulses, and timpani crescendo roll
  - Bowed string section & Gaussian vowel-formant cosmic choir ("oo" -> "oh" -> "ah")
  - Singing French horn + octave violin + glockenspiel main motif
  - Expressive warm solo cello elegy during Act V's Golden Withering
  - Two distinct dramatic climaxes: the 34.50 s Cosmic Bloom supernova drop (after a
    0.45 s breath hush) and the 51.00 s Final Rebirth Pulse that births the new seed
  - Circular 4-line Hadamard feedback delay network (FDN) hall reverb
"""
import argparse
import math
import wave
from pathlib import Path

import numpy as np

import score

SR = score.SAMPLE_RATE
N = int(round(score.LOOP * SR))   # 2,880,000 stereo pairs = 60.0 s

# Vocal formant centers (Hz), bandwidths (Hz) and gains for the cosmic choir.
FORMANTS = {
    "oo": ((320.0, 75.0, 1.00), (800.0, 110.0, 0.42), (2350.0, 180.0, 0.14)),
    "oh": ((460.0, 85.0, 1.00), (920.0, 120.0, 0.52), (2500.0, 190.0, 0.18)),
    "ah": ((680.0, 100.0, 1.00), (1180.0, 140.0, 0.62), (2650.0, 210.0, 0.24)),
}


def wrap_add_mono(left, right, start_sec, sig, gain=1.0, pan=0.0):
    """Mix a mono NumPy signal into stereo buffers with equal-power panning & wrap-around."""
    angle = (pan + 1.0) * (math.pi * 0.25)
    gl = gain * math.cos(angle)
    gr = gain * math.sin(angle)
    idx = int(round(start_sec * SR)) % N
    m = len(sig)
    if idx + m <= N:
        left[idx:idx + m] += sig * gl
        right[idx:idx + m] += sig * gr
    else:
        first = N - idx
        left[idx:] += sig[:first] * gl
        right[idx:] += sig[:first] * gr
        rem = m - first
        left[:rem] += sig[first:] * gl
        right[:rem] += sig[first:] * gr


def wrap_add_stereo(left, right, start_sec, sig_l, sig_r, gain=1.0):
    """Mix stereo NumPy signals into the loop buffer with circular wrap-around."""
    idx = int(round(start_sec * SR)) % N
    m = len(sig_l)
    if idx + m <= N:
        left[idx:idx + m] += sig_l * gain
        right[idx:idx + m] += sig_r * gain
    else:
        first = N - idx
        left[idx:] += sig_l[:first] * gain
        right[idx:] += sig_r[:first] * gain
        rem = m - first
        left[:rem] += sig_l[first:] * gain
        right[:rem] += sig_r[first:] * gain


def raised_cosine_env(count, att_sec, rel_sec):
    """Smooth click-free raised-cosine attack/sustain/release envelope."""
    env = np.ones(count, dtype=np.float64)
    att = min(count // 2, max(1, int(att_sec * SR)))
    rel = min(count // 2, max(1, int(rel_sec * SR)))
    env[:att] = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, att))
    env[-rel:] = 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, rel))
    return env


def synth_heartbeat(strength):
    """Warm felt-mallet heartbeat thump (pure damped pitch drop, zero buzz)."""
    count = int(0.34 * SR)
    t = np.arange(count, dtype=np.float64) / SR
    f = 74.0 * np.exp(-t * 15.0) + 45.0
    ph = np.cumsum(math.tau * f / SR)
    env = (1.0 - np.exp(-t * 110.0)) * np.exp(-t * 13.0)
    return (0.74 * np.sin(ph) + 0.34 * np.sin(2.0 * ph)) * env * (0.145 * strength)


def synth_frame_drum(root_freq, velocity, accent=False):
    """Pitched orchestral frame drum / taiko pulse tuned to the active chord root."""
    count = int(0.45 * SR)
    t = np.arange(count, dtype=np.float64) / SR
    f0 = max(55.0, min(115.0, root_freq))
    f = f0 * (1.0 + (0.65 if accent else 0.42) * np.exp(-t * 24.0))
    ph = np.cumsum(math.tau * f / SR)
    env = (1.0 - np.exp(-t * 220.0)) * np.exp(-t * (9.0 if accent else 13.0))
    body = 0.78 * np.sin(ph) + 0.34 * np.sin(2.0 * ph) + 0.16 * np.sin(1.59 * ph) * np.exp(-t * 22.0)
    return body * env * (0.155 * velocity)


def synth_rim_pulse(velocity):
    """Crisp muted wood-rim pulse (pure short resonant sine pair, zero harsh static)."""
    count = int(0.045 * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = np.exp(-t / 0.008) * np.minimum(1.0, t / 0.001)
    return (0.75 * np.sin(math.tau * 760.0 * t) + 0.35 * np.sin(math.tau * 1420.0 * t)) * env * (0.055 * velocity)


def synth_bass_bar(freq, dur, intensity):
    """Warm cello-register bass note with gentle 2nd/3rd harmonics for phone speakers."""
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = raised_cosine_env(count, 0.30, 0.42)
    ph_l = math.tau * freq * 0.9995 * t
    ph_r = math.tau * freq * 1.0005 * t + 0.4
    b_l = np.sin(ph_l) + 0.34 * np.sin(2.0 * ph_l) + 0.08 * np.sin(3.0 * ph_l)
    b_r = np.sin(ph_r) + 0.34 * np.sin(2.0 * ph_r) + 0.08 * np.sin(3.0 * ph_r)
    scale = 0.098 * intensity * env
    return b_l * scale, b_r * scale


def synth_string_voice(freq, dur, brightness, gain):
    """Detuned bowed-string section built from band-limited rolled-off harmonics."""
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = raised_cosine_env(count, 0.65, 0.75)
    vib = 0.0028 * np.sin(math.tau * 4.6 * t + 0.5)
    sig_l = np.zeros(count, dtype=np.float64)
    sig_r = np.zeros(count, dtype=np.float64)
    max_h = min(9, int(8500.0 / max(1.0, freq)))
    for k in range(1, max_h + 1):
        rolloff = 1.0 / (k ** (1.45 - 0.38 * brightness))
        ph_l = math.tau * (freq * 0.9982 * k) * (t + vib / (math.tau * 4.6)) + k * 0.7
        ph_r = math.tau * (freq * 1.0018 * k) * (t - vib / (math.tau * 4.6)) + k * 1.9
        sig_l += rolloff * np.sin(ph_l)
        sig_r += rolloff * np.sin(ph_r)
    norm = gain / max(1.0, float(np.max(np.abs(sig_l))))
    return sig_l * env * norm, sig_r * env * norm


def synth_choir_voice(freq, dur, vowel, gain):
    """Additive vocal choir voice shaped by Gaussian vowel-formant resonances."""
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = raised_cosine_env(count, 0.75, 0.85)
    formants = FORMANTS[vowel]
    vib_phase = 0.0042 * np.sin(math.tau * 5.1 * t) / (math.tau * 5.1)

    sig_l = np.zeros(count, dtype=np.float64)
    sig_r = np.zeros(count, dtype=np.float64)
    max_h = min(14, int(4200.0 / max(1.0, freq)))
    for k in range(1, max_h + 1):
        fk = freq * k
        amp = 0.0
        for fc, bw, fg in formants:
            amp += fg * math.exp(-0.5 * ((fk - fc) / bw) ** 2)
        if amp < 0.015:
            continue
        ph_l = math.tau * (fk * 0.9978) * (t + vib_phase) + k * 0.9
        ph_r = math.tau * (fk * 1.0022) * (t - vib_phase) + k * 2.1
        sig_l += amp * np.sin(ph_l)
        sig_r += amp * np.sin(ph_r)

    peak = max(1e-6, float(np.max(np.abs(sig_l))))
    scale = (gain / peak) * env
    return sig_l * scale, sig_r * scale


def synth_horn_lead(freq, dur, velocity, octave_double=False):
    """Singing French horn + octave violin + glockenspiel shimmer for the main motif."""
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = raised_cosine_env(count, 0.14, 0.34)
    vib_ramp = np.clip((t - 0.22) / 0.45, 0.0, 1.0)
    vib_ramp = vib_ramp * vib_ramp * (3.0 - 2.0 * vib_ramp)
    inst_ph = math.tau * freq * t + (0.005 * freq * vib_ramp / 5.0) * np.sin(math.tau * 5.0 * t)

    swell = np.sin(np.linspace(0.0, math.pi, count)) ** 0.65
    horn = (
        1.00 * np.sin(inst_ph)
        + (0.42 + 0.20 * velocity * swell) * np.sin(2.0 * inst_ph)
        + (0.16 + 0.14 * velocity * swell) * np.sin(3.0 * inst_ph)
        + (0.05 + 0.08 * velocity * swell) * np.sin(4.0 * inst_ph)
    )
    out = horn * env * (0.095 * velocity)

    if octave_double:
        hi_ph = 2.0 * inst_ph if freq < 950.0 else inst_ph
        hi_str = (0.65 * np.sin(hi_ph) + 0.28 * np.sin(2.0 * hi_ph) + 0.10 * np.sin(3.0 * hi_ph))
        glock_f = min(3520.0, freq * 2.0)
        glock = np.sin(math.tau * glock_f * t) * np.exp(-t / 0.28) * np.minimum(1.0, t / 0.003)
        out += hi_str * env * (0.042 * velocity) + glock * (0.036 * velocity)
    return out


def synth_solo_cello(freq, dur, velocity):
    """Intimate resonant solo cello voice with wooden body warmth for Act V's Withering."""
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = raised_cosine_env(count, 0.24, 0.42)
    vib_ramp = np.clip((t - 0.28) / 0.50, 0.0, 1.0)
    vib_ramp = vib_ramp * vib_ramp * (3.0 - 2.0 * vib_ramp)
    inst_ph = math.tau * freq * t + (0.0062 * freq * vib_ramp / 4.8) * np.sin(math.tau * 4.8 * t)

    # Cello body resonance peaks around ~260 Hz (wood) and ~520 Hz (bridge).
    body = np.zeros(count, dtype=np.float64)
    for k in range(1, 8):
        fk = freq * k
        res = 1.0 + 0.55 * math.exp(-0.5 * ((fk - 270.0) / 110.0) ** 2) + 0.40 * math.exp(-0.5 * ((fk - 560.0) / 180.0) ** 2)
        amp = res / (k ** 1.28)
        body += amp * np.sin(k * inst_ph + 0.25 * k)
    peak = max(1e-6, float(np.max(np.abs(body))))
    return (body / peak) * env * (0.125 * velocity)


def synth_ostinato_note(freq, velocity, sparkle=False):
    """Crisp harp/celesta ostinato pluck driving Acts II-IV (and teardrops in Act V)."""
    dur = 0.90
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    att = np.minimum(1.0, t / 0.003)
    mod_idx = 0.88 * np.exp(-t / 0.065)
    body = np.sin(math.tau * freq * t + mod_idx * np.sin(math.tau * freq * 2.0 * t)) * np.exp(-t / 0.25)
    if sparkle:
        bell_f = min(4200.0, freq * 2.0)
        body += 0.34 * np.sin(math.tau * bell_f * t) * np.exp(-t / 0.19)
    tail = int(0.025 * SR)
    body[-tail:] *= np.linspace(1.0, 0.0, tail)
    return body * att * (0.088 * velocity)


def synth_spark_harp(freq, velocity, kind):
    """FM-brightened crystalline harp/celesta bloom synchronized to visual events."""
    dur = 1.55 if kind in ("star", "ember", "comet") else 1.25
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    att = np.minimum(1.0, t / 0.004)
    mod_ratio = 2.0 if kind in ("seed", "blossom", "ember") else 3.0
    mod_idx = (1.20 if kind == "star" else 0.75) * np.exp(-t / 0.10)
    carrier = np.sin(math.tau * freq * t + mod_idx * np.sin(math.tau * freq * mod_ratio * t))
    shimmer = 0.18 * np.sin(math.tau * freq * 2.0 * t) * np.exp(-t / 0.26)
    sig = (carrier * np.exp(-t / 0.42) + shimmer) * att * velocity
    tail = int(0.035 * SR)
    sig[-tail:] *= np.linspace(1.0, 0.0, tail)
    return sig


def add_percussion_and_heartbeat(left, right):
    """Add felt heartbeats, pitched frame-drum groove, and climax timpani roll."""
    # 1. Felt heartbeats in Act I, fading Act V, and returning Act VI.
    for t_hb, strength in score.heartbeats():
        if t_hb < 9.0 or t_hb >= score.WITHER_START:
            wrap_add_mono(left, right, t_hb, synth_heartbeat(strength), gain=1.0, pan=0.0)

    # 2. Orchestral frame-drum & muted rim pulse driving Acts II-IV (bars 4..14).
    for bar in range(3, 14):
        _, bass_midi, _, _, act = score.CHORDS[bar]
        root_f = score.hz(bass_midi)
        t0 = bar * score.BAR_SEC
        intensity = (0.0, 0.58, 0.82, 1.00, 0.0, 0.0)[act]
        # Ease off slightly on the last bar of Act IV (bar 14) to flow into Act V's elegy.
        if bar == 13:
            intensity *= 0.72

        hits = [
            (0.00, True,  1.00,  0.00),
            (1.125, False, 0.55, -0.18),
            (1.50, True,  0.84,  0.00),
            (2.625, False, 0.60,  0.18),
        ]
        for off, acc, vel, pan in hits:
            t_hit = t0 + off
            if score.BREATH_START - 0.05 <= t_hit < score.BLOOM_TIME - 0.02:
                continue
            wrap_add_mono(left, right, t_hit, synth_frame_drum(root_f, vel * intensity, acc), gain=0.88, pan=pan)

        for beat in (1, 3):
            t_rim = t0 + beat * score.BEAT_SEC
            if score.BREATH_START - 0.05 <= t_rim < score.BLOOM_TIME - 0.02:
                continue
            wrap_add_mono(left, right, t_rim, synth_rim_pulse(intensity), gain=0.90, pan=0.22 if beat == 1 else -0.22)

    # 3. Crescendo timpani roll (32.25 s -> 34.02 s) leading into the 34.05 s breath!
    roll_root = score.hz(43)  # G2
    for step in range(14):
        t_roll = 32.25 + step * 0.125
        u = step / 13.0
        vel = 0.28 + 0.72 * (u ** 1.4)
        pan = -0.20 if (step % 2 == 0) else 0.20
        wrap_add_mono(left, right, t_roll, synth_frame_drum(roll_root, vel, accent=(step == 13)), gain=0.82, pan=pan)


def add_bloom_and_rebirth_pulses(left, right):
    """Shape the two dramatic poles: the 34.50 s Cosmic Bloom and 51.00 s Final Rebirth Pulse."""
    # --- CLIMAX 1: 34.05 s breath hush -> 34.50 s Cosmic Bloom drop ---
    i0 = int(score.BREATH_START * SR)
    i1 = int((score.BLOOM_TIME - 0.02) * SR)
    fade = int(0.10 * SR)
    duck = np.ones(i1 - i0, dtype=np.float64) * 0.14
    duck[:fade] = np.linspace(1.0, 0.14, fade)
    duck[-fade:] = np.linspace(0.14, 1.0, fade)
    left[i0:i1] *= duck
    right[i0:i1] *= duck

    # Radiant golden harmonic bloom chord at 34.50 s.
    dur = 4.5
    count = int(dur * SR)
    t = np.arange(count, dtype=np.float64) / SR
    env = np.minimum(1.0, t / 0.06) * np.exp(-t / 2.05)
    chord = [score.hz(m) for m in (50, 62, 66, 69, 74, 78, 86)]
    sl = np.zeros(count, dtype=np.float64)
    sr = np.zeros(count, dtype=np.float64)
    for idx, f in enumerate(chord):
        w = 0.026 / (1.0 + 0.10 * idx)
        sl += w * np.sin(math.tau * f * 0.9986 * t + idx)
        sr += w * np.sin(math.tau * f * 1.0014 * t + idx * 1.6)
    wrap_add_stereo(left, right, score.BLOOM_TIME, sl * env, sr * env)

    # Monumental sub-orbital impact boom right at 34.50 s.
    boom_n = int(1.9 * SR)
    tb = np.arange(boom_n, dtype=np.float64) / SR
    f_drop = 104.0 * np.exp(-tb * 2.4) + 46.0
    ph = np.cumsum(math.tau * f_drop / SR)
    b_env = (1.0 - np.exp(-tb * 48.0)) * np.exp(-tb * 1.85)
    boom = (0.76 * np.sin(ph) + 0.36 * np.sin(2.0 * ph) + 0.12 * np.sin(3.0 * ph)) * b_env
    wrap_add_mono(left, right, score.BLOOM_TIME, boom, gain=0.22, pan=0.0)

    # Sparkling celestial glockenspiel cascade as the crown tips burst into star-blossoms.
    burst = [86, 81, 78, 86, 90, 93, 98]
    for i, midi in enumerate(burst):
        sig = synth_ostinato_note(score.hz(midi), 0.72, sparkle=True)
        pan = -0.58 + 1.16 * (i / (len(burst) - 1))
        wrap_add_mono(left, right, score.BLOOM_TIME + i * 0.075, sig, gain=0.92, pan=pan)

    # --- CLIMAX 2: 50.65 s hushed inhale -> 51.00 s Final Rebirth Pulse ---
    r0 = int(score.REBIRTH_HUSH_START * SR)
    r1 = int((score.REBIRTH_PULSE_TIME - 0.02) * SR)
    rfade = int(0.09 * SR)
    rduck = np.ones(r1 - r0, dtype=np.float64) * 0.22
    rduck[:rfade] = np.linspace(1.0, 0.22, rfade)
    rduck[-rfade:] = np.linspace(0.22, 1.0, rfade)
    left[r0:r1] *= rduck
    right[r0:r1] *= rduck

    # One deep, resonant final heartbeat + crystalline rebirth bell halo at 51.00 s.
    rb_n = int(2.4 * SR)
    tr = np.arange(rb_n, dtype=np.float64) / SR
    f_rb = 82.0 * np.exp(-tr * 3.8) + 44.0
    ph_rb = np.cumsum(math.tau * f_rb / SR)
    rb_env = (1.0 - np.exp(-tr * 65.0)) * np.exp(-tr * 2.2)
    rb_thump = (0.80 * np.sin(ph_rb) + 0.32 * np.sin(2.0 * ph_rb)) * rb_env
    wrap_add_mono(left, right, score.REBIRTH_PULSE_TIME, rb_thump, gain=0.20, pan=0.0)

    # Warm crystalline harmonic bell-chord blooming out over Em9 -> Dmaj9 resonance.
    bell_dur = 3.8
    bn = int(bell_dur * SR)
    tb2 = np.arange(bn, dtype=np.float64) / SR
    b2_env = np.minimum(1.0, tb2 / 0.025) * np.exp(-tb2 / 1.65)
    bell_notes = [score.hz(m) for m in (64, 67, 71, 74, 78, 83)]
    bl2 = np.zeros(bn, dtype=np.float64)
    br2 = np.zeros(bn, dtype=np.float64)
    for idx, f in enumerate(bell_notes):
        w = 0.028 / (1.0 + 0.12 * idx)
        # Gentle inharmonic bell partial (~2.76x) decaying quickly for glassy sparkle.
        glint = 0.22 * np.sin(math.tau * min(4800.0, f * 2.0) * tb2) * np.exp(-tb2 / 0.45)
        bl2 += w * (np.sin(math.tau * f * 0.9988 * tb2 + idx) + glint)
        br2 += w * (np.sin(math.tau * f * 1.0012 * tb2 + idx * 1.4) + glint)
    wrap_add_stereo(left, right, score.REBIRTH_PULSE_TIME, bl2 * b2_env, br2 * b2_env)

    # Descending stardust harp glissando launching the newly born star-seed at 51.15 s.
    gliss = [86, 83, 81, 78, 76, 74, 71, 69]
    for i, midi in enumerate(gliss):
        sig = synth_spark_harp(score.hz(midi), 0.56, "comet")
        pan = 0.46 - 0.92 * (i / (len(gliss) - 1))
        wrap_add_mono(left, right, score.SEED_DROP_START + 0.15 + i * 0.11, sig, gain=0.088, pan=pan)


def hadamard_fdn(left, right, wet=0.28):
    """Circular 4-line Hadamard Feedback Delay Network (FDN) hall reverb."""
    delays = (1699, 2089, 2477, 2909)
    n = len(left)
    preroll = int(2.0 * SR)
    total = n + preroll

    in_l = np.concatenate([left[n - preroll:], left])
    in_r = np.concatenate([right[n - preroll:], right])

    blk = 1024
    bufs = [np.zeros(d, dtype=np.float64) for d in delays]
    ptrs = [0, 0, 0, 0]
    lp_state = np.zeros(4, dtype=np.float64)
    wet_l = np.zeros(n, dtype=np.float64)
    wet_r = np.zeros(n, dtype=np.float64)

    fb = 0.77
    damp_a = 0.34

    for pos in range(0, total, blk):
        end = min(total, pos + blk)
        m = end - pos
        y = []
        for k in range(4):
            d, p = delays[k], ptrs[k]
            if p + m <= d:
                yk = bufs[k][p:p + m].copy()
            else:
                first = d - p
                yk = np.concatenate([bufs[k][p:], bufs[k][:m - first]])
            y.append(yk)

        y_lp = []
        for k in range(4):
            arr = y[k]
            prev = np.empty_like(arr)
            prev[0] = lp_state[k]
            prev[1:] = arr[:-1]
            sm = (1.0 - damp_a) * arr + damp_a * prev
            lp_state[k] = arr[-1]
            y_lp.append(sm)

        y0, y1, y2, y3 = y_lp
        s = 0.5 * fb
        h0 = s * (y0 + y1 + y2 + y3)
        h1 = s * (y0 - y1 + y2 - y3)
        h2 = s * (y0 + y1 - y2 - y3)
        h3 = s * (y0 - y1 - y2 + y3)

        xl, xr = in_l[pos:end], in_r[pos:end]
        for k, arr in enumerate((xl + h0, xr + h1, xl + h2, xr + h3)):
            d, p = delays[k], ptrs[k]
            if p + m <= d:
                bufs[k][p:p + m] = arr
                ptrs[k] = (p + m) % d
            else:
                first = d - p
                bufs[k][p:] = arr[:first]
                rem = m - first
                bufs[k][:rem] = arr[first:]
                ptrs[k] = rem

        if end > preroll:
            w_start = max(0, pos - preroll)
            s_off = max(0, preroll - pos)
            w_len = m - s_off
            wet_l[w_start:w_start + w_len] = 0.5 * (y0[s_off:] + y2[s_off:])
            wet_r[w_start:w_start + w_len] = 0.5 * (y1[s_off:] + y3[s_off:])

    dry = 1.0 - wet * 0.42
    return left * dry + wet_l * wet, right * dry + wet_r * wet


def render(seed=score.DEFAULT_SEED):
    """Synthesize the complete 60-second stereo loop as normalized float64 arrays."""
    left = np.zeros(N, dtype=np.float64)
    right = np.zeros(N, dtype=np.float64)
    events = score.compose(seed)
    ostinato = score.compose_ostinato()

    # 1. Twenty bars of cello bass, bowed strings and vowel-formant cosmic choir.
    for bar, (_, bass_midi, voices, vowel, act) in enumerate(score.CHORDS):
        start = bar * score.BAR_SEC
        bass_lvl = (0.72, 0.88, 0.96, 1.08, 0.62, 0.72)[act]
        str_lvl = (0.020, 0.032, 0.044, 0.054, 0.024, 0.026)[act]
        str_bright = (0.20, 0.45, 0.72, 0.96, 0.24, 0.34)[act]
        choir_lvl = (0.0, 0.012, 0.036, 0.054, 0.024, 0.018)[act]

        bl, br = synth_bass_bar(score.hz(bass_midi), score.BAR_SEC, bass_lvl)
        wrap_add_stereo(left, right, start, bl, br)

        pad_dur = score.BAR_SEC + 0.30
        for vi, midi in enumerate(voices):
            f = score.hz(midi)
            sl, sr = synth_string_voice(f, pad_dur, str_bright, str_lvl * (1.0 if vi < 2 else 0.82))
            wrap_add_stereo(left, right, start, sl, sr)
            if choir_lvl > 0.001 and vi >= 1:
                cl, cr = synth_choir_voice(f, pad_dur + 0.12, vowel, choir_lvl)
                wrap_add_stereo(left, right, start, cl, cr)

    # 2. Driving 8th-note harp/celesta ostinato (Acts II-IV) & sparse teardrops (Acts V-VI).
    for o in ostinato:
        wrap_add_mono(left, right, o.time, synth_ostinato_note(score.hz(o.midi), o.velocity, o.sparkle), gain=1.0, pan=o.pan)

    # 3. Singing French horn + octave violin + glockenspiel main motif.
    for idx, (t_start, dur, midi, vel, dbl) in enumerate(score.MELODY):
        lead = synth_horn_lead(score.hz(midi), dur, vel, octave_double=dbl)
        pan = -0.10 if (idx % 2 == 0) else 0.10
        wrap_add_mono(left, right, t_start, lead, gain=1.0, pan=pan)

    # 4. Expressive bittersweet solo cello elegy during Act V's Golden Withering.
    for idx, (t_start, dur, midi, vel) in enumerate(score.WITHER_CELLO):
        cello = synth_solo_cello(score.hz(midi), dur, vel)
        wrap_add_mono(left, right, t_start, cello, gain=1.0, pan=-0.08 if idx % 2 == 0 else 0.06)

    # 5. Synchronized visual spark chimes.
    for ev in events:
        sig = synth_spark_harp(score.hz(ev.midi), ev.velocity, ev.kind)
        wrap_add_mono(left, right, ev.time, sig, gain=0.070, pan=ev.pan)

    # 6. Heartbeat pulse, orchestral frame drums and climax timpani roll.
    add_percussion_and_heartbeat(left, right)

    # 7. Cosmic Bloom drop (34.50 s) & Final Rebirth Pulse (51.00 s).
    add_bloom_and_rebirth_pulses(left, right)

    # 8. Circular Hadamard FDN hall reverb.
    left, right = hadamard_fdn(left, right, wet=0.28)

    # 9. Gentle tanh soft-clipping normalized to -1.0 dBFS (~0.891).
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9)
    drive = 1.18 / peak
    norm = 0.891 / math.tanh(1.18)
    left = np.tanh(left * drive) * norm
    right = np.tanh(right * drive) * norm
    return left, right


def to_pcm16(left, right):
    """Pack stereo float arrays in [-1, 1] to interleaved little-endian 16-bit PCM bytes."""
    interleaved = np.empty(len(left) * 2, dtype="<i2")
    interleaved[0::2] = np.clip(np.rint(left * 32767.0), -32767, 32767).astype("<i2")
    interleaved[1::2] = np.clip(np.rint(right * 32767.0), -32767, 32767).astype("<i2")
    return interleaved.tobytes()


def main():
    parser = argparse.ArgumentParser(description="Synthesize the 60-second Worldseed stereo WAV.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "worldseed.wav")
    args = parser.parse_args()

    left, right = render(args.seed)
    pcm = to_pcm16(left, right)
    with wave.open(str(args.out), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm)
    peak_db = 20.0 * math.log10(max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9))
    rms_db = 20.0 * math.log10(math.sqrt(float(np.mean(left * left + right * right)) * 0.5))
    seam = max(abs(float(left[0] - left[-1])), abs(float(right[0] - right[-1])))
    print(f"Wrote {args.out} ({len(pcm):,} bytes, {score.LOOP:.1f} s | "
          f"peak={peak_db:.2f} dBFS | rms={rms_db:.2f} dBFS | seam={seam:.5f})")


if __name__ == "__main__":
    main()
