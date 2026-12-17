"""Latent Tide's score: every sound in the loop as a plain list of events.

Standard library only. synth.py turns these events into sound, and
latent_tide.py turns the same events into pictures, so every node that
lights up and every raindrop that lands does it exactly when you hear it.

The dream is part of the score too. constellation() says where each node
of the dreaming tower sits and on which beat it lifts out of the tide and
later dissolves, and rain() says where and when each bright drop lands.
Both the sound and the picture read them from here.

Change DEFAULTS, or pass flags to synth.py, to get a variant.
"""
import math
import random

# ------------------------------------------------------------------ settings

DEFAULTS = dict(
    seed=7,               # picks the rain: its notes, columns, depths and colors
    key="dorian",         # a name from KEYS below
)

SAMPLE_RATE = 48000
FPS = 30                  # pictures per second
FRAMES = 780              # 26.0 seconds, one seamless loop
LOOP = FRAMES / FPS
BPM = 120.0
BEAT = 60.0 / BPM         # 0.5 s
BAR = 4 * BEAT            # 2.0 s: thirteen bars make the loop
STEP = BEAT / 3           # a triplet eighth, 1/6 s, exactly five frames

# The four acts, in seconds: carrier sleep, constellation wake,
# electric-blue rain, and the fold back to stillness.
WAKE, RAIN, FOLD = 6.0, 13.0, 20.5

# Thirteen chords, one per bar. The last bar is the home chord again, so
# the loop flows straight back into the first.
KEYS = {
    "dorian": ["Dm9", "Bbmaj9", "Fmaj9", "Cadd9", "Dm9", "Bbmaj9", "G6/9",
               "Dm9", "Bbmaj9", "Fmaj9", "Cadd9", "Bbmaj9", "Dm9"],
    "lydian": ["Fmaj9", "G6/9", "Am9", "Fmaj9", "Fmaj9", "G6/9", "Dm9",
               "Am9", "G6/9", "Fmaj9", "Cadd9", "G6/9", "Fmaj9"],
    "minor9": ["F#m9", "Dmaj9", "Amaj9", "Eadd9", "F#m9", "Dmaj9", "Bm9",
               "F#m9", "Dmaj9", "Amaj9", "Eadd9", "Dmaj9", "F#m9"],
}

PITCH = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
         "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
         "A#": 10, "Bb": 10, "B": 11}

SHAPES = {"m9": (0, 3, 7, 10, 14), "maj9": (0, 4, 7, 11, 14),
          "add9": (0, 4, 7, 14), "6/9": (0, 4, 7, 9, 14)}


def total_samples():
    return FRAMES * SAMPLE_RATE // FPS


def parse(name):
    """'Bbmaj9' -> (10, (0, 4, 7, 11, 14)): a pitch class and its intervals."""
    root = name[:2] if name[:2] in PITCH else name[:1]
    return PITCH[root], SHAPES[name[len(root):]]


def tones(chord, low, high):
    """Every MIDI note from low to high that belongs to the chord."""
    pc, shape = chord
    classes = {(pc + i) % 12 for i in shape}
    return [m for m in range(low, high + 1) if m % 12 in classes]


def chord_at(chords, t):
    return chords[min(len(chords) - 1, int((t % LOOP) / BAR))]


def on_grid(t):
    """Snap a time to the nearest whole frame."""
    return round(t * FPS) / FPS


# ------------------------------------------------------------------ the dream

RINGS = [(0.4, 1.0), (1.5, 1.45), (2.6, 1.2), (3.5, 0.7)]   # height, radius
SPIN = 2 * math.pi / LOOP                                    # one turn a loop


def spin(t, group):
    """The tower's angle at time t. The core inside turns the other way, twice as fast."""
    return -2 * SPIN * t if group == "core" else SPIN * t + 0.35


