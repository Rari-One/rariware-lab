"""Build the Harmonograph (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes harmonograph.rwl beside this file, or to the path given as the first argument.

Follow shows each card's interval as the card begins, then the code that is
drawing or sounding it halfway through.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from harmonograph import H, W, image
from intervals import FPS, FRAMES
from tones import render

ROOT = Path(__file__).resolve().parent
SOURCES = ["intervals.py", "harmonograph.py", "tones.py", "pack.py"]

# Follow: (frame, file, where the passage starts). One card is 100 frames.
TOUR = [
    (0, "intervals.py", "def pen"), (50, "harmonograph.py", "def draw_card"),
    (100, "intervals.py", '("OCTAVE"'), (150, "harmonograph.py", "def draw_pendulums"),
    (200, "intervals.py", '("PERFECT FIFTH"'), (250, "tones.py", "def tone"),
    (300, "intervals.py", '("PERFECT FOURTH"'), (350, "harmonograph.py", "def draw_harmonics"),
    (400, "intervals.py", '("MAJOR THIRD"'), (450, "intervals.py", "# Tune every upper note"),
    (500, "intervals.py", '("MINOR THIRD"'), (550, "tones.py", "def render"),
    (600, "intervals.py", '("MAJOR SIXTH"'), (650, "harmonograph.py", "def frame"),
    (700, "intervals.py", '("HARMONIC SEVENTH"'), (750, "tones.py", "def hall"),
    (800, "intervals.py", '("TRITONE"'), (850, "intervals.py", "def ratio"),
]


def passage(filename, phrase):
    """The lines to highlight: a whole bar of the score, or the passage a comment opens."""
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    tags = [i for i, line in enumerate(lines, 1) if line.rstrip().endswith("# bar " + phrase[6:])] \
        if phrase.startswith("# bar ") else []
    if tags:
        bars = [i for i, line in enumerate(lines, 1) if "# bar " in line and line.rstrip()[-1].isdigit()]
        before = [i for i in bars if i < tags[0]]
        return (before[-1] + 1 if before else tags[0]), tags[0]
    start = next(i for i, line in enumerate(lines, 1) if line.strip().startswith(phrase))
    if phrase.startswith('("'):
        return start, start + 1
    indent = len(lines[start - 1]) - len(lines[start - 1].lstrip())
    end, code = start, False
    for i in range(start, min(len(lines), start + 30)):
        text = lines[i]
        depth = len(text) - len(text.lstrip())
        comment = text.strip().startswith("#")
        if not text.strip() or (comment and depth <= indent and code):
            break                     # stop at the next comment once the code has begun
        code = code or not comment
        end = i + 1
    return start, end


def info(name):
    """A zip entry with a fixed date, so the package rebuilds byte for byte."""
    entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    entry.compress_type = ZIP_DEFLATED
    return entry


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / (ROOT.name + ".rwl")
    markers = []
    for frame, filename, phrase in TOUR:
        line, end = passage(filename, phrase)
        markers.append({"frame": frame, "file": "source/" + filename, "line": line, "endLine": end})
    manifest = {
        "version": 1, "title": "Harmonograph", "cols": W, "rows": H, "fps": FPS,
        "frames": FRAMES, "background": "#0a0a10", "audio": "audio.pcm",
        "sources": ["source/" + s for s in SOURCES], "markers": markers,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(info("manifest.json"), json.dumps(manifest))
        for src in SOURCES:
            z.writestr(info("source/" + src), (ROOT / src).read_bytes())
        z.writestr(info("LICENSE.txt"), (ROOT.parent / "LICENSE").read_bytes())
        z.writestr(info("audio.pcm"), render().tobytes())
        with z.open(info("frames.bin"), "w") as out:
            for n in range(FRAMES):
                out.write(image(n))
    print(f"{output.name}: {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
