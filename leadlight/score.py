"""The shared clock: everything that happens in Leadlight, and when.

glass.py (the picture) and sound.py (the music) both read this file, so a note
and the pane it lights can never drift apart. Standard library only.

The music is a barcarolle, a boat song: six eighth notes to a bar, rocking in
two groups of three. Twenty-four bars of 2.5 seconds make one minute, and the
last chord leans back into the first, so the loop has no seam.
"""

COLS, ROWS = 90, 80            # 9:16 on the player's 9 x 18 pixel cells
FPS, SECONDS = 30, 60
FRAMES = FPS * SECONDS
BAR = 2.5                      # seconds
EIGHTH = BAR / 6

# One day in one minute. The sky wheel makes exactly one turn.
DAWN, NOON, DUSK, MIDNIGHT = 0.0, 15.0, 30.0, 45.0

# The leap sits on bar lines: out of the water on bar 19, back in on bar 20.
BREACH, APEX, SPLASH = 45.0, 46.25, 47.5

NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    """'F#5' -> 78. Middle C (C4) is 60."""
    accidental = name.count("#") - name.count("b")
    return 12 * (int(name[-1]) + 1) + NAMES[name[0]] + accidental


# Bass note, then the chord the harp rocks through, one entry per bar.
CHORDS = [
    ("D2", "D3 A3 D4 F#4"), ("C#2", "E3 A3 C#4 E4"), ("B1", "F#3 B3 D4 F#4"), ("G1", "G3 B3 D4 G4"),
    ("D2", "D3 A3 D4 F#4"), ("F#2", "F#3 A3 C#4 F#4"), ("G1", "G3 B3 D4 G4"), ("A1", "E3 A3 C#4 E4"),
    ("B1", "F#3 B3 D4 F#4"), ("G1", "G3 B3 D4 G4"), ("F#2", "D3 A3 D4 F#4"), ("A1", "E3 A3 C#4 E4"),
    ("E2", "E3 B3 E4 G4"), ("B1", "F#3 B3 D4 F#4"), ("G1", "G3 B3 D4 G4"), ("A1", "E3 A3 C#4 E4"),
    # Midnight: G minor clouds over, then B flat major, a chord from outside
    # the key, holds the whale in the air until D major catches it.
    ("B1", "F#3 B3 D4 F#4"), ("G1", "G3 Bb3 D4 E4"), ("Bb1", "F3 Bb3 D4 A4"), ("D2", "D3 A3 D4 F#4"),
    ("G1", "G3 B3 D4 G4"), ("F#2", "D3 A3 D4 F#4"), ("E2", "E3 B3 D4 G4"), ("A1", "E3 A3 D4 E4"),
]

# The tune: "note:eighths" per bar, "-" for a rest.
MELODY = """
D5:3 A5:2 G5:1 | E5:3 C#5:3 | D5:3 F#5:2 E5:1 | B4:6 |
D5:3 A5:2 B5:1 | A5:3 F#5:3 | G5:2 F#5:1 E5:2 D5:1 | E5:6 |
F#5:2 G5:1 F#5:2 D5:1 | B4:3 D5:3 | A5:3 F#5:2 D5:1 | E5:5 -:1 |
G5:3 B5:2 A5:1 | F#5:6 | E5:2 D5:1 B4:3 | C#5:3 E5:3 |
-:3 F#5:3 | D5:3 E5:3 | F5:3 A5:3 | D6:6 |
B5:3 A5:2 G5:1 | F#5:3 D5:3 | E5:2 F#5:1 G5:3 | E5:3 -:3
"""

# Which chord tone each eighth note plays: up and back, like a small swell.
ROCKING = (0, 1, 2, 3, 2, 1)


def melody():
    """[(start seconds, length seconds, MIDI pitch), ...]"""
    notes = []
    for bar, text in enumerate(MELODY.replace("\n", " ").split("|")):
        t = bar * BAR
        for item in text.split():
            name, eighths = item.split(":")
            if name != "-":
                notes.append((t, int(eighths) * EIGHTH, midi(name)))
            t += int(eighths) * EIGHTH
    return notes


def harp():
    notes = []
    for bar, (_, chord) in enumerate(CHORDS):
        tones = [midi(n) for n in chord.split()]
        for i, pick in enumerate(ROCKING):
            # The harp holds its breath while the whale is in the air.
            if bar == 18 and i > 0:
                continue
            notes.append((bar * BAR + i * EIGHTH, EIGHTH, tones[pick]))
    return notes


def bass():
    return [(bar * BAR, BAR, midi(root)) for bar, (root, _) in enumerate(CHORDS)]


if __name__ == "__main__":
    print(f"{len(CHORDS)} bars, {FRAMES} frames, {len(melody())} melody notes, {len(harp())} harp notes")
    assert len(CHORDS) * BAR == SECONDS
    assert abs(sum(int(x.split(':')[1]) for x in MELODY.replace('|', ' ').split()) * EIGHTH - SECONDS) < 1e-6
