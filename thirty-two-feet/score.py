"""Thirty-Two Feet — the score and the lesson plan.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Fifteen bars of original music in F major, one bar every four seconds. Each
chapter of the journey draws new stops, so the same theme is heard first on a
pipe the size of a pencil and last on the whole instrument. Notes are written
the way an organist reads them. The stops decide what actually sounds: a
4-foot stop plays every key an octave higher, a 16-foot stop an octave lower.
"""
BPM, FPS, RATE = 60, 15, 48000
BEAT = 15                       # frames per beat
BAR = 4 * BEAT                  # 4/4 time: 60 frames, four seconds per bar
BARS = 15
FRAMES = BAR * BARS             # 900 frames: exactly one minute
SECONDS_PER_BEAT = 60 / BPM

PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# The music, one bar per line, as voice: "note:beats ...". S is the melody,
# A and T are the inner voices, B is the bass (on the pedals from bar 11).
SCORE = [
    {"S": "F4:1 C5:1 A4:.5 Bb4:.5 C5:1"},                                       # bar 1
    {"S": "D5:1.5 C5:.5 Bb4:1 A4:1"},                                           # bar 2
    {"S": "G4:1 A4:.5 Bb4:.5 C5:1 F4:1", "A": "E4:1 F4:1 E4:1 A3:1"},           # bar 3
    {"S": "E4:1.5 F4:.5 G4:2", "A": "C4:1.5 D4:.5 C4:2"},                       # bar 4
    {"S": "F4:1 C5:1 A4:.5 Bb4:.5 C5:1", "A": "C4:1 F4:1 F4:1 G4:1",
     "T": "A3:1 A3:1 C4:1 E4:1", "B": "F3:2 F3:1 C3:1"},                        # bar 5
    {"S": "D5:1.5 C5:.5 Bb4:1 A4:1", "A": "F4:2 G4:1 F4:1",
     "T": "Bb3:2 D4:1 C4:1", "B": "Bb2:2 G2:1 F2:1"},                           # bar 6
    {"S": "G4:1 A4:.5 Bb4:.5 C5:1 F4:1", "A": "E4:1 F4:1 E4:1 C4:1",
     "T": "C4:1 C4:1 Bb3:1 A3:1", "B": "C3:1 A2:1 C3:1 F2:1"},                  # bar 7
    {"S": "E4:1.5 F4:.5 G4:2", "A": "C4:1.5 D4:.5 E4:2",
     "T": "G3:1.5 A3:.5 C4:2", "B": "C3:1.5 D3:.5 C3:2"},                       # bar 8
    {"S": "A4:1 C5:.5 F5:.5 E5:1 D5:1", "A": "F4:2 G4:1 F4:1",
     "T": "C4:2 C4:1 Bb3:1", "B": "F2:2 C3:1 Bb2:1"},                           # bar 9
    {"S": "C5:.5 D5:.5 Bb4:.5 C5:.5 A4:2", "A": "F4:1 E4:1 F4:2",
     "T": "Bb3:1 G3:1 C4:2", "B": "Bb2:1 C3:1 F2:2"},                           # bar 10
    {"S": "A4:1 D5:1 C5:.5 Bb4:.5 A4:1", "A": "F4:1 F4:1 G4:1 E4:1",
     "T": "D4:1 A3:1 D4:1 C#4:1", "B": "D3:2 G2:1 A2:1"},                       # bar 11
    {"S": "D5:1.5 E5:.5 F5:1 C5:1", "A": "F4:1.5 G4:.5 Bb4:1 A4:1",
     "T": "D4:1.5 C4:.5 D4:1 F4:1", "B": "D3:1.5 C3:.5 Bb2:1 F2:1"},            # bar 12
    {"S": "F4:1 C5:1 A4:.5 Bb4:.5 C5:1", "A": "C4:1 F4:1 F4:1 G4:1",
     "T": "A3:1 A3:1 C4:1 E4:1", "B": "F2:2 F2:1 C2:1"},                        # bar 13
    {"S": "D5:1.5 C5:.5 Bb4:1 C5:1", "A": "F4:2 G4:1 E4:1",
     "T": "Bb3:2 D4:1 Bb3:1", "B": "Bb2:2 G2:1 C2:1"},                          # bar 14
    {"S": "A4:3 -:1", "A": "F4:3 -:1", "T": "C4:3 -:1", "B": "F2:3 -:1"},       # bar 15
]

