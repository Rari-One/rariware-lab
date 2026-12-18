"""Build glass-and-grain.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                      # writes glass-and-grain.rwl in this folder
    python pack.py --seed 19 custom.rwl # build a seeded variant to a chosen path

Standard library only. Writes only the single .rwl archive with fixed ZIP
timestamps so running with the same flags produces byte-for-byte identical output.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import glass_and_grain
import score
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["glass_and_grain.py", "score.py", "sound.py", "pack.py"]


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


# Sixteen Follow markers distributed across the 24-second loop.
MARKERS = [
    cue(0.0,  "score.py",           "def flow_rate",              "return ramp_in * ramp_out"),
    cue(1.5,  "glass_and_grain.py", "def bulb_radius",            "return 2.4 + 18.6"),
    cue(3.0,  "sound.py",           "def grain_strike",           "out[i] = sample"),
    cue(4.5,  "glass_and_grain.py", "def draw_backdrop",          "canvas.plot(px, py, col, pri=3)"),
    cue(6.0,  "score.py",           "CHORDS = [",                 '("Bsus4"'),
    cue(7.5,  "sound.py",           "def add_pad_and_bass",       "mix.add_stereo(start, pl, pr)"),
    cue(9.0,  "glass_and_grain.py", "def lower_dune_volume",      "return vol"),
    cue(10.5, "sound.py",           "def add_sand_flow",          "right[i] += r3 * g"),
    cue(12.0, "glass_and_grain.py", "def brass_color",            "return mix_rgb(mid, hi"),
    cue(13.5, "glass_and_grain.py", "def sand_color",             "return mix_rgb(ochre, sunlit"),
    cue(15.0, "score.py",           "def compose",                "return grains"),
    cue(16.5, "glass_and_grain.py", "# Falling under gravity",    "canvas.plot(sx + g.side, sy, col, pri=25)"),
    cue(18.0, "sound.py",           "def schroeder_reverb",       "return out_l, out_r"),
    cue(19.5, "sound.py",           "Warm cello-like bass",       "BASS_TABLE = make_wavetable"),
    cue(21.0, "score.py",           "def flip_angle",             "return math.pi * smoothstep"),
    cue(22.2, "glass_and_grain.py", "# Inverse rigid-body rotation", "ly = -dx * st + dy * ct"),
    cue(23.1, "sound.py",           "def add_turn_resonance",     "mix.add_mono(score.FLIP_END"),
]


def add_entry(archive, name, data):
    """Write a deterministic ZIP entry with a fixed timestamp and permissions."""
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description="Build glass-and-grain.rwl for the Lab Player.")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("out", nargs="?", type=Path, default=HERE / "glass-and-grain.rwl")
    args = parser.parse_args()

    grains = score.compose(args.seed)
    left, right = sound.render(args.seed)
    audio = sound.to_pcm16(left, right)
    expected_audio = score.FRAMES * score.SAMPLE_RATE // score.FPS * 4
    assert len(audio) == expected_audio, f"Unexpected PCM size: {len(audio)} != {expected_audio}"

    header = {
        "version": 1,
        "title": "Glass & Grain",
        "cols": glass_and_grain.W,
        "rows": glass_and_grain.H,
        "fps": score.FPS,
        "frames": score.FRAMES,
        "background": "#%02x%02x%02x" % glass_and_grain.BACKGROUND,
        "sources": ["source/" + f for f in SOURCES],
        "markers": MARKERS,
        "audio": "audio.pcm",
    }

    frames_bytes = b"".join(
        glass_and_grain.cells(glass_and_grain.render_frame(n, grains))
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
          f"{len(grains)} grains, {size_mb:.2f} MB")


if __name__ == "__main__":
    main()