def constellation():
    """The dreaming tower: four twisted rings of six nodes on a base node,
    a counter-turning octahedron at its core, and a spire. Each node gets
    the time it ignites (rising out of the tide just before) and the time
    it dissolves in the fold. Every time is on the five-frame grid."""
    nodes = [dict(pos=(0.0, -0.35, 0.0), group="base", on=WAKE, off=24.0)]
    for k, (y, r) in enumerate(RINGS):
        for j in range(6):
            a = 2 * math.pi * j / 6 + k * math.pi / 6
            on = WAKE + 2 * STEP * (j + 1) if k == 0 else WAKE + 1.0 + k + STEP * (j + 1)
            off = [23.0, 22.5, 22.0, 21.0][k] + (2 if k == 3 else 1) * STEP * j
            nodes.append(dict(pos=(r * math.cos(a), y, r * math.sin(a)), group="ring",
                              ring=k, on=on, off=off))
    core = [(1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1), (0, 1, 0), (0, -1, 0)]
    for j, (x, y, z) in enumerate(core):
        nodes.append(dict(pos=(0.55 * x, 2.05 + 0.6 * y, 0.55 * z), group="core",
                          on=11.0 + STEP * (j + 1), off=21.5 + STEP * j))
    nodes.append(dict(pos=(0.0, 4.4, 0.0), group="apex", on=12.5, off=FOLD))
    for i, n in enumerate(nodes):
        n["on"], n["off"] = on_grid(n["on"]), on_grid(n["off"])
        # Three warm memory nodes: the spire, the top of the core, one ring node.
        n["memory"] = n["group"] == "apex" or (n["group"] == "core" and n["pos"][1] > 2.3) \
            or (n.get("ring") == 1 and i == 1 + 6 + 2)
        # The spire and the top ring chime as they dissolve; the rest fade quietly.
        n["chime"] = n["group"] == "apex" or n.get("ring") == 3

    ring = lambda k, j: 1 + 6 * k + j % 6
    edges = [(0, ring(0, j)) for j in range(6)]
    for k in range(4):
        edges += [(ring(k, j), ring(k, j + 1)) for j in range(6)]
        if k < 3:
            edges += [(ring(k, j), ring(k + 1, j)) for j in range(6)]
            edges += [(ring(k, j + 1), ring(k + 1, j)) for j in range(6)]
    apex = len(nodes) - 1
    edges += [(ring(3, j), apex) for j in range(6)]
    c0 = 25
    pairs = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4),
             (0, 5), (1, 5), (2, 5), (3, 5)]
    edges += [(c0 + a, c0 + b) for a, b in pairs]
    return nodes, edges


def screen_x(node, t):
    """How far left (-1) or right (+1) a node is at time t, for panning."""
    x, _, z = node["pos"]
    a = spin(t, node["group"])
    return max(-1.0, min(1.0, (x * math.cos(a) + z * math.sin(a)) / 1.6))


def rain(rng, chords):
    """The bright drops of the third act, on the triplet grid: sparse at
    first, a downpour from 14 s, thinning out into the fold. Each drop's
    note comes from the chord of its bar, wandering up and down; its
    column follows the pitch, low to the left and high to the right."""
    drops = []
    walk = 6
    k = 0
    while True:
        t = RAIN + k * STEP
        k += 1
        if t > 21.6:
            break
        density = 0.22 if t < 14 else 0.7 if t < 18.5 else 0.4 if t < 20.5 else 0.16
        downbeat = abs(t / BAR - round(t / BAR)) < 1e-6
        if not (downbeat or t == RAIN or rng.random() < density):
            continue
        pool = tones(chord_at(chords, t), 74, 93)
        count = 2 if (14 <= t < 19 and rng.random() < 0.14) else 1
        for c in range(count):
            steps = [-2, -1, -1, 1, 1, 2, 3, -3]
            if walk >= len(pool) - 2:
                steps = [-1, -2, -3, -4]          # turn back from the top
            elif walk <= 1:
                steps = [1, 2, 3, 4]              # and from the bottom
            walk = max(0, min(len(pool) - 1, walk + rng.choice(steps)))
            midi = pool[walk] if c == 0 else pool[max(0, walk - 3)]
            x = int(round(4 + (midi - 74) / 19 * 44 + rng.uniform(-3, 3)))
            gold = 0.35 if t >= 19.5 else 0.08
            hue = rng.choices(["cyan", "sapphire", "violet", "gold"],
                              [0.55, 0.22, 0.15, gold])[0]
            drops.append(dict(t=on_grid(t), midi=midi, x=max(3, min(50, x)),
                              row=38 + int(rng.random() ** 0.8 * 12),
                              vel=(0.85 if downbeat else 0.55) + 0.35 * rng.random(),
                              hue=hue))
    return drops


