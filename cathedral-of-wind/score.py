"""Cathedral of Wind — original 20-bar four-voice organ fugue and stop registration.

Readable score format: each bar lists four voices (Soprano, Alto, Tenor, Pedal).
A token like 'Eb5:1.5' sounds E-flat above middle C for 1.5 quarter beats; 'R:1' rests.
Tempo is 80 BPM in 4/4 (3.0 s per bar, 60.0 s exact across 20 bars).
"""
import math

RATE = 48000
BARS_COUNT = 20
BAR_SEC = 3.0                       # 80 BPM in majestic 4/4 cathedral time
BEAT_SEC = BAR_SEC / 4.0            # 0.75 s per quarter note
TOTAL_SEC = BARS_COUNT * BAR_SEC    # 60.0 s exact
TOTAL = int(RATE * TOTAL_SEC)       # 2,880,000 stereo sample pairs (11.52 MB)

_NOTE_OFF = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
    "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}

# Original 20-bar four-voice organ score in C minor -> Eb major -> G minor -> C major (Picardy).
# The noble subject (C - G - Eb - F - D - G - C) enters in imitation and expands into full Tutti.
BARS = [
    # Chapter I — The Bellows (bars 0-3): solemn C pedal wakes; solo flute announces the subject.
    ("C5:1 G4:1 Eb5:1 F5:1",             "R:4",                          "R:4",                          "C3:4"),
    ("D5:1.5 C5:0.5 B4:1 G4:1",          "R:2 G4:1 Ab4:1",               "R:4",                          "G2:2 G2:2"),
    ("C5:1 D5:1 Eb5:1.5 D5:0.5",         "G4:1 F4:1 Eb4:1 G4:1",         "R:4",                          "Ab2:2 F2:2"),
    ("C5:1 B4:1 C5:2",                   "Ab4:1 G4:1 G4:2",              "Eb4:1 D4:1 Eb4:2",             "G2:2 C3:2"),

    # Chapter II — The Console (bars 4-7): Principal 8' & Octave 4' join; four-voice counterpoint.
    ("G5:1 D5:1 Bb4:1 C5:1",             "Eb4:1 F4:1 G4:1 Ab4:1",        "C4:1 B3:1 C4:1 Eb4:1",         "C3:2 G2:2"),
    ("A4:1.5 Bb4:0.5 C5:1 D5:1",         "F#4:1 G4:1 A4:1 Bb4:1",        "D4:2 C4:1 B3:1",               "D3:2 G2:2"),
    ("Eb5:1 D5:1 C5:1 Bb4:1",            "G4:1 F4:1 Eb4:1 D4:1",         "C4:1 B3:1 C4:1 G3:1",          "C3:1 Bb2:1 Ab2:1 G2:1"),
    ("Ab4:1 G4:1 G4:2",                  "C4:1 D4:1 D4:2",               "F3:1 G3:1 B3:2",               "F2:1 D2:1 G2:2"),

    # Chapter III — The Pipe Chest (bars 8-11): luminous modulation into Eb major with Mixture III.
    ("Eb5:1 Bb4:1 G5:1 Ab5:1",           "G4:1 F4:1 Eb4:1 F4:1",         "Bb3:1 D4:1 Eb4:1 C4:1",        "Eb3:2 Bb2:2"),
    ("F5:1.5 Eb5:0.5 D5:1 Bb4:1",        "Ab4:1 G4:1 F4:1 D4:1",         "D4:1 C4:1 Bb3:1 F3:1",         "Ab2:2 Bb2:2"),
    ("Eb5:1 F5:1 G5:1.5 F5:0.5",         "G4:1 Ab4:1 Bb4:1 Ab4:1",       "Eb4:1 D4:1 Eb4:1 C4:1",        "C3:2 Ab2:2"),
    ("Eb5:1 D5:1 Eb5:2",                 "G4:1 F4:1 G4:2",               "Bb3:1 Ab3:1 Bb3:2",            "Bb2:2 Eb3:2"),

    # Chapter IV — The Rose Window (bars 12-15): full Tutti with 8' Trumpet reed blazing in the nave!
    ("C5:1 G5:1 Eb5:1 F5:1",             "G4:1 B4:1 C5:1 Ab4:1",         "Eb4:1 D4:1 C4:1 C4:1",         "C3:1 B2:1 C3:1 Ab2:1"),
    ("D5:1 G5:1 F5:1 Eb5:1",             "B4:1 B4:1 D5:1 C5:1",          "G4:1 D4:1 G3:1 C4:1",          "G2:2 B2:1 C3:1"),
    ("Ab5:1 G5:1 F5:1 Eb5:1",            "C5:1 Bb4:1 Ab4:1 G4:1",        "F4:1 Eb4:1 D4:1 C4:1",         "F2:1 G2:1 Ab2:1 C3:1"),
    ("D5:1.5 C5:0.5 D5:2",               "Ab4:1 G4:1 G4:2",              "F4:1 Eb4:1 B3:2",              "F2:1 D2:1 G2:2"),

    # Chapter V — The Vault (bars 16-19): triumphant C-major Picardy resolution & release into stone.
    ("E5:1 G5:1 C6:1 B5:1",              "G4:1 C5:1 E5:1 D5:1",          "C4:1 E4:1 G4:1 G4:1",          "C3:2 E3:2"),
    ("A5:1 G5:1 F5:1 E5:1",              "C5:1 B4:1 A4:1 G4:1",          "F4:1 E4:1 D4:1 C4:1",          "F3:1 E3:1 D3:1 C3:1"),
    ("D5:1 E5:1 F5:1 D5:1",              "A4:1 G4:1 A4:1 B4:1",          "F4:1 E4:1 D4:1 G4:1",          "F2:1 G2:1 D2:1 G2:1"),
    ("E5:2.5 R:1.5",                     "G4:2.5 R:1.5",                 "C4:2.5 R:1.5",                 "C3:2.5 R:1.5"),
]

