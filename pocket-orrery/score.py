"""Shared orbital geometry and musical score for Pocket Orrery.

Both the picture (orrery.py) and the sound (sound.py) read from this module
so every chime, chord change, and escapement tick happens on the exact frame
a planet crosses a brass meridian node or aligns in syzygy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Visual grid: 120 x 40 cells (9:18 aspect per cell -> 1080 x 720 px, 3:2).
# In Braille (2 x 4 dots per cell), that is a 240 x 160 square-dot canvas.
COLS = 120
ROWS = 40
FPS = 24
SECONDS = 24
FRAMES = FPS * SECONDS  # 576 frames -> exact 24-second seamless loop
SAMPLE_RATE = 48_000
TOTAL_SAMPLES = SAMPLE_RATE * SECONDS  # 1,152,000 stereo pairs

# 80 BPM -> 0.75 s per beat, 3.0 s per 4/4 bar, 8 bars = 24.0 s.
BPM = 80
BEAT_SEC = 60.0 / BPM

# 3D isometric tilt for the tabletop orrery (vertical foreshortening).
TILT = 0.50

# D Lydian frequencies (Hz): D, E, F#, G#, A, B, C# across octaves.
# Lydian's raised fourth (G#) gives clockwork and astronomical pieces a
# bright, weightless harmonic shimmer.
NOTE_HZ: dict[str, float] = {
    "G2": 98.00, "A2": 110.00, "B2": 123.47,
    "D3": 146.83, "E3": 164.81, "F#3": 185.00, "G#3": 207.65, "A3": 220.00, "B3": 246.94, "C#4": 277.18,
    "D4": 293.66, "E4": 329.63, "F#4": 369.99, "G#4": 415.30, "A4": 440.00, "B4": 493.88, "C#5": 554.37,
    "D5": 587.33, "E5": 659.25, "F#5": 739.99, "G#5": 830.61, "A5": 880.00, "B5": 987.77, "C#6": 1108.73,
    "D6": 1174.66,
}

# Four 6-second harmonic regions driven by the outer planet's 4 quadrants.
CHORDS: list[tuple[str, tuple[str, ...]]] = [
    ("Dmaj7#11", ("D3", "A3", "F#4", "G#4", "C#5")),
    ("Aadd9",    ("A2", "E3", "B3",  "C#4", "E4")),
    ("Bm9",      ("B2", "F#3", "A3", "C#4", "D4")),
    ("Gmaj7#11", ("G2", "D3", "F#3", "B3",  "C#4")),
]


@dataclass(frozen=True)
class Planet:
    """One brass-mounted body on a circular orbit with integer loop revolutions."""
    name: str
    radius: float          # Orbital radius in Braille dots
    revolutions: int       # Exact integer orbits per 24 s loop -> seamless wrap
    body_radius: float     # Visual radius in Braille dots
    color: tuple[int, int, int]
    trail_color: tuple[int, int, int]
    has_ring: bool = False


# Exact integer revolution ratios (4 : 2 : 1) mean all three planets start
# aligned on the East meridian (t = 0 s) and meet again in Grand Opposition
# across the Sun at the midpoint (t = 12 s).
PLANETS: tuple[Planet, ...] = (
    Planet("Mercury", radius=33.0, revolutions=4, body_radius=3.2,
           color=(244, 152, 92), trail_color=(148, 82, 46)),
    Planet("Terra",   radius=61.0, revolutions=2, body_radius=4.6,
           color=(86, 214, 206), trail_color=(36, 108, 114)),
    Planet("Saturn",  radius=92.0, revolutions=1, body_radius=5.8,
           color=(246, 218, 148), trail_color=(138, 114, 68), has_ring=True),
)

MOON_ORBIT_RADIUS = 12.5
MOON_REVOLUTIONS = 8  # Exact integer revolutions per loop around Terra


@dataclass(frozen=True)
class Event:
    """A synchronized audio-visual moment."""
    time: float
    kind: str       # "celesta", "harp", "moon", "syzygy", "tick"
    freq: float
    pan: float      # -1.0 (left) to +1.0 (right)
    gain: float
    decay: float
    planet: str = ""


def planet_angle(planet: Planet, t: float) -> float:
    """Orbital angle in radians at time t (0 = East meridian)."""
    return (2.0 * math.pi * planet.revolutions * t) / SECONDS


def planet_xy(planet: Planet, t: float) -> tuple[float, float, float]:
    """Return (dx, dy, depth) relative to the Sun in Braille dot units."""
    ang = planet_angle(planet, t)
    dx = math.cos(ang) * planet.radius
    dy = math.sin(ang) * planet.radius * TILT
    depth = math.sin(ang)  # < 0 behind Sun, > 0 in front of Sun
    return dx, dy, depth


def moon_xy(t: float) -> tuple[float, float, float]:
    """Epicyclic position of Terra's silver moon relative to the Sun."""
    tx, ty, td = planet_xy(PLANETS[1], t)
    ang = (2.0 * math.pi * MOON_REVOLUTIONS * t) / SECONDS + math.pi * 0.5
    mx = tx + math.cos(ang) * MOON_ORBIT_RADIUS
    my = ty + math.sin(ang) * MOON_ORBIT_RADIUS * TILT
    return mx, my, td + 0.05 * math.sin(ang)