# ------------------------------------------------------------------ the score

def compose(**overrides):
    """Returns the settings, the chords, every sound event and the story
    (the tower, the rain and the pings) that the picture follows."""
    s = dict(DEFAULTS)
    s.update({k: v for k, v in overrides.items() if v is not None})
    rng = random.Random(s["seed"])
    chords = [parse(name) for name in KEYS[s["key"]]]
    tonic = chords[0][0]
    events = []

    def add(t, voice, midi, vel=1.0, pan=0.0, **extra):
        events.append(dict(t=t, voice=voice, midi=midi, vel=vel, pan=pan, **extra))

    # The carrier: one low hum under the whole loop.
    add(0.0, "carrier", 36 + (tonic - 0) % 12, 1.0)

    # The pad: a warm chord every bar, softer while the rain falls.
    for b, chord in enumerate(chords):
        t = b * BAR
        level = 0.85 if t < WAKE else 0.95 if t < RAIN else 0.7 if t < FOLD else 0.85
        root = 46 + (chord[0] - 10) % 12
        add(t, "pad", [root + i for i in chord[1]], level, dur=BAR)

    # Pings: one crystalline note on every breath of the sleeping tide.
    pings = [0.0, 2.0, 4.0, 22.0, 24.0]
    for i, t in enumerate(pings):
        top = tones(chord_at(chords, t), 79, 88)
        add(t, "ping", top[-1 - i % 2], 0.8, (-0.25, 0.25)[i % 2])

    # Constellation wake: each node chimes as it ignites, a glass note from
    # the chord of its bar with a quiet fifth above. Memory nodes ring a
    # warm bell instead.
    nodes, edges = constellation()
    for i, n in enumerate(nodes):
        t = n["on"]
        pool = tones(chord_at(chords, t), 62, 93)
        if n["memory"]:
            add(t, "memory", tones(chord_at(chords, t), 62, 74)[0], 0.9, screen_x(n, t))
            continue
        if n["group"] == "base":
            midi = pool[0]
        elif n["group"] == "core":
            midi = [m for m in pool if m >= 79][[0, 1, 2, 1, 3, 2][i % 6]]
        else:
            start = [m for m in pool if m >= 64 + 4 * n["ring"]]
            midi = start[[0, 1, 2, 3, 2, 4][(i - 1) % 6]]
        add(t, "glass", midi, 0.8, screen_x(n, t))
        add(t, "glass", midi + 7, 0.28, -screen_x(n, t))

    # Electric-blue rain: one crystalline pluck per bright drop, panned to
    # where it lands.
    drops = rain(rng, chords)
    for d in drops:
        add(d["t"], "pluck", d["midi"], d["vel"], (d["x"] - 27) / 27 * 0.8)

    # The swell under the rain: a warm bass and a choir wash.
    for b, chord in enumerate(chords):
        t = b * BAR
        root = 36 + (chord[0] - 0) % 12
        if 6 <= b <= 11:
            add(t, "bass", root, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.55, 1.0, 1.0, 1.0, 0.9, 0.45][b])
        elif 3 <= b <= 5:
            add(t, "bass", root, 0.3)
        if 7 <= b <= 10:
            add(t, "choir", [root + 12 + i for i in chord[1][:4]], [0.7, 1.0, 1.0, 0.8][b - 7], dur=BAR)

    # The fold: the spire and the top ring chime softly, falling, as they dissolve.
    for n in nodes:
        if n["chime"]:
            pool = tones(chord_at(chords, n["off"]), 62, 86)
            step = sum(1 for m in nodes if m["chime"] and m["off"] < n["off"])
            add(n["off"], "glass", pool[max(0, len(pool) - 2 - step)], 0.45, screen_x(n, n["off"]))

    events.sort(key=lambda e: (e["t"], e["voice"]))
    story = dict(nodes=nodes, edges=edges, drops=drops, pings=pings)
    return s, chords, events, story
