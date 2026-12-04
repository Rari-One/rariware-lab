"""Build The Christmas Snowglobe (.rwl) Lab Player package.

MIT License. Copyright (c) 2026 Rari-One.
Writes christmas-snowglobe.rwl beside this file, or to the path given as the first argument.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from score import FPS, FRAMES, render
from snowglobe import BG_HEX, H, W, image

ROOT = Path(__file__).resolve().parent
SOURCES = ["snowglobe.py", "score.py"]
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

# 16 Follow markers stepping through the visual snowglobe and stereo holiday score.
TOUR = [
    (0,   "snowglobe.py", "# 2. Twinkling starry winter sky",   "color[aurora, 2] ="),
    (36,  "score.py",     "# Modal synthesis of a celesta",     "return tone * env"),
    (72,  "snowglobe.py", "# 4. Cozy Alpine cottage",           "99.0, 1.6"),
    (108, "score.py",     "# Warm plucked upright bass",        "return tone * env"),
    (144, "snowglobe.py", "# 6. Grand village Christmas tree",  "alpha=0.68)"),
    (180, "snowglobe.py", "# Sweeping golden tinsel garlands",  "bulb_overlays.append"),
    (216, "score.py",     "# Sleigh bells: a cluster",          "return shimmer * grain"),
    (252, "snowglobe.py", "def _draw_train_segment",            "_paint(field, color, win"),
    (288, "score.py",     "# Cozy wooden toy-train whistle",    "* env"),
    (324, "snowglobe.py", "# 5. Village chapel & clocktower",   "_paint(field, color, ch_door"),
    (360, "score.py",     "# Warm village chapel bell",         "return wave * env"),
    (396, "snowglobe.py", "# 7. Frozen skating pond",           "alpha=0.80)"),
    (432, "snowglobe.py", "# 8. Swirling 3D snowglobe vortex",  "color[iy, ix + 1] = col"),
    (468, "snowglobe.py", "# 9. Blown-glass dome rim",          "spec_dot"),
    (504, "snowglobe.py", "# 10. Turned mahogany wooden",       "1.6, (246, 54, 62))"),
    (540, "score.py",     "# Circular-buffer stereo hall",      "return np.round(25600.0"),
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
        "title": "The Christmas Snowglobe",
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
