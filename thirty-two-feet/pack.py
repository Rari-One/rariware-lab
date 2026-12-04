"""Build the Thirty-Two Feet (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes thirty-two-feet.rwl beside this file, or to the path given as the first argument.

Follow tours the code in step with the journey: the score on some beats, the
physics, the drawing and the diagram for the chapter on screen on others.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pipes import render
from score import FPS, FRAMES
from view import image
from world import H, W

ROOT = Path(__file__).resolve().parent
SOURCES = ["score.py", "pipes.py", "world.py", "diagrams.py", "view.py", "pack.py"]

# Follow: (frame, file, where the passage starts). One bar is 60 frames.
TOUR = [
    (0, "world.py", "def draw_featured"), (30, "diagrams.py", "def jet"),
    (60, "score.py", "# bar 2"), (90, "pipes.py", "def pipe("),
    (120, "pipes.py", "def length"), (150, "diagrams.py", "def length_diagram"),
    (180, "score.py", "# bar 4"), (210, "world.py", "def flat"),
    (240, "pipes.py", "def frequency"), (270, "score.py", "# bar 5"),
    (300, "world.py", "def draw_console"), (330, "diagrams.py", "def feet"),
    (360, "pipes.py", "STOPPED = "), (390, "score.py", "# bar 7"),
    (420, "world.py", "def draw_pipe"), (450, "diagrams.py", "def stopped"),
    (480, "pipes.py", '"Cornet V"'), (510, "world.py", "def draw_cornet"),
    (540, "diagrams.py", "def harmonics"), (570, "score.py", "# bar 10"),
    (600, "pipes.py", "REED = "), (630, "world.py", "def draw_chamade"),
    (660, "diagrams.py", "def reed"), (690, "score.py", "# bar 12"),
    (720, "world.py", "def build_case"), (750, "pipes.py", "def render"),
    (780, "diagrams.py", "def wave"), (810, "score.py", "# bar 14"),
    (840, "world.py", "def draw_building"), (870, "pipes.py", "def room"),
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
        "version": 1, "title": "Thirty-Two Feet", "cols": W, "rows": H, "fps": FPS,
        "frames": FRAMES, "background": "#08080e", "audio": "audio.pcm",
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
