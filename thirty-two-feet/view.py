"""Thirty-Two Feet — the frame. The world, the diagram, the captions and a scale ruler.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Every frame asks the score which pipes are speaking, lights those pipes in the
case, draws the chapter's diagram, and writes the lesson along the bottom.
A ruler in the corner always shows how big things are at the current zoom.

Preview a still in a 24-bit color terminal:  python view.py [frame]
"""
import sys

import numpy as np

import diagrams
from pipes import STOPS, sounding
from score import BAR, BARS, CHAPTERS, FRAMES, REGISTRATION, chapter
from world import (FEATURED, PIPES, W, H, Canvas, camera, draw_building, draw_case, draw_chamade, draw_console,
                   draw_cornet, draw_featured, draw_pipe)

BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)
BG = np.array([8, 8, 14], float)
GOLD = np.array([255, 214, 120.])
INK = np.array([200, 210, 225.])
DIM = np.array([104, 112, 136.])

# Which display rank lights up for each stop that is speaking.
SHOWN_ON = {"Flageolet 2'": "Flageolet 2'", "Fifteenth 2'": "Flageolet 2'", "Octave 4'": "Octave 4'",
            "Principal 8'": "Principal 8'", "Octave 8'": "Principal 8'", "Gedackt 8'": "Gedackt 8'",
            "Subbass 16'": "Subbass 16'", "Contrabass 32'": "Contrabass 32'"}
RANGES = {"Trompette 8'": (36, 60)}
for p in PIPES:
    lo, hi = RANGES.get(p["stop"], (999, 0))
    RANGES[p["stop"]] = (min(lo, p["key"]), max(hi, p["key"]))


def fold(key, stop):
    """Bring a key into the range of pipes on show, by octaves."""
    lo, hi = RANGES[stop]
    while key > hi:
        key -= 12
    while key < lo:
        key += 12
    return key


def frame(n):
    cx, cy, s = camera(n)
    c = Canvas(cx, cy, s)
    speaking = sounding(n)
    lit = {}
    for stop, notes in speaking.items():
        shown = SHOWN_ON.get(stop)
        if shown:
            lit.setdefault(shown, set()).update(fold(k, shown) for k, _, _ in notes)

    draw_building(c)
    draw_case(c)
    for p in PIPES:
        draw_pipe(c, p, 1.0 if p["key"] in lit.get(p["stop"], ()) else 0.0, n)
    draw_chamade(c, {fold(k, "Trompette 8'") for k, _, _ in speaking.get("Trompette 8'", [])})
    cornet = diagrams.melody(speaking, "Cornet V")
    draw_cornet(c, cornet[0] if cornet else 69, [1.0 if cornet else 0.0] * 5)
    draw_console(c, n)
    draw_featured(c, n, any(k == FEATURED["key"] for k, _, _ in speaking.get("Flageolet 2'", [])))

    kind = CHAPTERS[chapter(n)][4]
    texts = diagrams.draw(kind, c, n, speaking)
    return cells(c, n, s, speaking, texts)


def write(solid, paint, row, col, text, color):
    for k, ch in enumerate(text):
        if 0 <= col + k < W and 0 <= row < H:
            solid[row, col + k] = ord(ch)
            paint[row, col + k] = np.clip(color, 0, 255)


def ruler(scale):
    """A scale bar of a round length between 6 and 22 cells long."""
    for metres, label in ((0.01, "1 cm"), (0.02, "2 cm"), (0.05, "5 cm"), (0.1, "10 cm"), (0.2, "20 cm"),
                          (0.5, "50 cm"), (1, "1 m"), (2, "2 m"), (5, "5 m"), (10, "10 m")):
        cells_long = metres * scale / 2
        if 6 <= cells_long <= 22:
            return "├" + "─" * int(round(cells_long - 2)) + "┤ " + label
    return ""


def cells(c, n, scale, speaking, texts):
    """Fold the dots into Braille cells, then add the panel frame and all the words."""
    l = c.lit.reshape(H, 4, W, 2)
    bits = (l * BITS[None, :, None, :]).sum(axis=(1, 3))
    count = np.maximum(1, l.sum(axis=(1, 3)))
    rgb = (c.ink * c.lit[..., None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3)) / count[..., None]
    ch = np.where(bits > 0, 0x2800 + bits, 32).astype(np.uint16)
    solid = np.zeros((H, W), np.uint16)
    paint = np.zeros((H, W, 3))
    solid[0] = 32
    solid[H - 2:] = 32

    # Header and the stops that are drawn.
    write(solid, paint, 0, 2, "T H I R T Y - T W O   F E E T", GOLD * 0.85)
    bar = (n // BAR) % BARS
    stops = sorted({s for voices in REGISTRATION[bar].values() for s in voices}, key=lambda s: (-STOPS[s]["feet"], s))
    where = f"bar {bar + 1:2d} of {BARS}  ·  F major  ·  60 BPM"
    write(solid, paint, 0, W - 2 - len(where), where, DIM)

    # The diagram panel, framed.
    r0, c0, rows, cols = diagrams.ROW0, diagrams.COL0, diagrams.ROWS, diagrams.COLS
    write(solid, paint, r0, c0, "╭" + "─" * (cols - 2) + "╮", DIM)
    for r in range(r0 + 1, r0 + rows - 1):
        write(solid, paint, r, c0, "│", DIM)
        write(solid, paint, r, c0 + cols - 1, "│", DIM)
    write(solid, paint, r0 + rows - 1, c0, "╰" + "─" * (cols - 2) + "╯", DIM)
    for row, col, words, color in texts:
        write(solid, paint, r0 + row, c0 + col, words[:cols - col - 1], color)

    # The lesson along the bottom.
    i = chapter(n)
    _, numeral, title, lesson, _ = CHAPTERS[i]
    heading = f"{numeral} · {title}"
    write(solid, paint, H - 2, 2, heading, GOLD)
    drawn = "stops:  " + "  ·  ".join(stops)
    if len(drawn) > W - len(heading) - 8:
        drawn = f"full organ: {len(stops)} stops, from {stops[0]} to {stops[-1]}"
    write(solid, paint, H - 2, W - 2 - len(drawn), drawn, INK * 0.8)
    write(solid, paint, H - 1, 2, lesson, INK)
    write(solid, paint, H - 3, 2, ruler(scale), DIM)

    ch = np.where(solid > 0, solid, ch)
    rgb = np.where((solid > 0)[..., None], paint, rgb)
    # Fade in from dark at the start of the loop, and out again at its end.
    fade = min(1.0, (n + 1) / 12, (FRAMES - n) / 20)
    return ch, np.clip(rgb * fade, 0, 255).round().astype(np.uint8)


def image(n):
    """One frame in the player's five-byte cells: UTF-16 code unit, then RGB."""
    ch, rgb = frame(n)
    out = np.zeros((H, W), dtype=[("c", "<u2"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
    out["c"], out["r"], out["g"], out["b"] = ch, rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return out.tobytes()


if __name__ == "__main__":
    ch, rgb = frame(int(sys.argv[1]) % FRAMES if len(sys.argv) > 1 else 30)
    back = "\x1b[48;2;%d;%d;%dm" % tuple(BG.astype(int))
    for r in range(H):
        print(back + "".join("\x1b[38;2;%d;%d;%dm%s" % (*rgb[r, c], chr(ch[r, c])) for c in range(W))
              + "\x1b[0m")
