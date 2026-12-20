"""Build star-builders-tree.rwl from score.py, tree.py, and sound.py.

Produces a byte-for-byte reproducible Lab Player v1 package using fixed ZIP
timestamps, bundles the repository LICENSE as LICENSE.txt, and locates Follow
markers by searching the source files so markers survive later edits.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from score import COLS, FPS, FRAMES, ROWS
from sound import render_pcm
from tree import render_frame

ROOT = Path(__file__).resolve().parent
SOURCES = ("score.py", "tree.py", "sound.py", "pack.py")

# Guided Follow tour across the 42.0-second loop: (frame, filename, search_phrase)
TOUR: tuple[tuple[int, str, str], ...] = (
    (0,   "score.py", "def spark_state"),
    (60,  "tree.py",  "def _draw_sky_and_aurora"),
    (120, "tree.py",  "def _draw_trunk_and_pine"),
    (180, "sound.py", "def _synth_celesta"),
    (240, "score.py", "ORNAMENTS: tuple[Ornament, ...]"),
    (300, "tree.py",  "def _draw_ornaments"),
    (360, "score.py", "GARLANDS: tuple[Garland, ...]"),
    (420, "tree.py",  "def _draw_garlands"),
    (480, "sound.py", "def _synth_glock"),
    (520, "tree.py",  "def _draw_crowning_star"),
    (600, "sound.py", "def _add_winter_pad"),
    (680, "tree.py",  "def _draw_ground_and_horizon"),
    (750, "tree.py",  "def _draw_snow_and_flurry"),
    (800, "sound.py", "def _apply_circular_shimmer"),
)


def find_passage(filename: str, phrase: str) -> tuple[int, int]:
    """Locate a 1-based (start, end) line range in a source file by search phrase."""
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines, 1) if line.strip().startswith(phrase))
    indent = len(lines[start - 1]) - len(lines[start - 1].lstrip())
    end = start
    for i in range(start, min(len(lines), start + 28)):
        text = lines[i]
        depth = len(text) - len(text.lstrip())
        if not text.strip() and i > start + 2:
            if i + 1 < len(lines) and (len(lines[i + 1]) - len(lines[i + 1].lstrip())) <= indent:
                break
        if text.strip().startswith("def ") and depth <= indent and i > start:
            break
        end = i + 1
    return start, end


def zip_entry(name: str) -> ZipInfo:
    """Create a ZipInfo with a fixed timestamp for byte-for-byte reproducibility."""
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    return info


def build(output: Path) -> None:
    t0 = time.monotonic()
    markers = []
    for frame, filename, phrase in TOUR:
        line, end = find_passage(filename, phrase)
        markers.append({
            "frame": frame,
            "file": f"source/{filename}",
            "line": line,
            "endLine": end,
        })

    manifest = {
        "version": 1,
        "title": "The Star-Builder's Tree",
        "cols": COLS,
        "rows": ROWS,
        "fps": FPS,
        "frames": FRAMES,
        "background": "#060916",
        "audio": "audio.pcm",
        "sources": [f"source/{src}" for src in SOURCES],
        "markers": markers,
    }

    frames_bin = b"".join(render_frame(i) for i in range(FRAMES))
    audio_pcm = render_pcm()

    license_path = ROOT.parent / "LICENSE"
    if not license_path.exists():
        license_path = ROOT / "LICENSE"
    license_bytes = license_path.read_bytes()

    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w") as zf:
        zf.writestr(zip_entry("manifest.json"), json.dumps(manifest, indent=2), compresslevel=9)
        for src in SOURCES:
            zf.writestr(zip_entry(f"source/{src}"), (ROOT / src).read_bytes(), compresslevel=9)
        zf.writestr(zip_entry("LICENSE.txt"), license_bytes, compresslevel=9)
        zf.writestr(zip_entry("audio.pcm"), audio_pcm, compresslevel=9)
        zf.writestr(zip_entry("frames.bin"), frames_bin, compresslevel=9)

    elapsed = time.monotonic() - t0
    size = output.stat().st_size
    print(f"Built {output.name}: {size:,} bytes ({size / (16 << 20):.1%} of 16 MiB limit) in {elapsed:.1f}s")


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "star-builders-tree.rwl"
    build(dest)