# Six stop drawknobs: (label, active_from_chapter, active_until_chapter_exclusive)
# Stops pull out progressively through Chapters I-IV, then gently retire in the final bars.
STOPS = [
    ("16' BRD", 0, 5),   # Bourdon 16' (pedal foundation)
    ("8' GED",  0, 5),   # Gedackt 8' (warm stopped wood flute)
    ("8' PRN",  1, 5),   # Principal 8' (bright tin diapason)
    ("4' OCT",  1, 5),   # Octave 4' (shimmering principal octave)
    ("2' MIX",  2, 5),   # Fifteenth 2' + Mixture III crown
    ("8' TRP",  3, 5),   # Trumpet 8' (blazing cathedral reed)
]


def parse_midi(token):
    if token == "R":
        return None
    name = token[:-1]
    octv = int(token[-1])
    return 12 * (octv + 1) + _NOTE_OFF[name]


def midi_hz(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def build_events():
    """Expand BARS into a flat list of (voice_idx, start_s, dur_s, midi, bar_idx) tuples."""
    events = []
    for bar_idx, row in enumerate(BARS):
        bar_t0 = bar_idx * BAR_SEC
        for v_idx, line in enumerate(row):
            cursor = 0.0
            for tok in line.split():
                pitch_s, dur_s = tok.split(":")
                dur_beats = float(dur_s)
                midi = parse_midi(pitch_s)
                if midi is not None:
                    events.append((v_idx, bar_t0 + cursor * BEAT_SEC, dur_beats * BEAT_SEC, midi, bar_idx))
                cursor += dur_beats
    return events


EVENTS = build_events()


def registration_at(time_s):
    """Return normalized [0, 1] draw level for each of the 6 organ stops at time_s."""
    bar = time_s / BAR_SEC
    # Smooth gradual buildup across Chapters I-IV, then upper stops withdraw at bar 18.5.
    levels = [
        1.00,                                                        # 16' Bourdon
        1.00,                                                        # 8' Gedackt
        1.0 if bar >= 4.0 else 0.0,                                  # 8' Principal
        1.0 if bar >= 4.0 else 0.0,                                  # 4' Octave
        1.0 if (8.0 <= bar < 18.5) else 0.0,                         # 2' + Mixture
        1.0 if (12.0 <= bar < 18.0) else 0.0,                        # 8' Trumpet Reed
    ]
    return levels


def active_notes(time_s):
    """Return list of (voice_idx, midi, age_s, dur_s) for all notes sounding at time_s."""
    out = []
    for v_idx, start_s, dur_s, midi, _ in EVENTS:
        if start_s <= time_s < start_s + dur_s:
            out.append((v_idx, midi, time_s - start_s, dur_s))
    return out


def voice_energies(time_s):
    """Return four [0, 1] activity envelopes (Soprano, Alto, Tenor, Pedal) for live meters."""
    levels = [0.06, 0.06, 0.06, 0.06]
    reg = registration_at(time_s)
    bright = 0.55 + 0.15 * reg[2] + 0.15 * reg[4] + 0.15 * reg[5]
    for v_idx, start_s, dur_s, _, _ in EVENTS:
        dt = time_s - start_s
        if 0.0 <= dt < dur_s + 0.45:
            if dt <= dur_s:
                env = (1.0 - math.exp(-16.0 * dt)) * (0.72 + 0.28 * math.exp(-1.8 * dt))
            else:
                env = 0.72 * math.exp(-5.5 * (dt - dur_s))
            levels[v_idx] = max(levels[v_idx], min(1.0, env * bright))
    return tuple(levels)
