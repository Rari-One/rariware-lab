"""Build the Doppler (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes doppler.rwl beside this file, or to the path given as the first argument.

Follow tours the physics first, then the sound and the picture of each pass.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from physics import FPS, FRAMES
from sound import render
from view import H, W, image

ROOT = Path(__file__).resolve().parent
SOURCES = ["physics.py", "sound.py", "view.py", "pack.py"]

# Follow: (frame, file, where the passage starts). 15 frames a second.
TOUR = [
    (0, "view.py", "def draw_rings"), (75, "physics.py", 'dict(name="STANDING STILL"'),
    (150, "physics.py", "def retarded"), (225, "sound.py", "def emitted"),
    (270, "physics.py", "def heard"), (330, "view.py", "def pitch_curve"),
    (390, "physics.py", 'dict(name="A TRAIN AT 55 M/S"'), (465, "sound.py", "def render"),
    (540, "view.py", "def draw_scene"), (630, "physics.py", 'dict(name="A JET AT MACH 1.4"'),
    (700, "physics.py", "def boom_time"), (780, "sound.py", "def boom"),
    (840, "view.py", "def readout"),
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
    if phrase.startswith('dict(name='):
        return start, start + 1                  # one chapter's entry: two lines
    indent = len(lines[start - 1]) - len(lines[start - 1].lstrip())
    if phrase.startswith("def "):
        # A whole function: up to the next line that starts back at its own depth.
        end = start
        for i in range(start, min(len(lines), start + 30)):
            text = lines[i]
            if text.strip() and len(text) - len(text.lstrip()) <= indent:
                break
            if text.strip():
                end = i + 1
        return start, end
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
        "version": 1, "title": "Doppler", "cols": W, "rows": H, "fps": FPS,
        "frames": FRAMES, "background": "#080a10", "audio": "audio.pcm",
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
