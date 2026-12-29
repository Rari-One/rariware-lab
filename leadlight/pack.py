"""Pack Leadlight into leadlight.rwl for Lab Player v0.4.

    python sound.py soundtrack.wav
    ffmpeg -i soundtrack.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
      -fflags +bitexact -flags:a +bitexact soundtrack.ogg
    python pack.py soundtrack.ogg

Draws all 1,800 frames (about five minutes), then writes leadlight.rwl beside
this file. An earlier package is replaced only after the new one passes its checks. The LICENSE is read from the folder above.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import glass
import score

HERE = Path(__file__).resolve().parent
MAX_ARCHIVE = 24 * 2**20                                        # Lab Player v0.4's archive limit
SOURCES = ["glass.py", "score.py", "sound.py", "pack.py"]

# (second, file, text to find, lines to sweep). Searching for the text keeps
# the markers right when the code above them changes.
MARKERS = [
    (0.0, "glass.py", "def paint_sky(", 14),
    (5.0, "score.py", "MELODY = ", 8),
    (8.75, "sound.py", "def whale_call(", 11),
    (12.5, "glass.py", "# BODY COORDINATES", 16),
    (17.5, "glass.py", "def wave_top(", 9),
    (22.5, "glass.py", "def paint_fish(", 13),
    (27.5, "glass.py", "# Warm light fades", 6),
    (32.5, "glass.py", "def paint_border(", 18),
    (37.5, "glass.py", "def fit(", 16),
    (41.25, "sound.py", "# The whale: an answer", 4),
    (43.75, "glass.py", "def trace(", 14),
    (45.0, "score.py", "# Midnight: G minor", 3),
    (47.5, "glass.py", "def paint_spray(", 11),
    (50.0, "sound.py", "def room(", 13),
    (55.0, "sound.py", "def glass_note(", 9),
]


def entry(name):
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))       # fixed, so rebuilds match
    info.compress_type = ZIP_DEFLATED
    return info


def markers():
    out = []
    for second, name, text, sweep in MARKERS:
        lines = (HERE / name).read_text(encoding="utf-8").splitlines()
        line = next(i for i, row in enumerate(lines, 1) if text in row)
        out.append(dict(frame=round(second * score.FPS), file=f"source/{name}", line=line, endLine=min(line + sweep, len(lines))))
    return out


def check(path, frame_bytes):
    """Read the finished file back before trusting it."""
    size = path.stat().st_size
    if size > MAX_ARCHIVE:
        raise ValueError(f"package is {size:,} bytes; the limit is {MAX_ARCHIVE:,}")
    with ZipFile(path) as package:
        if package.testzip() is not None:
            raise ValueError("package is damaged")
        if package.getinfo("frames.bin").file_size != frame_bytes:
            raise ValueError("package has the wrong number of frames")


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python pack.py soundtrack.ogg")
    audio = Path(sys.argv[1]).read_bytes()
    if audio[:4] != b"OggS":                                    # raw audio would not fit beside this picture
        sys.exit("The soundtrack must be Ogg Vorbis. See the ffmpeg command at the top of this file.")
    header = dict(version=1, title="Leadlight", cols=score.COLS, rows=score.ROWS, fps=score.FPS, frames=score.FRAMES,
                  background=glass.BACKGROUND, audio="audio.ogg",
                  sources=[f"source/{n}" for n in SOURCES], markers=markers())
    cells = bytearray()
    for n in range(score.FRAMES):
        cells += glass.frame(n)
        if n % 150 == 0:
            print(f"frame {n} of {score.FRAMES}", flush=True)
    target = HERE / "leadlight.rwl"
    draft = HERE / "leadlight.rwl.tmp"
    try:
        with ZipFile(draft, "w", compresslevel=9) as package:
            package.writestr(entry("manifest.json"), json.dumps(header), compresslevel=9)
            package.writestr(entry("frames.bin"), bytes(cells), compresslevel=9)
            package.writestr(entry("audio.ogg"), audio, compresslevel=9)
            for name in SOURCES:
                package.writestr(entry(f"source/{name}"), (HERE / name).read_bytes(), compresslevel=9)
            package.writestr(entry("LICENSE.txt"), (HERE.parent / "LICENSE").read_bytes(), compresslevel=9)
        check(draft, len(cells))
        draft.replace(target)                                   # one step: the old file or the new one, never half
    finally:
        draft.unlink(missing_ok=True)
    print(f"{target.name}: {target.stat().st_size / 2**20:.1f} MiB")


if __name__ == "__main__":
    main()
