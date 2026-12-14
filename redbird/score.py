"""Redbird's score: every note of the loop as a plain list of events.

Standard library only. synth.py turns these events into sound, and
redbird.py turns the same events into pictures, so the bird and the
equalizer move with exactly the notes you hear.

Change the settings in DEFAULTS, or pass flags to synth.py, to get a new
variant without touching the rest of the code.
"""
import math
import random

# ------------------------------------------------------------------ settings

DEFAULTS = dict(
    seed=122,              # picks the melody, the hat accents and the landscape
    bpm=122.0,             # beats per minute; one 4/4 bar is 240 / bpm seconds
    progression="journey", # a name from PROGRESSIONS below
    intensity="full",      # "sparse" or "full"
    bars=10,               # bars of music before the tail
    tail=1.3,              # seconds of ringing after the last bar
)

SAMPLE_RATE = 48000
FPS = 24  # pictures per second; the total length is a whole number of frames

# Each progression is four chords, one per bar, in a key. The melody uses
# that key's major pentatonic scale and leans on the current chord's notes.
PROGRESSIONS = {
    "journey": dict(key="D", chords=["Dmaj7", "Bm7", "Gmaj7", "Asus4"]),
    "macro":   dict(key="C", chords=["Am", "F", "C", "G"]),
    "lantern": dict(key="F", chords=["Gm7", "C7", "Fmaj7", "Dm7"]),
    "dawn":    dict(key="E", chords=["Amaj7", "G#m7", "F#m7", "E"]),
    "harbor":  dict(key="G", chords=["G", "D/F#", "Em7", "Cadd9"]),
}

NOTE_NAMES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
              "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
              "A#": 10, "Bb": 10, "B": 11}

# Chord qualities as semitones above the root.
QUALITIES = {
    "":     (0, 4, 7),
    "m":    (0, 3, 7),
    "maj7": (0, 4, 7, 11),
    "m7":   (0, 3, 7, 10),
    "7":    (0, 4, 7, 10),
    "sus4": (0, 5, 7),
    "add9": (0, 4, 7, 14),
}

PENTATONIC = (0, 2, 4, 7, 9)


def parse_chord(name):
    """'F#m7' -> (6, (0, 3, 7, 10), 6); 'D/F#' -> (2, (0, 4, 7), 6).

    Returns the root pitch class, the intervals and the bass pitch class.
    """
    body, _, slash = name.partition("/")
    root = body[:2] if body[1:2] in ("#", "b") else body[:1]
    quality = body[len(root):]
    bass = NOTE_NAMES[slash] if slash else NOTE_NAMES[root]
    return NOTE_NAMES[root], QUALITIES[quality], bass


# ------------------------------------------------------------------ timing

def settings(**overrides):
    s = dict(DEFAULTS)
    s.update({k: v for k, v in overrides.items() if v is not None})
    if s["progression"] not in PROGRESSIONS:
        raise ValueError("unknown progression %r; choose from %s"
                         % (s["progression"], ", ".join(PROGRESSIONS)))
    if s["intensity"] not in ("sparse", "full"):
        raise ValueError("intensity must be sparse or full")
    if s["bars"] < 2:
        raise ValueError("use at least two bars")
    return s


def beat_seconds(s):
    return 60.0 / s["bpm"]


def frame_count(s):
    """Whole frames that hold every bar plus the tail.

    The Lab Player needs the sound to last exactly frames / FPS seconds,
    so the tail is stretched up to the next frame boundary.
    """
    music = s["bars"] * 4 * beat_seconds(s)
    return math.ceil((music + s["tail"]) * FPS)


def total_samples(s):
    return frame_count(s) * SAMPLE_RATE // FPS


# ------------------------------------------------------------------ voicing

def voice_lead(previous, pitch_classes, low=52, high=72):
    """Pick the chord voicing nearest to the previous one.

    Voice leading: try every inversion in the pad's range and keep the one
    whose notes move least, so the pad glides between chords instead of
    jumping around.
    """
    best, best_cost = None, None
    for base in range(low - 12, high):
        notes = []
        for pc in pitch_classes:
            n = base + (pc - base) % 12
            notes.append(n)
        notes.sort()
        if notes[0] < low or notes[-1] > high:
            continue
        if previous is None:
            cost = abs(sum(notes) / len(notes) - 61)
        else:
            cost = sum(min(abs(n - p) for p in previous) for n in notes)
        if best_cost is None or cost < best_cost:
            best, best_cost = notes, cost
    return best


# ------------------------------------------------------------------ the score

