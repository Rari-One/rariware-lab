"""Write a silent experimental RGB package from your own finished frames.

Run with Python 3.10+ and a new output filename. No player dependencies.
"""
import argparse
import math
import os
from pathlib import Path
import struct
import tempfile
import unicodedata
import zlib


def write_silent(path, title, width, height, fps, count, frames, source, cues):
    """Stream packed RGB bytes, one UTF-8 listing and (frame, line, end) cues."""
    path = Path(path)
    if path.suffix.lower() != ".rwl2" or path.exists():
        raise ValueError("Choose a new .rwl2 file")
    if not (1 <= width <= 1920 and 1 <= height <= 1920 and width * height <= 2073600):
        raise ValueError("Invalid RGB dimensions")
    stride = 3 * width * height
    if not (1 <= fps <= 30 and 1 <= count <= 1800 and stride * count <= 2 << 30):
        raise ValueError("Invalid timing or loop exceeds the decoded limit")
    if (not title.strip() or len(title.encode()) > 80
            or any(unicodedata.category(ch) == "Cc" for ch in title)):
        raise ValueError("Invalid title")
    title = title.encode()
    lines = source.count("\n") + 1
    body = source.encode()
    if len(body) > 256 << 10 or b"\0" in body or lines > 12000 or len(cues) > 1024:
        raise ValueError("Listing or cues exceed the trial limits")

    # The only listing name is a display label, never an input path.
    name = b"source/art.py"
    meta = bytearray(title + struct.pack("<HI", len(name), len(body)) + name)
    previous = -1
    for frame, line, end in cues:
        if not (previous < frame < count and 1 <= line <= lines
                and (end == 0 or line <= end <= lines)):
            raise ValueError("Invalid cue")
        meta.extend(struct.pack("<4H", frame, 0, line, end))
        previous = frame

    header = struct.pack("<8s8H4B4I", b"RWL2RGB\n", width, height, fps, count,
                         len(title), 1, len(cues), 0, 0, 0, 0, 0,
                         len(body), 0, zlib.crc32(body), 0)
    frames = iter(frames)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        scratch = Path(folder) / "output.rwl2"
        with scratch.open("xb") as out:
            # Reserve 16 bytes per frame. Fill in offsets only after compression.
            out.seek(48 + len(meta) + count * 16)
            out.write(body)
            for i in range(count):
                rgb = next(frames, None)
                if not isinstance(rgb, bytes) or len(rgb) != stride:
                    raise ValueError(f"Missing or invalid frame {i}")
                packed = zlib.compress(rgb, 6)
                compressed = len(packed) < stride
                data = packed if compressed else rgb
                if out.tell() + len(data) > 512 << 20:
                    raise ValueError("Package exceeds the trial storage limit")
                meta.extend(struct.pack("<4I", out.tell(), len(data),
                                        zlib.crc32(rgb), int(compressed)))
                out.write(data)
            if any(True for _ in frames):
                raise ValueError("More frames than declared")
            out.seek(0)
            out.write(header + struct.pack("<I", zlib.crc32(header + meta)) + meta)
        # Publish only a complete file. A hard link fails if the name was taken.
        os.link(scratch, path)


def orbit():
    """A moving highlight crosses a thin ring. Frame 24 would equal frame 0."""
    for n in range(24):
        phase = math.tau * n / 24
        light = 28 * math.cos(phase), 28 * math.sin(phase)
        pixels = bytearray()
        for y in range(-48, 48):
            for x in range(-48, 48):
                ring = abs(math.hypot(x, y) - 28) < 0.6
                distance = math.hypot(x - light[0], y - light[1])
                glow = round(180 * math.exp(-distance / 7))
                pixels.extend((14 + glow, 22 + glow + 48 * ring, 46 + 155 * ring))
        yield bytes(pixels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    listing = Path(__file__).read_text(encoding="utf-8")
    start = listing.splitlines().index("def orbit():") + 1
    write_silent(args.output, "Orbit", 96, 96, 24, 24, orbit(), listing,
                 [(0, start, start + 5), (12, start + 6, start + 12)])
