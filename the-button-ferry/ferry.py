"""The Button Ferry. One dot is one crossing of the threads in the cloth."""
from math import cos, pi, sin
from pathlib import Path
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
W, H = 240, 144
FPS, SECONDS, RATE = 12, 32, 48000
TAU = 2 * pi

GOLD = (250, 195, 96)
CREAM = (255, 228, 167)
JADE = (121, 205, 175)
# Each four-note group is two seconds. Zeros leave space for the noise of the oar.
TUNE = [
    (62, 0, 69, 0), (65, 67, 0, 69), (72, 0, 69, 65), (64, 0, 62, 0),
    (65, 0, 69, 72), (74, 0, 76, 0), (72, 69, 67, 0), (69, 0, 0, 0),
    (69, 0, 65, 0), (72, 0, 69, 67), (65, 0, 62, 64), (67, 0, 69, 0),
    (70, 0, 67, 65), (64, 0, 60, 0), (62, 65, 64, 0), (62, 0, 0, 0),
]


def position(t):
    # A cosine gives the ferry time to settle against each landing.
    phase = (1 - cos(TAU * t / SECONDS)) / 2
    return 42 + 155 * phase, 71 + 14 * sin(TAU * phase) + sin(TAU * t) * 0.7


def bank(y):
    return round(25 + 6 * sin(y * .09) + 3 * cos(y * .27))


def quilt():
    cloth = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(cloth)
    for y in range(H):
        for x in range(W):
            left = x < W // 2
            edge = x if left else W - 1 - x
            selvage = bank(y if left else H - y)
            if edge > selvage:
                continue
            # The two scraps have different weaves: diagonals and gingham.
            if left:
                ink = (145, 64, 78) if (x + y) % 9 < 4 else (79, 41, 62)
            else:
                stripe = (x // 7) % 2 + (y // 7) % 2
                ink = [(37, 69, 76), (54, 103, 106), (90, 138, 127)][stripe]
            if (x + y) % 3:
                d.point((x, y), fill=ink)
            if edge == selvage and y % 3:
                d.line((x - 2, y + 1, x + 2, y), fill=CREAM)
    for x, sign in ((23, 1), (216, -1)):
        for y in (62, 78):
            d.line((x, y, x + sign * 10, y), fill=GOLD, width=2)
            d.ellipse((x-2, y-2, x+2, y+2), fill=CREAM)
    return cloth


def scene(base, t):
    image = base.copy()
    d = ImageDraw.Draw(image)
    x, y = position(t)
    direction = 1 if t < 16 else -1
    for lane in range(10):
        for index in range(6):
            wx = 40 + (index * 31 + lane * 13 + t * 5) % 160
            wy = 8 + lane * 14 + 2 * sin(wx / 15 + TAU*t/8)
            d.line((wx, wy, wx+3, wy-1), fill=(39, 69, 91))
    # Each stroke leaves an expanding ring at its own point of entry.
    for age_index in range(3):
        age = t % 1 + age_index
        past = (t - age) % SECONDS
        px, py = position(past)
        px += (1 if past < 16 else -1) * 8
        py += 18
        radius = 2 + age * 7
        ink = tuple(int(c * (1 - age / 3)) for c in JADE)
        d.arc((px-radius, py-radius/2, px+radius, py+radius/2), 8, 305, fill=ink)
    d.ellipse((x-16,y-13,x+16,y+16), fill=(87,54,62), outline=GOLD)
    d.ellipse((x-16,y-16,x+16,y+13), fill=(193,115,54), outline=CREAM)
    d.ellipse((x-13,y-13,x+13,y+10), outline=GOLD, width=2)
    for dx in (-4,4):
        for dy in (-5,2):
            d.ellipse((x+dx-2,y+dy-2,x+dx+2,y+dy+2), fill=(26,35,47))
    d.line((x-4,y-5,x+4,y+2),fill=CREAM,width=2)
    d.line((x+4,y-5,x-4,y+2),fill=CREAM,width=2)
    sweep = direction * 10 * cos(TAU*t)
    d.line((x-3,y-9,x+sweep,y+18),fill=(194,221,217),width=2)
    d.ellipse((x+sweep-2,y+16,x+sweep+2,y+21),outline=CREAM)
    d.ellipse((x-7,y-14,x+1,y-6),fill=(238,69,80),outline=(255,162,132))
    return image


def frames():
    base = quilt()
    # Braille numbers its eight dots down each column.
    bits = np.array([[1,8],[2,16],[4,32],[64,128]])
    cells = np.zeros((H//4,W//2), dtype=[("char","<u2"),("ink","u1",3)])
    for n in range(FPS * SECONDS):
        dots = np.asarray(scene(base, n/FPS)).reshape(H//4,4,W//2,2,3).transpose(0,2,1,3,4)
        cells["char"] = 0x2800 + ((dots.max(axis=4)>0)*bits).sum(axis=(2,3))
        block = dots.reshape(H//4,W//2,8,3)
        brightest = block.max(axis=3).argmax(axis=2)
        cells["ink"] = block[np.arange(H//4)[:,None],np.arange(W//2),brightest]
        yield cells.tobytes()


def sound():
    mix = np.zeros((SECONDS*RATE,2))
    rng = np.random.default_rng(43)

    def place(start, signal, pan):
        # Wrap the resonance into frame zero so the last note can ring.
        indices = (round(start*RATE) + np.arange(len(signal))) % len(mix)
        mix[indices,0] += signal * cos(pan*pi/2)
        mix[indices,1] += signal * sin(pan*pi/2)

    def pluck(start, note, pan, gain, decay):
        t = np.arange(2*RATE) / RATE
        angle = TAU * 440 * 2**((note-69)/12) * t
        tone = np.sin(angle) + .48*np.sin(2.01*angle)*np.exp(-5*t)
        tone += .24*np.sin(3.96*angle)*np.exp(-8*t)
        place(start, gain*tone*(1-np.exp(-190*t))*np.exp(-decay*t), pan)

    roots = (38,41,36,45,41,43,36,45,41,36,38,43,46,36,45,38)
    for bar, notes in enumerate(TUNE):
        pluck(2*bar, roots[bar], .5, .27, 2.9)
        for beat, note in enumerate(notes):
            start = 2*bar + beat/2
            x, _ = position(start)
            pan = .12 + .76*(x-42)/155
            if note:
                pluck(start, note, pan, .32, 3.6)
            if beat % 2 == 0:
                t = np.arange(RATE//5)/RATE
                shush = np.convolve(rng.normal(size=len(t)), np.ones(12)/12, mode="same")
                place(start, shush * np.sin(pi*t/.2)**2 * .24, pan)
    return np.rint(mix / np.max(np.abs(mix)) * 26500).astype("<i2").tobytes()


def build():
    source = Path(__file__).read_text(encoding="utf-8")
    line = source.splitlines().index("TUNE = [") + 2
    name = "source/ferry.py"
    manifest = dict(version=1, title="The Button Ferry", cols=W//2, rows=H//4,
                    fps=FPS, frames=FPS*SECONDS, background="#0a0e16",
                    sources=[name], audio="audio.pcm",
                    markers=[dict(frame=i*2*FPS,file=name,line=line+i//4) for i in range(16)])
    members = {"manifest.json": json.dumps(manifest), "frames.bin": b"".join(frames()),
               "audio.pcm": sound(), name: source, "LICENSE.txt": (HERE.parent/"LICENSE").read_bytes()}
    with ZipFile(HERE/"the-button-ferry.rwl", "w") as archive:
        for path, data in members.items():
            archive.writestr(ZipInfo(path), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()
