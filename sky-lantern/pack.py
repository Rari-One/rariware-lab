"""Build sky-lantern.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                      # writes sky-lantern.rwl in this folder
    python pack.py --seed 29 custom.rwl # build a seeded variant to a chosen path

Standard library only. Writes only the single .rwl archive with fixed ZIP
timestamps so running with the same flags produces byte-for-byte identical output.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import score
import sky_lantern
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["sky_lantern.py", "score.py", "sound.py", "pack.py"]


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


# Sixteen Follow markers distributed across the 24-second ascent.
MARKERS = [
    cue(0.0,  "score.py",       "def lantern_state",    "return sway, u, scale, flame"),
    cue(1.5,  "sky_lantern.py", "def lantern_profile",  "return 0.96 * (1.0 - 0.34"),
    cue(3.0,  "sound.py",       "def bamboo_flute",     "return out"),
    cue(4.5,  "sky_lantern.py", "def draw_courtyard",   "canvas.plot(px, py, col, pri=16)"),
    cue(6.0,  "score.py",       "CHORDS = [",           '("C9sus4"'),
    cue(7.5,  "sound.py",       "def spark_pluck",      "out[i] = sample"),
    cue(9.0,  "sky_lantern.py", "def draw_mist",        "canvas.plot(px, py, col, pri=8)"),
    cue(10.5, "sound.py",       "def add_pad_and_bass", "mix.add_stereo(start, pl, pr)"),
    cue(12.0, "sky_lantern.py", "def blackbody_rgb",    "return stops[-1][1]"),
    cue(13.5, "sky_lantern.py", "def draw_sparks",      "canvas.plot(ix, iy - 1, halo, pri=26)"),
    cue(15.0, "score.py",       "def compose",          "return sparks"),
    cue(16.5, "sound.py",       "def add_night_breeze", "right[i] += r3 * g"),
    cue(18.0, "sky_lantern.py", "def draw_sky",         "canvas.plot(lx, ly - 1"),
    cue(19.5, "sound.py",       "def schroeder_reverb", "return out_l, out_r"),
    cue(21.0, "score.py",       "def next_lantern_glow", "return smoothstep"),
    cue(22.5, "sky_lantern.py", "def render_frame",     "return canvas"),
]


def add_entry(archive, name, data):
    """Write a deterministic ZIP entry with a fixed timestamp and permissions."""
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description="Build sky-lantern.rwl for the Lab Player.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("out", nargs="?", type=Path, default=HERE / "sky-lantern.rwl")
    args = parser.parse_args()

    sparks = score.compose(args.seed)
    left, right = sound.render(args.seed)
    audio = sound.to_pcm16(left, right)
    expected_audio = score.FRAMES * score.SAMPLE_RATE // score.FPS * 4
    assert len(audio) == expected_audio, f"Unexpected PCM size: {len(audio)} != {expected_audio}"

    header = {
        "version": 1,
        "title": "Sky Lantern",
        "cols": sky_lantern.W,
        "rows": sky_lantern.H,
        "fps": score.FPS,
        "frames": score.FRAMES,
        "background": "#%02x%02x%02x" % sky_lantern.BACKGROUND,
        "sources": ["source/" + f for f in SOURCES],
        "markers": MARKERS,
        "audio": "audio.pcm",
    }

    frames_bytes = b"".join(
        sky_lantern.cells(sky_lantern.render_frame(n, sparks))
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
          f"{len(sparks)} sparks, {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
