"""Build the-terrarium.rwl for Lab Player v0.4.

    python sound.py terrarium.wav
    ffmpeg -i terrarium.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
        -fflags +bitexact -flags:a +bitexact terrarium.ogg
    python pack.py --audio terrarium.ogg

Requires NumPy. Runs offline and starts no other programs. ZIP dates are
fixed, so the same inputs always give the same bytes.
"""
import argparse
import io
import json
import os
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import terrarium as C
import score as S

HERE = Path(__file__).resolve().parent
SOURCES = ["terrarium.py", "score.py", "sound.py", "pack.py"]
LIMIT = 24 * 1024 * 1024

# (seconds, file, text that starts the passage, number of lines)
CUES = [
    (0.0, "terrarium.py", "def seed_pos(", 8),
    (1.5, "sound.py", "# The fall:", 7),
    (3.6, "terrarium.py", "def grow_roots(", 14),
    (6.6, "terrarium.py", "def draw_roots(", 10),
    (9.6, "terrarium.py", "def stem_xy(", 4),
    (11.4, "terrarium.py", "def leaf(", 14),
    (14.4, "sound.py", "def marimba(", 3),
    (16.8, "terrarium.py", "def draw_mushrooms(", 12),
    (19.2, "sound.py", "# Harp arpeggios", 4),
    (21.6, "terrarium.py", "def draw_side_flower(", 12),
    (25.2, "terrarium.py", "# Anticipation:", 7),
    (28.8, "terrarium.py", "# The payoff: petals", 12),
    (31.2, "sound.py", "# One note per petal", 7),
    (33.6, "score.py", "MELODY = [", 5),
    (36.0, "terrarium.py", "# Pollen drifting", 10),
    (38.4, "terrarium.py", "def moth_pos(", 12),
    (40.8, "terrarium.py", "# Just before letting go", 6),
    (43.2, "terrarium.py", "# Fireflies released", 8),
    (45.6, "sound.py", "def circular_reverb(", 10),
]


def markers():
    """Find each cue by searching the source, so edits don't break markers."""
    out = []
    for sec, name, needle, span in CUES:
        text = (HERE / name).read_text(encoding="utf-8")
        if needle not in text:
            raise ValueError(f"marker anchor {needle!r} not in {name}")
        line = text[:text.index(needle)].count("\n") + 1
        out.append(dict(frame=int(round(sec * S.FPS)), file="source/" + name, line=line, endLine=line + span - 1))
    return out


def entry(name):
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def read_license():
    for p in (HERE.parent / "LICENSE", HERE / "LICENSE.txt"):
        if p.is_file():
            return p.read_bytes()
    raise ValueError("LICENSE not found")


def build(out, audio):
    ogg = Path(audio).read_bytes()
    if ogg[:4] != b"OggS":
        raise ValueError(f"{audio} is not an Ogg file")
    manifest = dict(version=1, title="The Terrarium", cols=C.W, rows=C.H, fps=S.FPS,
                    frames=S.FRAMES, background="#%02x%02x%02x" % C.BG, audio="audio.ogg",
                    sources=["source/" + s for s in SOURCES], markers=markers())
    frames = b"".join(C.frame(n).tobytes() for n in range(S.FRAMES))
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name, data in [("manifest.json", json.dumps(manifest, indent=1)), ("frames.bin", frames),
                           ("audio.ogg", ogg)] + [("source/" + s, (HERE / s).read_bytes()) for s in SOURCES] \
                + [("LICENSE.txt", read_license())]:
            z.writestr(entry(name), data, compresslevel=9)
    data = buf.getvalue()
    if len(data) > LIMIT:
        raise ValueError(f"archive is {len(data)} bytes, over the 24 MiB limit; {out} left unchanged")
    # Replace the old package only after the new one is complete.
    tmp = Path(str(out) + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, out)
    print(f"{out}: {S.FRAMES} frames, {C.W}x{C.H}, {len(data) / 1048576:.2f} MiB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?", default=str(HERE / "the-terrarium.rwl"))
    ap.add_argument("--audio", required=True, help="48 kHz stereo Ogg Vorbis made from sound.py")
    a = ap.parse_args()
    try:
        build(a.out, a.audio)
    except ValueError as e:
        sys.exit(f"error: {e}")
