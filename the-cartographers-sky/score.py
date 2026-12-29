"""The Cartographer's Sky: the shared score.

Picture and sound both read their timing from this file, so every star
lands on its note. Standard library only.

    python score.py      # print the timeline
"""
import math

FPS = 30
BPM = 80
BEAT = 60.0 / BPM          # 0.75 s
BAR = 4 * BEAT             # 3.0 s
BARS = 20
LOOP = BARS * BAR          # 60.0 s
FRAMES = int(LOOP * FPS)   # 1800, the v0.4 maximum
SAMPLE_RATE = 48000

# The chart's drawing field in cells. The same field is used on the desk and
# in the window, so lining the two up is a pure translation.
FIELD_W, FIELD_H = 97, 17

# Top-left cell of the field on the desk and, once aligned, in the sky.
DESK = (31, 25)
SKY = (31, 3)

# Timeline in seconds.
QUILL_OUT = 1.5
PLOT_START = 3.0
PLOT_STEP = BEAT
INK_START = 21.0
INK_SPAN = 6.0             # two bars per constellation
INK_END = INK_START + 3 * INK_SPAN   # 39.0
LIFT_START = 39.75
ALIGN = 45.0               # the chart meets the sky, star for star
HOLD_END = 51.0            # six seconds of everything shining
LOWER_END = 55.5
FADE_END = 58.5


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ramp(t, a, b):
    return clamp((t - a) / (b - a))


def ease(x):
    """Smootherstep easing: no jolt at either end."""
    x = clamp(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def ease_io(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


# Three invented constellations. Positions are (column, row) in the field.
# A row is twice as tall as a column is wide, so a step of (2, 1) is 45
# degrees. Slopes are chosen to rasterise cleanly. Star 0 leads each figure.
CONSTELLATIONS = [
    dict(name="The Kite", color=(255, 188, 92), layer="harp",
         stars=[(13, 2), (23, 7), (13, 12), (3, 7), (19, 15), (25, 15)],
         path=[(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (2, 4), (4, 5)]),
    dict(name="The Sailboat", color=(104, 204, 255), layer="cello",
         stars=[(45, 2), (54, 11), (45, 11), (60, 11), (52, 15), (40, 15), (32, 11)],
         path=[(0, 1), (1, 2), (2, 0), (2, 6), (6, 5), (5, 4), (4, 3), (3, 1)]),
    dict(name="The Crown", color=(255, 138, 168), layer="strings",
         stars=[(80, 3), (85, 8), (93, 4), (93, 13), (67, 13), (67, 4), (75, 8)],
         path=[(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 0)]),
]


def seg_len(a, b):
    return math.hypot(b[0] - a[0], 2 * (b[1] - a[1]))


def build():
    """Turn the constellations into timed stars and ink strokes."""
    stars, strokes = [], []
    k = 0
    for ci, c in enumerate(CONSTELLATIONS):
        for si, (x, y) in enumerate(c["stars"]):
            lead = si == 0
            # Hollow outlines while plotting; filled forms when they shine.
            # One star per beat, with a beat's rest between figures.
            stars.append(dict(c=ci, i=si, x=x, y=y, t=PLOT_START + (k + ci) * PLOT_STEP, lead=lead,
                              plot="☆" if lead or si % 3 == 1 else "✧",
                              shine="★" if lead else "✦✴❖"[(si + ci) % 3]))
            k += 1
        t0 = INK_START + ci * INK_SPAN
        draw = INK_SPAN - 2 * BEAT      # two beats of flourish after each figure
        total = sum(seg_len(c["stars"][a], c["stars"][b]) for a, b in c["path"])
        acc = 0.0
        for a, b in c["path"]:
            pa, pb = c["stars"][a], c["stars"][b]
            L = seg_len(pa, pb)
            strokes.append(dict(c=ci, a=pa, b=pb, t0=t0 + draw * acc / total,
                                t1=t0 + draw * (acc + L) / total))
            acc += L
        c["t0"], c["done"] = t0, t0 + draw
    return stars, strokes


STARS, STROKES = build()


def _lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def chart_origin(t):
    """Top-left cell of the chart as it rises to the sky and comes home."""
    if t < HOLD_END:
        return _lerp(DESK, SKY, ease(ramp(t, LIFT_START, ALIGN)))
    return _lerp(SKY, DESK, ease(ramp(t, HOLD_END + .75, LOWER_END)))


def glow(t):
    """How strongly the chart shines."""
    return ease_io(ramp(t, INK_END - 1.5, ALIGN)) * (1 - ease_io(ramp(t, HOLD_END, LOWER_END)))


def veil(t):
    """How solid the vellum border is. It thins to a glow while aligned."""
    return 1 - .45 * (ease_io(ramp(t, ALIGN, ALIGN + 1.5)) - ease_io(ramp(t, HOLD_END - .5, HOLD_END + .75)))


def ink_left(t):
    """The ink fades from the chart once it is home again."""
    return 1 - ease_io(ramp(t, LOWER_END, FADE_END))


# The sky drifts slowly leftward all night. It eases to a stop while the chart is
# aligned and then carries on in the same direction.
SKY_TRAVEL = 24   # cells per loop; the faint background stars repeat at this spacing


def _sky_table(n=6000):
    def speed(t):
        return 1 - ease_io(ramp(t, ALIGN - 3, ALIGN)) + ease_io(ramp(t, HOLD_END, HOLD_END + 3))
    acc, tab = 0.0, [0.0]
    for i in range(n):
        acc += speed((i + .5) * LOOP / n)
        tab.append(acc)
    zero = tab[int(ALIGN / LOOP * n)]
    return [(v - zero) / acc * SKY_TRAVEL for v in tab]


_SKY = _sky_table()


def sky_shift(t):
    """Cells travelled since alignment; negative beforehand."""
    f = (t % LOOP) / LOOP * 6000
    i = int(f)
    return _SKY[i] + (_SKY[i + 1] - _SKY[i]) * (f - i)


# ---------------------------------------------------------------- harmony
# D major. (bass note, chord tones) as MIDI numbers, one chord per bar.
D = (38, [62, 66, 69, 73])
Bm = (35, [59, 62, 66, 69])
G = (43, [59, 62, 66, 67])
A = (45, [61, 64, 69, 71])
Em = (40, [59, 62, 64, 67])
CHORDS = [D,                        # 0      opening
          D, Bm, G, A, D, A,        # 1-6    plotting
          G, D, Em, Bm, G, A,       # 7-12   inking
          Bm, A,                    # 13-14  the lift
          D, G,                     # 15-16  the payoff
          Em, G, A]                 # 17-19  home again; A leads back to D
assert len(CHORDS) == BARS


def chord_at(t):
    return CHORDS[int(t // BAR) % BARS]


def plot_note(star):
    """Higher stars sing higher, always on a tone of the current chord."""
    tones = sorted(chord_at(star["t"])[1])
    scale = [n + 12 for n in tones] + [n + 24 for n in tones[:3]]
    return scale[int(round((1 - star["y"] / FIELD_H) * 6))]


if __name__ == "__main__":
    print(f"{FRAMES} frames, {LOOP:.0f} s at {BPM} BPM, {len(STARS)} stars")
    print(f"plotting {STARS[0]['t']:.2f}-{STARS[-1]['t']:.2f} s")
    for c in CONSTELLATIONS:
        print(f"{c['name']:13s} inked {c['t0']:.2f}-{c['done']:.2f} s, adds {c['layer']}")
    print(f"lift {LIFT_START}, aligned {ALIGN}-{HOLD_END}, home {LOWER_END}")
