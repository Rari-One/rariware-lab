"""Build brass-cascade.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                      # writes brass-cascade.rwl in this folder
    python pack.py --seed 42 custom.rwl # build a seeded variant to a chosen path

Standard library only. Writes only the single .rwl archive with fixed ZIP
timestamps so running with the same flags produces byte-for-byte identical output.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import cascade
import score
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["cascade.py", "score.py", "sound.py", "pack.py"]


def cue(seconds, filename, first, last=None):
    """Build a Follow marker linking a moment in the loop to its explaining source lines."""
    lines = (HERE / filename).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = {
        "frame": round(seconds * score.FPS),
        "file": "source/" + filename,
        "line": locate(first),
    }
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


# Sixteen Follow markers distributed across the 24-second cascade.
MARKERS = [
    cue(0.0,  "score.py",   "COL_MIDI = ["),
    cue(1.5,  "score.py",   "def arc_pos",           "return x0 + vx * dt"),
    cue(3.0,  "sound.py",   "def pin_chime",         "out[i] = s"),
    cue(4.5,  "cascade.py", "def draw_marbles",      "canvas.plot(ix, iy + 1, m.trail"),
    cue(6.0,  "score.py",   "CHORDS = [",            "Bar 10:"),
    cue(7.5,  "sound.py",   "def pizzicato_bass",    "return out"),
    cue(9.0,  "cascade.py", "def draw_pegs_and_rings", "canvas.plot(rx, ry, ring_col"),
    cue(10.5, "sound.py",   "def resonator_hit",     "out[i] = s"),
    cue(12.0, "score.py",   "def compose",           "return marbles"),
    cue(13.5, "cascade.py", "def draw_resonators",   "canvas.plot(cx + ox, py, col_px"),
    cue(15.0, "sound.py",   "def add_groove_and_pad", "mix.add_stereo(bar_start, pl, pr)"),
    cue(16.5, "cascade.py", "def marble_pos_at",     "return score.arc_pos"),
    cue(18.0, "sound.py",   "def escapement_tick",   "return out"),
    cue(19.5, "sound.py",   "def schroeder_reverb",  "return out_l, out_r"),
    cue(21.0, "cascade.py", "def draw_frame_and_lift", "canvas.plot(LIFT_X, cy, core"),
    cue(22.5, "cascade.py", "def render_frame",      "return canvas"),
]


def add_entry(archive, name, data):
    """Write a deterministic ZIP entry with a fixed timestamp and permissions."""
    info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description="Build brass-cascade.rwl for the Lab Player.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("out", nargs="?", type=Path, default=HERE / "brass-cascade.rwl")
    args = parser.parse_args()

    marbles = score.compose(args.seed)
    bounces = score.all_bounces(marbles)
    left, right = sound.render(args.seed)
    audio = sound.to_pcm16(left, right)
    expected_audio = score.FRAMES * score.SAMPLE_RATE // score.FPS * 4
    assert len(audio) == expected_audio, f"Unexpected PCM size: {len(audio)} != {expected_audio}"

    header = {
        "version": 1,
        "title": "Brass Cascade",
        "cols": cascade.W,
        "rows": cascade.H,
        "fps": score.FPS,
        "frames": score.FRAMES,
        "background": "#%02x%02x%02x" % cascade.BACKGROUND,
        "sources": ["source/" + f for f in SOURCES],
        "markers": MARKERS,
        "audio": "audio.pcm",
    }

    frames_bytes = b"".join(
        cascade.cells(cascade.render_frame(n, marbles, bounces))
        for n in range(score.FRAMES)
    )

    with ZipFile(args.out, "w") as archive:
        add_entry(archive, "manifest.json", json.dumps(header, indent=1))
        add_entry(archive, "frames.bin", frames_bytes)
        add_entry(archive, "audio.pcm", audio)
        for filename in SOURCES:
            add_entry(archive, "source/" + filename, (HERE / filename).read_bytes())
        add_entry(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())

    size_mb = args.out.stat().st_size / (1024 * 1024)
    print(f"{args.out}: {score.FRAMES} frames at {score.FPS} fps, {score.LOOP:.1f} s, "
          f"{len(marbles)} marbles, {len(bounces)} bounces, {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
