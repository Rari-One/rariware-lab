"""Kingfisher's score: every sound in the loop as a plain list of events.

Standard library only. synth.py turns these events into sound, and
kingfisher.py turns the same events into pictures, so the bird, the
raindrops and the reeds move with exactly the notes you hear.

The story is part of the score too. STORY says on which beat the bird
dives, catches its fish, comes back up and knocks the fish on the branch,
and both the sound and the picture read it from here.

Change DEFAULTS, or pass flags to synth.py, to get a variant.
"""
import math
import random

# ------------------------------------------------------------------ settings

DEFAULTS = dict(
    seed=31,              # picks the melody, the hat accents and the fish
    bpm=120.0,            # beats per minute; one 4/4 bar lasts 240 / bpm seconds
    key="riverbank",      # a name from KEYS below
    bars=12,              # bars of music before the tail
    tail=1.0,             # seconds of ringing after the last bar
)

SAMPLE_RATE = 48000
FPS = 30  # pictures per second; the total length is a whole number of frames

# Each entry is a key and four chords, one per bar. The melody uses the
# key's major pentatonic scale and lands on the current chord on strong beats.
KEYS = {
    "riverbank": dict(tonic="G", chords=["Gmaj7", "Em7", "Cmaj7", "D6"]),
    "millpond":  dict(tonic="A", chords=["A", "F#m7", "Dadd9", "Esus4"]),
    "estuary":   dict(tonic="Eb", chords=["Cm7", "Abmaj7", "Ebmaj7", "Bb6"]),
}

PITCH = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
         "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
         "A#": 10, "Bb": 10, "B": 11}

SHAPES = {                       # semitones above the root
    "":     (0, 4, 7),
    "m":    (0, 3, 7),
    "6":    (0, 4, 7, 9),
    "maj7": (0, 4, 7, 11),
    "m7":   (0, 3, 7, 10),
    "sus4": (0, 5, 7),
    "add9": (0, 4, 7, 14),
}

MAJOR_PENTATONIC = (0, 2, 4, 7, 9)

# Rhythm cells for half a bar, on a sixteenth-note grid (0 to 7).
# The melody strings seeded cells together, so it has a hook without
# being a fixed tune.
CELLS = [(0, 2, 4, 6), (0, 3, 6), (0, 2, 3, 6), (0, 4), (0, 2, 4), (2, 4, 6), (0, 6)]


# ------------------------------------------------------------------ the story

def story(s):
    """When things happen, in seconds. Bars count from zero.

    Kingfishers hunt by watching from a perch, diving straight down,
    snatching a fish and flying back up to the same branch, where they knock
    the fish against the wood before swallowing it head first.
    """
    beat = 60.0 / s["bpm"]
    bar = 4 * beat
    dive = 5 * bar
    return dict(
        crouch=dive,                     # the bird drops its head and leans in
        launch=dive + beat,              # off the branch
        splash_in=dive + 2 * beat,       # hits the water
        catch=dive + 3 * beat,           # the beak closes on a fish
        splash_out=dive + 4 * beat,      # bursts back out on the next downbeat
        land=dive + 5.5 * beat,          # back on the branch
        knocks=[7 * bar + k * beat for k in range(4)],   # fish against the branch
        swallow=8 * bar,
        dusk=0.68,                       # fraction of the loop when notes turn to fireflies
    )


def parse_chord(name):
    """'F#m7' -> (6, (0, 3, 7, 10)): the root pitch class and the shape."""
    root = name[:2] if name[1:2] in ("#", "b") else name[:1]
    return PITCH[root], SHAPES[name[len(root):]]


# ------------------------------------------------------------------ timing

def settings(**overrides):
    s = dict(DEFAULTS)
    s.update({k: v for k, v in overrides.items() if v is not None})
    if s["key"] not in KEYS:
        raise ValueError("unknown key %r; choose from %s" % (s["key"], ", ".join(KEYS)))
    if s["bars"] < 10:
        raise ValueError("the story needs at least ten bars")
    return s


def frame_count(s):
    """Whole frames that hold every bar plus the tail. The Lab Player needs
    the sound to last exactly frames / FPS seconds, so the tail is rounded
    up to the next frame."""
    return math.ceil((s["bars"] * 240.0 / s["bpm"] + s["tail"]) * FPS)


def total_samples(s):
    return frame_count(s) * SAMPLE_RATE // FPS


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def closest_tone(pitch, tones):
    """The nearest MIDI note to pitch whose pitch class is a chord tone."""
    for d in sorted(range(-6, 7), key=abs):
        if (pitch + d) % 12 in tones:
            return pitch + d
    return pitch


def spread(chord_pcs, previous, low=50, high=70):
    """Pad voicing: the inversion inside the range whose notes sit closest to
    the previous chord's, so the pad drifts instead of leaping."""
    options = []
    for lowest in range(low, low + 12):
        notes = sorted(lowest + (pc - lowest) % 12 for pc in chord_pcs)
        if notes[-1] <= high:
            options.append(notes)
    if previous is None:
        return min(options, key=lambda n: abs(sum(n) / len(n) - 60))
    return min(options, key=lambda n: sum(abs(a - b) for a, b in zip(n, previous)))


# ------------------------------------------------------------------ the score