def compose(**overrides):
    """Return (settings, chords, events) for one rendering.

    chords: one dict per bar with its name, start time and pad notes.
    events: dicts with t (seconds), voice, pitch (MIDI), dur, vel and pan.
    """
    s = settings(**overrides)
    rng = random.Random(s["seed"])
    beat = beat_seconds(s)
    bar = 4 * beat
    prog = PROGRESSIONS[s["progression"]]
    key = NOTE_NAMES[prog["key"]]
    full = s["intensity"] == "full"
    last = s["bars"] - 1

    events = []

    def add(t, voice, pitch=0, dur=0.1, vel=1.0, pan=0.0):
        events.append(dict(t=round(t, 6), voice=voice, pitch=pitch,
                           dur=dur, vel=vel, pan=pan))

    # Chords: one per bar, cycling through the progression. The last bar
    # comes home to the first chord so the loop ends where it began.
    chords, previous = [], None
    for b in range(s["bars"]):
        name = prog["chords"][0 if b == last else b % len(prog["chords"])]
        root, intervals, bass = parse_chord(name)
        pcs = sorted({(root + i) % 12 for i in intervals})
        notes = voice_lead(previous, pcs)
        previous = notes
        chords.append(dict(bar=b, t=b * bar, name=name, root=root,
                           bass=bass, notes=notes,
                           tones={(root + i) % 12 for i in intervals}))
        ring = bar + (s["tail"] if b == last else 0.35)
        for n in notes:
            add(b * bar, "pad", n, ring, 0.55 if b else 0.4, 0.0)

    # Melody: a seeded two-bar motif on the eighth-note grid. Its contour
    # is a mean-reverting random walk over the key's major pentatonic
    # scale, stored as steps above or below an anchor. Each two-bar phrase
    # moves the anchor a little and varies the ending, and notes on strong
    # beats snap to a tone of the chord underneath, so the line always fits.
    scale = [n for n in range(60, 90) if (n - key) % 12 in PENTATONIC]
    middle = min(range(len(scale)), key=lambda i: abs(scale[i] - 76))
    density = 0.6 if full else 0.36
    motif, level = [], 0
    for step in range(16):
        if step == 0 or step == 8 or (rng.random() < density and step % 8 != 7):
            level += rng.choice((-2, -1, 1, 2)) - (1 if level > 2 else -1 if level < -2 else 0)
            level = max(-4, min(4, level))
            motif.append((step, level))
    anchors = [0, 1, -1, 2, 0, 1]
    for b in range(1, last):
        phrase, half = (b - 1) // 2, (b - 1) % 2
        chord = chords[b]
        notes = [(st, lv) for st, lv in motif if st // 8 == half]
        for i, (step, level) in enumerate(notes):
            answer = half == 1 and phrase % 2 == 1 and i >= len(notes) - 2
            if answer:
                level -= rng.choice((1, 2))
            index = max(0, min(len(scale) - 1, middle + anchors[phrase % 6] + level))
            pitch = scale[index]
            if step % 4 == 0:
                pitch = nearest_tone(pitch, chord["tones"])
            gap = notes[i + 1][0] if i + 1 < len(notes) else 8 * (half + 1)
            dur = min(0.6, (gap - step) * beat / 2 + 0.06)
            add(b * bar + (step % 8) * beat / 2, "pluck", pitch, dur,
                0.75 if step % 4 == 0 else 0.6, 0.22 if index % 2 else -0.22)
    # A pickup into bar 2 and one long note to close.
    add(bar - beat / 2, "pluck", nearest_tone(scale[middle], chords[1]["tones"]),
        0.3, 0.5, 0.2)
    add(last * bar, "pluck", nearest_tone(74 + key % 12, chords[last]["tones"]),
        bar * 0.9, 0.7, 0.0)

    # Bass: root notes in a gentle push, landing on beat one.
    bass_steps = (0, 3, 4, 7) if full else (0, 4)
    for b in range(1, s["bars"]):
        low = 36 + (chords[b]["bass"] - 36) % 12
        steps = (0,) if b == last else bass_steps
        for i, step in enumerate(steps):
            nxt = steps[i + 1] if i + 1 < len(steps) else 8
            dur = (nxt - step) * beat / 2 * 0.85 if b != last else bar * 0.9
            add(b * bar + step * beat / 2, "bass", low + (12 if step == 7 else 0),
                dur, 0.9 if step in (0, 4) else 0.65, 0.0)

    # Drums: a soft kick on the beat, hats on the off-beats, a quiet tap on
    # two and four, and a shaker in sixteenths with seeded accents.
    for b in range(s["bars"]):
        t0 = b * bar
        for k in range(4):
            if b == 0:
                if k == 3:
                    add(t0 + k * beat, "kick", vel=0.45)
            elif b == last:
                if k == 0:
                    add(t0, "kick", vel=0.85)
            elif full or k % 2 == 0:
                add(t0 + k * beat, "kick", vel=0.9 if k == 0 else 0.78)
        if b != last:
            for k in range(4):
                if b > 0 or k >= 2:
                    add(t0 + k * beat + beat / 2, "hat",
                        vel=0.55 + 0.25 * rng.random(), pan=0.3)
        if full and 0 < b < last:
            for k in (1, 3):
                add(t0 + k * beat, "tap", vel=0.6, pan=-0.1)
            for k in range(16):
                accent = 1.0 if k % 4 == 2 else 0.45 + 0.3 * rng.random()
                add(t0 + k * beat / 4, "shaker", vel=accent, pan=-0.35)

    events.sort(key=lambda e: (e["t"], e["voice"], e["pitch"]))
    return s, chords, events


def nearest_tone(pitch, tones):
    """The nearest MIDI note at or around pitch whose pitch class is in tones."""
    for d in (0, -1, 1, -2, 2, -3, 3, -4, 4, -5, 5, -6, 6):
        if (pitch + d) % 12 in tones:
            return pitch + d
    return pitch


if __name__ == "__main__":
    s, chords, events = compose()
    print("%d bars at %g bpm, %d frames, %.3f s"
          % (s["bars"], s["bpm"], frame_count(s), frame_count(s) / FPS))
    print(" ".join(c["name"] for c in chords))
    for e in events:
        if e["voice"] == "pluck":
            print("%7.3f  pluck %d" % (e["t"], e["pitch"]))
