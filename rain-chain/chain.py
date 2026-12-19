"""The picture for Rain Chain: eave, chain, droplets, basin, rain.

    python chain.py 300   # frame 300 (of 600) in a UTF-8 truecolor terminal

Standard library only. The grid is 60 x 53 cells: a 9:16 frame for
phones when exported at twice its native resolution. The chain hangs in the
middle band so phone captions and buttons (top, bottom, right edge)
cover only rain and roof.
"""
import math
import random
import struct
import sys

import score

W, H = 60, 53
BACKGROUND = (13, 18, 28)
CHAIN_X = 29                   # column the chain hangs in
TOP_ROW = 9.0                  # centre row of the first link
LINK_STEP = 2.75               # rows between link centres
BASIN_ROW = 43


def link_row(link):
    return TOP_ROW + link * LINK_STEP


def droplet_link_pos(droplet, t):
    """Where a droplet is along the chain at time t, in link units.

    Same softened-gravity curve the score uses for note times, so the
    picture and the sound agree: s = v*t + 0.5*a*t^2.
    """
    start, speed, _size = droplet
    dt = t - start
    if dt < 0:
        return None
    return speed * dt + 0.8 * dt * dt


def lerp(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


class Frame:
    """One frame: a grid of (character, rgb) cells."""

    def __init__(self, n):
        self.n = n
        self.t = (n % score.FRAMES) / score.FPS
        self.cells = [[(" ", BACKGROUND) for _ in range(W)] for _ in range(H)]
        self.draw_sky()
        self.draw_rain()
        self.draw_eave()
        self.draw_chain()
        self.draw_basin()
        self.draw_droplets()

    def put(self, x, y, ch, rgb):
        if 0 <= x < W and 0 <= y < H:
            self.cells[y][x] = (ch, rgb)

    def draw_sky(self):
        # A vertical gradient: dusk blue up top, near-black at the
        # ground. Ordered dithering (a Bayer pattern) hides banding.
        bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
        top, bottom = (38, 52, 78), (10, 14, 22)
        for y in range(H):
            f = y / (H - 1)
            for x in range(W):
                dither = (bayer[y % 4][x % 4] / 16 - 0.5) * 0.05
                rgb = lerp(top, bottom, min(1, max(0, f + dither)))
                self.put(x, y, "█", rgb)

    def draw_rain(self):
        # Seeded rain streaks falling past the chain. Each streak is a
        # short diagonal of dim dots; positions wrap with the loop so
        # the seam never shows.
        rng = random.Random(score.SEED + 2)
        for _ in range(90):
            x0 = rng.uniform(0, W)
            cycles = rng.randint(5, 9)         # whole screen crossings per loop
            phase = rng.uniform(0, H)
            bright = rng.uniform(0.25, 0.7)
            y = (phase + H * cycles * self.t / score.LOOP) % H
            x = x0 + y * 0.06                    # slight slant
            rgb = lerp(BACKGROUND, (150, 180, 210), bright)
            self.put(int(x), int(y), "╷", rgb)
            self.put(int(x), int(y) - 1, "·", lerp(BACKGROUND, rgb, 0.5))

    def draw_eave(self):
        # The roof edge the chain hangs from: dark shingles, a gutter
        # line, and a warm window glow at the left to say "house".
        for x in range(W):
            self.put(x, 5, "▄", (52, 44, 40))
            self.put(x, 6, "█", (40, 34, 32))
            self.put(x, 7, "▀", (70, 76, 84))    # gutter catching light
        for y in range(11, 19):                  # window, warm and still
            for x in range(5, 13):
                flicker = 0.92 + 0.08 * math.sin(math.tau * 2 * self.t / score.LOOP + x)
                self.put(x, y, "█", tuple(int(c * flicker)
                                           for c in (196, 140, 74)))
        for y in range(11, 19):                  # mullions
            self.put(8, y, "█", (74, 52, 34))
        for x in range(5, 13):
            self.put(x, 14, "█", (74, 52, 34))
        for x in range(4, 14):
            self.put(x, 10, "▄", (30, 26, 24))
            self.put(x, 19, "▀", (30, 26, 24))

    def draw_chain(self):
        # Twelve copper links, alternating orientation like a real
        # chain. A link flashes pale gold in the moment a droplet
        # rings it, which is the same moment its note sounds.
        ringing = {}
        for droplet in score.compose():
            pos = droplet_link_pos(droplet, self.t)
            if pos is None:
                continue
            link = round(pos)
            if 0 <= link < score.LINKS and abs(pos - link) < 0.22:
                ringing[link] = 1 - abs(pos - link) / 0.22
        for link in range(score.LINKS):
            y = round(link_row(link))
            glow = ringing.get(link, 0)
            copper = lerp((150, 96, 58), (255, 214, 140), glow)
            if link % 2 == 0:                    # link facing us
                self.put(CHAIN_X, y - 1, "╭", copper)
                self.put(CHAIN_X + 1, y - 1, "╮", copper)
                self.put(CHAIN_X, y, "│", copper)
                self.put(CHAIN_X + 1, y, "│", copper)
                self.put(CHAIN_X, y + 1, "╰", copper)
                self.put(CHAIN_X + 1, y + 1, "╯", copper)
            else:                                # link edge-on
                for dx in (0, 1):
                    self.put(CHAIN_X + dx, y - 1, "┃", copper)
                    self.put(CHAIN_X + dx, y, "┃",
                             lerp(copper, (255, 255, 255), 0.25))
                    self.put(CHAIN_X + dx, y + 1, "┃", copper)

    def draw_basin(self):
        # A stone basin catching the water. Each splash sends a ripple
        # ring outward: an expanding ellipse drawn in braille-free
        # eighth blocks, fading as it grows.
        for x in range(CHAIN_X - 9, CHAIN_X + 11):
            self.put(x, BASIN_ROW + 2, "█", (58, 62, 68))
            self.put(x, BASIN_ROW + 3, "▀", (44, 48, 54))
        for x in range(CHAIN_X - 8, CHAIN_X + 10):
            self.put(x, BASIN_ROW + 1, "▔", (90, 130, 160))
        for droplet in score.compose():
            age = self.t - score.splash_time(droplet)
            if 0 <= age < 1.1:
                radius = 1 + age * 7
                fade = 1 - age / 1.1
                rgb = lerp((40, 60, 84), (190, 225, 245), fade)
                for side in (-1, 1):
                    x = round(CHAIN_X + side * radius)
                    self.put(x, BASIN_ROW + 1, "~", rgb)
                    self.put(x, BASIN_ROW, "·", lerp(BACKGROUND, rgb, 0.6))

    def draw_droplets(self):
        # Droplets slide down the chain, stretching as they speed up.
        # Size in the score is size on screen, and loudness in sound.
        for droplet in score.compose():
            pos = droplet_link_pos(droplet, self.t)
            if pos is None or pos > score.LINKS + 0.6:
                continue
            _start, _speed, size = droplet
            y = TOP_ROW + pos * LINK_STEP
            x = CHAIN_X + (1 if round(pos) % 2 == 0 else 0)
            bright = (215, 240, 255)
            ch = "●" if size >= 2 else "•"
            self.put(x, round(y), ch, bright)
            if size == 3:                        # a tail on the big ones
                self.put(x, round(y) - 1, "╷", lerp(BACKGROUND, bright, 0.55))


def cells(frame):
    """Pack a frame as .rwl cells: 5 bytes each, char then RGB."""
    out = bytearray()
    for row in frame.cells:
        for ch, (r, g, b) in row:
            out += struct.pack("<HBBB", ord(ch), r, g, b)
    return bytes(out)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    frame = Frame(n % score.FRAMES)
    for row in frame.cells:
        line = "".join("\x1b[38;2;%d;%d;%dm%s" % (rgb + (ch,))
                       for ch, rgb in row)
        print(line + "\x1b[0m")