def compose(**overrides):
    """Return (settings, chords, events, story).

    events are dicts with t (seconds), voice, pitch (MIDI), dur, vel and pan.
    """
    s = settings(**overrides)
    rng = random.Random(s["seed"])
    beat = 60.0 / s["bpm"]
    bar = 4 * beat
    sixteenth = beat / 4
    key = KEYS[s["key"]]
    tonic = PITCH[key["tonic"]]
    last = s["bars"] - 1
    st = story(s)
    dive_bar = round(st["crouch"] / bar)
    events = []

    def add(t, voice, pitch=0, dur=0.1, vel=1.0, pan=0.0):
        events.append(dict(t=round(t, 6), voice=voice, pitch=pitch,
                           dur=round(dur, 6), vel=vel, pan=pan))

    # Chords: one per bar. The last bar returns to the first chord.
    chords, previous = [], None
    for b in range(s["bars"]):
        name = key["chords"][0 if b == last else b % 4]
        root, shape = parse_chord(name)
        pcs = sorted({(root + i) % 12 for i in shape})
        notes = spread(pcs, previous)
        previous = notes
        chords.append(dict(bar=b, t=b * bar, name=name, root=root, tones=set(pcs), notes=notes))
        for n in notes:
            add(b * bar, "pad", n, bar + (s["tail"] if b == last else 0.4),
                0.35 if b == 0 else 0.5)

    # Melody: seeded rhythm cells over the major pentatonic scale. Each
    # two-bar phrase rises and falls in an arch; the second phrase of each
    # pair answers a step lower. Strong beats land on chord tones.
    scale = [n for n in range(62, 92) if (n - tonic) % 12 in MAJOR_PENTATONIC]
    home = min(range(len(scale)), key=lambda i: abs(scale[i] - 74))
    hook = [rng.choice(CELLS) for _ in range(4)]
    wiggle = [rng.choice((-1, 0, 0, 1)) for _ in range(16)]
    sung = [b for b in range(1, last) if b not in (dive_bar,)]
    for b in sung:
        chord = chords[b]
        pair = (b - 1) % 4
        answer = ((b - 1) // 4) % 2
        for half in range(2):
            steps = hook[(pair % 2) * 2 + half]
            for i, step in enumerate(steps):
                pos = ((pair % 2) * 16 + half * 8 + step) / 32.0
                lift = round(3 * math.sin(math.pi * pos))
                index = home + lift + wiggle[(3 * b + half * 8 + step) % 16] - answer
                index = max(0, min(len(scale) - 1, index))
                pitch = scale[index]
                if step in (0, 4):
                    pitch = closest_tone(pitch, chord["tones"])
                nxt = steps[i + 1] if i + 1 < len(steps) else 8
                t = b * bar + half * 2 * beat + step * sixteenth
                # Higher notes sit to the right, in the sound and in the picture.
                pan = max(-0.6, min(0.6, (pitch - 74) / 14))
                add(t, "lead", pitch, min(0.45, (nxt - step) * sixteenth + 0.05),
                    0.8 if step in (0, 4) else 0.62, pan)
    add(last * bar, "lead", closest_tone(scale[home], chords[last]["tones"]),
        bar * 0.9, 0.7, 0.0)

    # Bass: a bouncing triangle bass, root and fifth.
    for b in range(1, s["bars"]):
        root = 40 + (chords[b]["root"] - 40) % 12
        if b == last:
            add(b * bar, "bass", root, bar * 0.9, 0.9)
            continue
        if b == dive_bar:
            add(b * bar, "bass", root, beat * 1.8, 0.9)
            continue
        for step, (offset, vel) in enumerate(((0, 0.95), (0, 0.6), (7, 0.75), (12, 0.6))):
            add(b * bar + step * beat, "bass", root + offset, beat * 0.8, vel)

    # Drums: kick on the beat, a soft snap on two and four, closed hats on
    # the off-beats with seeded accents. The dive bar drops to a held breath.
    for b in range(s["bars"]):
        t0 = b * bar
        for k in range(4):
            t = t0 + k * beat
            if b == 0:
                if k >= 2:
                    add(t + beat / 2, "hat", vel=0.5)
                continue
            if b == last:
                if k == 0:
                    add(t, "kick", vel=0.85)
                continue
            if b == dive_bar and k:
                continue
            add(t, "kick", vel=0.9 if k == 0 else 0.75)
            if k in (1, 3):
                add(t, "snap", vel=0.7, pan=-0.15)
            add(t + beat / 2, "hat", vel=0.5 + 0.3 * rng.random(), pan=0.3)
            if b >= 2 and rng.random() < 0.35:
                add(t + 3 * sixteenth, "hat", vel=0.35, pan=0.35)

    # The hunt. A chirp from the perch, a falling sweep, a splash going in,
    # a rising sweep and a splash coming out, then four knocks and a call.
    add(st["crouch"] - beat, "chirp", 88, 0.35, 0.6, 0.0)
    add(st["launch"], "dive", 96, st["splash_in"] - st["launch"], 0.7, 0.0)
    add(st["splash_in"], "splash", 0, 0.9, 1.0, 0.0)
    add(st["catch"], "bloop", 60, 0.25, 0.7, 0.0)
    add(st["splash_out"] - beat * 0.6, "rise", 64, beat * 0.6, 0.6, 0.0)
    add(st["splash_out"], "splash", 0, 0.7, 0.75, 0.0)
    for k, t in enumerate(st["knocks"]):
        add(t, "knock", 0, 0.2, 0.9 if k == 0 else 0.75, -0.2)
    add(st["swallow"] + beat / 2, "chirp", 91, 0.35, 0.65, 0.0)
    add(1 * bar + beat * 3.5, "chirp", 86, 0.3, 0.45, 0.0)

    events.sort(key=lambda e: (e["t"], e["voice"], e["pitch"]))
    return s, chords, events, st


if __name__ == "__main__":
    s, chords, events, st = compose()
    print("%d bars at %g bpm, %d frames, %.3f s"
          % (s["bars"], s["bpm"], frame_count(s), frame_count(s) / FPS))
    print(" ".join(c["name"] for c in chords))
    for e in events:
        if e["voice"] == "lead":
            print("%7.3f  lead %d" % (e["t"], e["pitch"]))
