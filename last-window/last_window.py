#!/usr/bin/env python3
"""Last Window: a silent, procedural ASCII loop, by Astrid for RariWare Lab."""
import argparse
from math import cos, pi, sin
import random
import sys
import time

W, H = 108, 35
FPS, SECONDS = 18, 14
N = FPS * SECONDS
TAU = 2 * pi
SEED = 4407


def smooth(v):
    v = min(1, max(0, v))
    return v * v * (3 - 2 * v)


class Window:
    def __init__(self):
        r = random.Random(SEED)
        self.grain = [[r.random() for _ in range(W)] for _ in range(H)]
        self.beads = [
            (r.randrange(2, W - 2), r.randrange(2, H - 2), r.random(), r.random())
            for _ in range(127)
        ]
        self.runs = [(r.uniform(3, W - 3), r.uniform(-1, 23), r.random(),
                      r.uniform(7, 20), r.uniform(-1.9, .7)) for _ in range(24)]
        # Two meandering drops draw together just to the right of center.
        self.merge_x = 65

    def frame(self, index):
        t = (index % N) / N
        phase = TAU * t
        scene = [[(' ', (0, 0, 0), -1) for _ in range(W)] for _ in range(H)]

        def put(x, y, c, rgb, depth):
            x, y = round(x), round(y)
            if 0 <= x < W and 0 <= y < H and depth >= scene[y][x][2]:
                scene[y][x] = (c, tuple(max(0, min(255, round(v))) for v in rgb), depth)

        def pane_light(x):
            # The drops stay on the glass; only the light falling on them moves.
            s = (x + t * 184) % 184
            return max(0, 1 - abs(s - 78) / 18, 1 - abs(s - 102) / 14,
                       0.5 - abs(s - 127) / 17)

        for y in range(H):
            for x in range(W):
                g = self.grain[y][x]
                u = (x + t * 184) % 184
                roof = 22 - 3 * (sin(u * TAU / 46) > .25) - 2 * (cos(u * TAU / 92) > .7)
                edge = max(0, abs(x - W / 2) / (W / 2) - .64)
                if y < roof and g > .83:
                    v = g * 32 + 7 * sin(y * .32) - 17 * edge
                    put(x, y, '.' if g > .88 else ',', (v * .55, v * .73, v), 0)
                elif y in (roof, roof + 1) and g > .22:
                    put(x, y, '_' if y == roof else '.', (26, 48, 65), 0)
                elif 26 <= y <= 32 and (g > .55 or (y in (28, 31) and g > .23)):
                    v = (22 if y in (28, 31) else 8) + g * 13
                    put(x, y, '-' if y in (28, 31) else '.', (v * .7, v, v * 1.23), 0)

        # Station windows, pillars and sign sweep past beyond the glass.
        groups = (
            (67, 5, 18, (229, 144, 77)), (76, 7, 18, (254, 188, 104)),
            (87, 11, 18, (254, 196, 115)), (102, 7, 18, (132, 211, 192)),
            (113, 9, 18, (252, 171, 90)), (126, 6, 18, (241, 133, 68)),
            (159, 4, 21, (173, 69, 57)), (17, 3, 21, (98, 154, 189)),
        )
        for ax, width, top, rgb in groups:
            start = (ax - t * 184 + 21) % 184 - 21
            for k in range(-4, width + 4):
                x = start + k
                if not 0 <= round(x) < W:
                    continue
                g = self.grain[top][round(x)]
                for y in range(top - 2, top + 10):
                    if not 0 <= y < H:
                        continue
                    if 0 <= k < width and top <= y <= top + 2:
                        sep = k == 0 or k == width - 1 or k % 5 == 0
                        c = ('+' if sep else '-') if y in (top, top + 2) else ('|' if sep else ':')
                        shade = (.57 if sep else 1.0) * (.77 + .23 * g)
                    elif top + 5 <= y <= top + 9 and g > .29:
                        c = '-' if g > .58 else '.'
                        shade = (.34 - .035 * (y - top - 5)) * (1 if 0 <= k < width else .45)
                    elif g > .51:
                        c, shade = '.', .20 if 0 <= k < width else .12
                    else:
                        continue
                    put(x, y, c, tuple(v * shade for v in rgb), 1)
        for ax in (60, 96, 135):
            x = (ax - 184 * t + 2) % 184 - 2
            for y in range(15, 26):
                put(x, y, '|' if y != 15 else '+', (54, 61, 69), 2)
            put(x - 1, 15, '-', (86, 83, 72), 2)
            put(x + 1, 15, '-', (107, 90, 70), 2)

        for x, y, glint, size in self.beads:
            warm = pane_light(x)
            v = 48 + 44 * glint + 9 * sin(phase + TAU * glint)
            if size > .78:
                put(x, y - 1, '.', (v * .51 + 42 * warm, v * .73, v), 3)
            put(x, y, 'o' if size > .86 else ':' if size > .58 else '.',
                (v * .70 + 100 * warm, v * .91 + 44 * warm, v * 1.13), 3)

        def drop(x, y, power, length, drift):
            warm = pane_light(x)
            v = power * (119 + 41 * warm)
            for h in range(length, 0, -1):
                s = (1 - h / (length + 1)) * .63
                put(x - h * drift, y - h, "'" if h > 2 else ':',
                    (v * s * (.68 + .60 * warm), v * s * .95, v * s * 1.22), 4)
            if power > .20:
                put(x, y, 'O' if power > .7 else 'o',
                    (v * (.81 + .69 * warm), v * (1.06 + .22 * warm), v * 1.38), 5)

        for j, (x0, y0, offs, travel, skew) in enumerate(self.runs):
            p = (t + offs) % 1
            power = smooth(p / .12) * smooth((1 - p) / .16)
            if power < .05:
                continue
            # Surface tension gives each run a slow start, a slip, then a taper.
            s = smooth(p * 1.08)
            y = y0 + travel * s + .35 * sin(6 * pi * p + j)
            x = x0 + skew * s + .32 * sin(4 * pi * p + j)
            drop(x, y, power * .83, 2 + j % 4, skew / travel)
        q = smooth((t - .12) / .37)
        power = smooth((t - .07) / .12) * smooth((.55 - t) / .05)
        if power > .05:
            drop(self.merge_x - 2 + 2 * q, 6 + 9 * q, power, 4, .09)
            drop(self.merge_x + 2 - 2 * q, 4 + 11 * q, power * .88, 3, -.08)
        q = smooth((t - .47) / .40)
        power = smooth((t - .47) / .035) * smooth((.94 - t) / .13)
        if power > .05:
            drop(self.merge_x - 1.4 * q, 15 + 21 * q, power, 7, -.07)

        return tuple(tuple((c, rgb) for c, rgb, _ in line) for line in scene)


def terminal(frame, mono):
    return '\n'.join(''.join(c if mono or c == ' ' else
                             f'\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{c}'
                             for c, rgb in row) + ('' if mono else '\x1b[0m') for row in frame)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--frame', type=int, help='print a single frame (zero-indexed, wraps)')
    ap.add_argument('--mono', action='store_true', help='plain glyphs without ANSI color')
    ap.add_argument('--once', action='store_true', help='play one loop, then exit')
    args = ap.parse_args()
    window = Window()
    if args.frame is not None or not sys.stdout.isatty():
        print(terminal(window.frame(args.frame or 0), args.mono or not sys.stdout.isatty()))
        return
    try:
        sys.stdout.write('\x1b[?1049h\x1b[?25l\x1b[2J')
        start = time.monotonic()
        i = 0
        while not args.once or i < N:
            sys.stdout.write('\x1b[H' + terminal(window.frame(i), args.mono))
            sys.stdout.flush()
            i += 1
            time.sleep(max(0, start + i / FPS - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write('\x1b[0m\x1b[?25h\x1b[?1049l')
        sys.stdout.flush()


if __name__ == '__main__':
    main()
