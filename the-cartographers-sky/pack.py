"""Build the-cartographers-sky.rwl for Lab Player v0.4.

    python sound.py cartographer.wav
    ffmpeg -i cartographer.wav -map_metadata -1 -c:a libvorbis -q:a 6 \
        -fflags +bitexact -flags:a +bitexact cartographer.ogg
    python pack.py --audio cartographer.ogg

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

import cartographer as C
import score as S

HERE = Path(__file__).resolve().parent
SOURCES = ["cartographer.py", "score.py", "sound.py", "pack.py"]
LIMIT = 24 * 1024 * 1024

# (seconds, file, text that starts the passage, number of lines)
CUES = [
    (0.0, "cartographer.py", "def flicker(", 4),
    (1.5, "cartographer.py", "def quill_pos(", 12),
    (3.0, "score.py", "def build(", 10),
    (7.5, "score.py", "def plot_note(", 5),
    (11.0, "sound.py", "def celesta(", 8),
    (15.0, "cartographer.py", "# The star outside answers", 6),
    (18.0, "cartographer.py", "def sky_cell(", 5),
    (21.0, "cartographer.py", "def stroke_cells(", 14),
    (24.0, "sound.py", "# Layer 1, the Kite", 7),
    (27.0, "sound.py", "def bowed(", 7),
    (30.0, "score.py", "CONSTELLATIONS = [", 11),
    (33.0, "sound.py", "# Layer 3, the Crown", 4),
    (36.0, "cartographer.py", "for st in S.STROKES:\n        if t < st", 12),
    (39.75, "score.py", "def chart_origin(", 5),
    (42.5, "sound.py", "# The lift:", 5),
    (45.0, "cartographer.py", "# The payoff: every star", 6),
    (47.0, "cartographer.py", "def draw_burst(", 12),
    (48.5, "sound.py", "# Original melody", 3),
    (51.0, "score.py", "def _sky_table(", 9),
    (53.0, "cartographer.py", "def sky_copies(", 7),
    (55.5, "sound.py", "def circular_reverb(", 12),
    (58.0, "sound.py", "def add(self, t, sig", 6),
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
    manifest = dict(version=1, title="The Cartographer's Sky", cols=C.W, rows=C.H, fps=S.FPS,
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
    ap.add_argument("out", nargs="?", default=str(HERE / "the-cartographers-sky.rwl"))
    ap.add_argument("--audio", required=True, help="48 kHz stereo Ogg Vorbis made from sound.py")
    a = ap.parse_args()
    try:
        build(a.out, a.audio)
    except ValueError as e:
        sys.exit(f"error: {e}")
