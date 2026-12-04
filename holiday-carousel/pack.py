"""Build the Holiday Carousel (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes holiday-carousel.rwl beside this file, or to the path given as the first argument.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from carousel import BG_HEX, H, W, image
from score import FPS, FRAMES, render

ROOT = Path(__file__).resolve().parent
SOURCES = ["carousel.py", "score.py"]
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

# 16 Follow markers stepping through the spinning carousel and upbeat waltz score.
TOUR = [
    (0,   "carousel.py", "# 6. Rotating 3D candy-cane",     "color[canopy, 2] ="),
    (30,  "score.py",    "# Classic carousel calliope",     "return (pipe + 0.14"),
    (60,  "carousel.py", "# 7. Scalloped golden frieze",    "bulb_overlays.append"),
    (90,  "score.py",    "# Sparkling holiday glockenspiel","return bar * env"),
    (120, "carousel.py", "def _draw_horse",                 "color[pole, 2] ="),
    (150, "carousel.py", "# Prancing hind and fore legs",   "hy + 11.8 * s"),
    (180, "score.py",    "# Bouncy brass tuba",             "return brass * env"),
    (210, "score.py",    "# Crisp staccato fairground",     "return (wave / len"),
    (240, "carousel.py", "# 5. Depth-sorted carousel",      "horse_items.append"),
    (270, "score.py",    "# Warm festive French horn",      "return horn * env"),
    (300, "carousel.py", "# Gilded mirrored center column", "color[column, 2] ="),
    (330, "score.py",    "# Crisp cluster of high",         "return (shimmer / 6.0)"),
    (360, "carousel.py", "def _draw_lamppost",              "cap, (216, 174, 88))"),
    (390, "carousel.py", "# 2. Festive evergreen holly",    "bulb_overlays.append"),
    (420, "carousel.py", "# 8. Crisp festive snowfall",     "(232, 242, 255)"),
    (450, "score.py",    "# Circular-buffer festive square","return np.round(25600.0"),
]


def _locate(filename, first_phrase, last_phrase):
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines, 1) if first_phrase in line)
    end = next(i for i, line in enumerate(lines[start - 1:], start) if last_phrase in line)
    return start, end


def _write_fixed(z, name, data):
    info = ZipInfo(name, FIXED_TIME)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / (ROOT.name + ".rwl")
    markers = []
    for frame, filename, first_p, last_p in TOUR:
        start, end = _locate(filename, first_p, last_p)
        markers.append({"frame": frame, "file": "source/" + filename, "line": start, "endLine": end})

    manifest = {
        "version": 1,
        "title": "Holiday Carousel",
        "cols": W,
        "rows": H,
        "fps": FPS,
        "frames": FRAMES,
        "background": BG_HEX,
        "audio": "audio.pcm",
        "sources": ["source/" + s for s in SOURCES],
        "markers": markers,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    frame_bytes = b"".join(image(n) for n in range(FRAMES))
    with ZipFile(output, "w") as z:
        _write_fixed(z, "manifest.json", json.dumps(manifest, separators=(",", ":")).encode("utf-8"))
        for src in SOURCES:
            _write_fixed(z, "source/" + src, (ROOT / src).read_bytes())
        _write_fixed(z, "LICENSE.txt", (ROOT.parent / "LICENSE").read_bytes())
        _write_fixed(z, "audio.pcm", render().tobytes())
        _write_fixed(z, "frames.bin", frame_bytes)

    size = output.stat().st_size
    print(f"Wrote {output.name}: {size:,} bytes")


if __name__ == "__main__":
    main()
