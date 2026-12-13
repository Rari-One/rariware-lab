"""Build the Pendulum Wave (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes pendulum-wave.rwl beside this file, or to the path given as the first argument.
Add --silent to leave the sound out (then NumPy is not needed).
Nothing is downloaded, and no other file is written.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pendulums import FPS, FRAMES, H, W, image

ROOT = Path(__file__).resolve().parent
SOURCES = ["pendulums.py", "ticks.py", "pack.py"]
TITLE = "Pendulum Wave"
BACKGROUND = "#0a0e16"                 # pendulums.BG as hex

# Follow: (frame, file, the definition that is on show). 16 frames a second, so frame 32 is 2 s.
TOUR = [
    (0, "pendulums.py", "# The setup"),          # released together: counts, lengths
    (32, "pendulums.py", "def angle"),           # one cosine per pendulum
    (80, "pendulums.py", "def waves"),           # waves across the row
    (128, "pendulums.py", "def draw_strings"),   # the dim strings, crossing
    (176, "pendulums.py", "def draw_bobs"),      # bobs flash when they play
    (224, "pendulums.py", "def draw_trace"),     # the row as one wave
    (256, "ticks.py", "def tick_times"),         # neighbours opposite: the polyrhythm
    (320, "ticks.py", "def voice"),              # one wooden note
    (384, "ticks.py", "def circular_room"),      # echoes that wrap
    (448, "ticks.py", "def place"),              # tails that wrap, so the loop joins
]


def passage(filename, phrase):
    """First and last line (1-based) of the block that begins at `phrase`: it runs up to
    the next line that starts in column 0, or to the blank line that ends a comment block."""
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(phrase))
    end = start + 1
    comment_block = phrase.startswith("#")
    while end < len(lines):
        line = lines[end]
        if comment_block and not line.strip():
            break
        if not comment_block and line and not line[0].isspace():
            break
        end += 1
    while not lines[end - 1].strip():
        end -= 1
    return start + 1, end


def markers():
    out = []
    for frame, filename, phrase in TOUR:
        first, last = passage(filename, phrase)
        out.append({"frame": frame, "file": "source/" + filename, "line": first, "endLine": last})
    return out


def entry(name):
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))      # fixed date: the same bytes on every run
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    silent = "--silent" in sys.argv[1:]
    output = Path(args[0]) if args else ROOT / (ROOT.name + ".rwl")
    manifest = {"version": 1, "title": TITLE, "cols": W, "rows": H, "fps": FPS, "frames": FRAMES,
                "background": BACKGROUND, "sources": ["source/" + s for s in SOURCES], "markers": markers()}
    pcm = None
    if not silent:
        from ticks import render, to_pcm               # NumPy is only needed here
        pcm = to_pcm(render())
        manifest["audio"] = "audio.pcm"
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w") as z:
        z.writestr(entry("manifest.json"), json.dumps(manifest))
        for name in SOURCES:
            z.writestr(entry("source/" + name), (ROOT / name).read_bytes())
        z.writestr(entry("LICENSE.txt"), (ROOT.parent / "LICENSE").read_bytes())
        if pcm is not None:
            z.writestr(entry("audio.pcm"), pcm)
        with z.open(entry("frames.bin"), "w") as out:
            for n in range(FRAMES):
                out.write(image(n))
    print(f"{output.name}: {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