# Registration: which stops each voice plays through, bar by bar (see pipes.py).
FLUE_CHORUS = ["Principal 8'", "Octave 4'", "Fifteenth 2'"]
REGISTRATION = (
    [{"S": ["Flageolet 2'"]}] * 2
    + [{v: ["Flageolet 2'", "Octave 4'"] for v in "SA"}] * 2
    + [{v: FLUE_CHORUS for v in "SATB"}] * 2
    + [{v: ["Gedackt 8'"] for v in "SATB"}] * 2
    + [{"S": ["Cornet V"], "A": ["Gedackt 8'"], "T": ["Gedackt 8'"], "B": ["Gedackt 8'"]}] * 2
    + [{"S": ["Trompette 8'"], "A": ["Principal 8'", "Octave 4'"], "T": ["Principal 8'", "Octave 4'"],
        "B": ["Subbass 16'", "Octave 8'"]}] * 2
    + [{**{v: FLUE_CHORUS + ["Mixture IV", "Trompette 8'"] for v in "SAT"},
        "B": ["Contrabass 32'", "Subbass 16'", "Octave 8'", "Posaune 16'"]}] * 3
)

# The journey: (first bar, numeral, title, what the chapter teaches, diagram).
CHAPTERS = [
    (0, "I", "A PIPE IS A WHISTLE",
     "Wind blows a thin sheet of air across the mouth. It flips in and out of the lip, and the air inside rings.",
     "jet"),
    (2, "II", "TWICE AS LONG, AN OCTAVE LOWER",
     "Double a pipe's length and its note falls an octave. A stop is named after the length of its lowest pipe.",
     "length"),
    (4, "III", "EIGHT FEET",
     "An 8-foot rank sounds the keys at their own pitch: its low C pipe is 8 ft (2.4 m) tall. 4' and 2' add octaves.",
     "feet"),
    (6, "IV", "STOPPED PIPES",
     "Cap a pipe and it sounds an octave lower, with only odd harmonics: a soft, hollow flute half as long.",
     "stopped"),
    (8, "V", "RANKS ARE HARMONICS",
     "The Cornet sounds pipes at 1, 2, 3, 4 and 5 times the pitch: tone built from harmonics, centuries before synths.",
     "harmonics"),
    (10, "VI", "REEDS",
     "In a reed pipe a brass tongue beats against a slot, like a clarinet. The cone above shapes its brassy voice.",
     "reed"),
    (12, "VII", "THIRTY-TWO FEET",
     "The lowest C of a 32-foot rank is 9.75 m tall and sounds 16 Hz: a note you feel in the floor as much as hear.",
     "wave"),
    (14, "VIII", "THE ROOM PLAYS TOO",
     "Stone walls and vaults keep the sound ringing for seconds. The building is the organ's largest pipe.",
     "room"),
]


def midi(name):
    """'Bb4' -> 70. Middle C (C4) is 60."""
    letter, rest = name[0], name[1:]
    shift = rest.count("#") - rest.count("b")
    return 12 * (int(rest.strip("#b")) + 1) + PITCH[letter] + shift


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def name_of(note):
    names = "C C# D Eb E F F# G Ab A Bb B".split()
    return f"{names[round(note) % 12]}{round(note) // 12 - 1}"


def notes():
    """Every written note as dict(bar, beat, beats, voice, key, start, end)."""
    out = []
    for bar, voices in enumerate(SCORE):
        for voice, line in voices.items():
            beat = 0.0
            for token in line.split():
                name, length = token.split(":")
                if name != "-":
                    start = (4 * bar + beat) * SECONDS_PER_BEAT
                    out.append(dict(bar=bar, beat=beat, beats=float(length), voice=voice, key=midi(name),
                                    start=start, end=start + float(length) * SECONDS_PER_BEAT))
                beat += float(length)
            assert abs(beat - 4) < 1e-9, f"bar {bar + 1}, voice {voice}: {beat} beats"
    return out


def chapter(frame):
    bar = (frame % FRAMES) // BAR
    return max(i for i, c in enumerate(CHAPTERS) if c[0] <= bar)


NOTES = notes()