def build_events() -> list[Event]:
    """Derive every musical event directly from the orbital geometry."""
    events: list[Event] = []

    # 1. Inner planet (Mercury): crosses the 4 brass meridians 16 times/loop
    #    (every 1.5 s) -> glass celesta plucks panned to its screen X position.
    mercury_melody = [
        "F#5", "A5", "C#6", "G#5",
        "E5",  "B5", "A5",  "F#5",
        "D5",  "F#5", "A5", "B5",
        "G#5", "F#5", "E5", "C#5",
    ]
    for i in range(16):
        t = i * 1.5
        dx, _, _ = planet_xy(PLANETS[0], t)
        pan = max(-0.85, min(0.85, dx / 92.0))
        events.append(Event(t, "celesta", NOTE_HZ[mercury_melody[i]], pan, 0.24, 1.35, "Mercury"))

    # 2. Middle planet (Terra): crosses the 4 meridians 8 times/loop (every 3.0 s)
    #    -> warm plucked harp intervals anchored to the current chord.
    terra_notes = ["D4", "A4", "E4", "C#5", "F#4", "D5", "B4", "G#4"]
    for i in range(8):
        t = i * 3.0
        dx, _, _ = planet_xy(PLANETS[1], t)
        pan = max(-0.85, min(0.85, dx / 92.0))
        events.append(Event(t, "harp", NOTE_HZ[terra_notes[i]], pan, 0.26, 2.2, "Terra"))

    # 3. Silver moon: chimes softly on the off-beat (every 1.5 s, offset +0.75 s)
    #    as it sweeps across Terra's local meridian.
    moon_notes = [
        "A5", "D6", "B5", "A5", "C#6", "E5", "G#5", "A5",
        "F#5", "B5", "D6", "C#6", "A5", "G#5", "F#5", "E5",
    ]
    for i in range(16):
        t = i * 1.5 + 0.75
        mx, _, _ = moon_xy(t)
        pan = max(-0.9, min(0.9, mx / 100.0))
        events.append(Event(t, "moon", NOTE_HZ[moon_notes[i]], pan, 0.13, 0.95, "Moon"))

    # 4. Grand Syzygy alignments at t = 0.0 s (Conjunction) and t = 12.0 s (Opposition)
    #    -> luminous brass-bell chord swell across the stereo field.
    for t, chord_notes in (
        (0.0,  ("D4", "F#4", "A4", "C#5", "G#5")),
        (12.0, ("B3", "F#4", "A4", "C#5", "D5")),
    ):
        for idx, note in enumerate(chord_notes):
            pan = -0.55 + 0.275 * idx
            events.append(Event(t, "syzygy", NOTE_HZ[note], pan, 0.14, 3.6, "Syzygy"))

    # 5. Central brass escapement: gentle clockwork tick on every beat (32/loop).
    for i in range(32):
        t = i * BEAT_SEC
        accent = 1.0 if (i % 4 == 0) else 0.55
        pan = -0.18 if (i % 2 == 0) else 0.18
        freq = 1760.0 if (i % 2 == 0) else 1480.0
        events.append(Event(t, "tick", freq, pan, 0.08 * accent, 0.032, "Escapement"))

    events.sort(key=lambda e: e.time)
    return events


EVENTS: tuple[Event, ...] = tuple(build_events())


def print_score() -> None:
    """Print the synchronized event schedule for learners inspecting score.py."""
    print(f"Pocket Orrery — {SECONDS}s seamless loop @ {FPS} fps ({FRAMES} frames), {BPM} BPM, D Lydian")
    print(f"Total synchronized events: {len(EVENTS)}")
    for ev in EVENTS:
        if ev.kind == "tick":
            continue
        frame = int(round(ev.time * FPS)) % FRAMES
        print(f"  t={ev.time:5.2f}s (frame {frame:3d})  {ev.kind:7s}  {ev.planet:8s}  {ev.freq:7.2f} Hz  pan={ev.pan:+.2f}")


if __name__ == "__main__":
    print_score()
