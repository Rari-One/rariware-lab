"""The Weight of Air. Each row is one bar of 4/4. A colon gives duration in beats."""
from dataclasses import dataclass

BEAT = 0.9
FPS = 10
RATE = 48000
# Right hand, inner voice, left hand, pedal. A dash is a rest.
BARS = [
    ("D4:1 A4:1 G4:1.5 E4:.5", "-:4", "F3:2 E3:2", "D2:4"),
    ("F4:2 E4:.5 D4:.5 C4:1", "A3:3 G3:1", "D3:4", "F2:2 C2:2"),
    ("D4:1 A4:1 B4:1 G4:1", "B3:2 D4:2", "G3:2 F3:2", "G2:3 E2:1"),
    ("E4:3 -:1", "C#4:2 B3:1 A3:1", "E3:2 G3:2", "A2:2 A1:2"),
    ("A4:1 E5:1 D5:1.5 B4:.5", "F4:2 G4:1 F4:1", "A3:1 D4:1 C4:1 A3:1", "D2:4"),
    ("C5:1.5 A4:.5 G4:1 E4:1", "E4:2 D4:1 C4:1", "G3:2 A3:1 G3:1", "C2:3 E2:1"),
    ("F4:.5 G4:.5 A4:1 D5:1 C5:1", "D4:1 F4:1 G4:2", "A3:2 B3:2", "F2:2 G2:2"),
    ("B4:2 A4:1 -:1", "G4:1 E4:1 F4:1 E4:1", "D4:2 C#4:2", "G2:2 A2:2"),
    ("D5:1 A5:1 G5:1.5 E5:.5", "A4:1 D5:1 C5:1 A4:1", "F3:1 A3:1 D4:2", "D2:3 C2:1"),
    ("F5:2 E5:.5 D5:.5 C5:1", "D5:1 C5:1 A4:2", "Bb3:2 G3:2", "Bb1:2 F2:2"),
    ("D5:.5 E5:.5 F5:1 E5:1 D5:1", "B4:2 C5:1 B4:1", "G3:1 D4:1 E4:1 G3:1", "G2:2 E2:2"),
    ("C#5:2 E5:1 -:1", "A4:1 G4:1 E4:2", "E3:1 B3:1 A3:1 G3:1", "A1:4"),
    ("D5:1 A4:1 G4:1.5 E4:.5", "F4:2 E4:2", "A3:2 G3:2", "D2:4"),
    ("F4:2 G4:1 B4:1", "D4:2 E4:2", "A3:2 G3:2", "F2:2 G2:2"),
    ("A4:1 G4:1 E4:1 C#4:1", "E4:2 C#4:1 A3:1", "G3:2 E3:2", "A2:2 A1:2"),
    ("D4:2 -:2", "A3:2 -:2", "F3:2 -:2", "D2:2 -:2"),
]
SECTIONS = ("I   TIMBER", "II   TIN", "III   THE FULL HEIGHT", "IV   STONE")

@dataclass(frozen=True)
class Note:
    beat: float
    length: float
    pitch: int
    name: str
    voice: int
    bar: int

def pitch(name):
    semitone = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    accidental = name[1:-1]
    return 12 * (int(name[-1]) + 1) + semitone + {"": 0, "b": -1, "#": 1}[accidental]

def read_score():
    notes = []
    for bar, parts in enumerate(BARS):
        for voice, part in enumerate(parts):
            offset = 0
            for token in part.split():
                name, duration = token.split(":")
                length = float(duration)
                if name != "-":
                    notes.append(Note(4 * bar + offset, length, pitch(name), name, voice, bar))
                offset += length
            assert offset == 4, (bar, voice)
    return notes

NOTES = read_score()
SECONDS = len(BARS) * 4 * BEAT
