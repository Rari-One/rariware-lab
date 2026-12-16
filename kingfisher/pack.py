"""Build kingfisher.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                        # writes kingfisher.rwl in this folder
    python pack.py --key millpond out.rwl

Takes the same --seed, --bpm, --key and --bars flags as synth.py, so a
package always matches a WAV rendered with the same flags. Needs NumPy for
the sound. Writes only the .rwl file, with fixed timestamps, so the same
flags always give the same bytes.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import kingfisher
import score
import synth

HERE = Path(__file__).resolve().parent
SOURCES = ["kingfisher.py", "score.py", "synth.py", "pack.py"]


def cue(frame, file, first, last=None):
    """A Follow marker: a frame and the source lines that explain it."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = dict(frame=frame, file="source/" + file, line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


def markers(day):
    at = lambda seconds: int(round(seconds * score.FPS))
    bar, st = day.bar, day.story
    return [
        cue(0, "kingfisher.py", "# The day, as keyframes", "def palette"),
        cue(at(bar * 0.5), "score.py", "# Drums: kick on the beat", 'add(t + 3 * sixteenth, "hat"'),
        cue(at(bar), "kingfisher.py", "def draw_notes", '"·", (110, 150, 200))'),
        cue(at(bar * 1.6), "score.py", "# Melody: seeded rhythm cells", 'add(last * bar, "lead"'),
        cue(at(bar * 2.4), "synth.py", "def lead", "return 0.2 * e"),
        cue(at(bar * 3.2), "kingfisher.py", "def draw_water", "grid[WATER][x] = "),
        cue(at(bar * 4), "kingfisher.py", "def band_levels", "return [1 - math.exp"),
        cue(at(st["crouch"] - day.beat), "score.py", "def story", "dusk=0.68"),
        cue(at(st["launch"]), "synth.py", "def dive", "return 0.14 * e"),
        cue(at(st["splash_in"]), "synth.py", "def splash", "return 0.11 * e"),
        cue(at(st["catch"]), "kingfisher.py", "def draw_bird", "draw_sprite(grid, RISE, DIVE_X, int(top))"),
        cue(at(st["land"]), "kingfisher.py", "RISE = (", "def put"),
        cue(at(st["knocks"][0]), "synth.py", "def knock", "return 0.2 * e"),
        cue(at(bar * 8.5), "synth.py", "def room", "return left + mix"),
        cue(at(bar * 9.5), "synth.py", "def duck", "return gain"),
        cue(at(bar * 10.2), "kingfisher.py", "notes are fireflies instead", "mix((60, 80, 30)"),
        cue(at(bar * 11), "synth.py", "# Fade the last 0.4 s", "return s, mix"),
    ]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    ap = argparse.ArgumentParser(description="Package Kingfisher for the Lab Player.")
    for flag, kind in (("--seed", int), ("--bpm", float), ("--bars", int)):
        ap.add_argument(flag, type=kind)
    ap.add_argument("--key", choices=sorted(score.KEYS))
    ap.add_argument("out", nargs="?", default=str(HERE / "kingfisher.rwl"))
    a = ap.parse_args()
    options = dict(seed=a.seed, bpm=a.bpm, key=a.key, bars=a.bars)

    day = kingfisher.Day(**options)
    if day.frames > 900:
        raise SystemExit("%d frames is over the Lab Player's 900; use fewer bars or a faster tempo"
                         % day.frames)
    s, mix = synth.render(**options)
    audio = synth.to_pcm16(mix)
    assert len(audio) == day.frames * score.SAMPLE_RATE // score.FPS * 4

    header = dict(version=1, title="Kingfisher", cols=kingfisher.W, rows=kingfisher.H,
                  fps=score.FPS, frames=day.frames,
                  background="#%02x%02x%02x" % kingfisher.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=[m for m in markers(day) if m["frame"] < day.frames],
                  audio="audio.pcm")
    frames = b"".join(kingfisher.cells(day.frame(n)) for n in range(day.frames))

    with ZipFile(a.out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        add(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())
    print("%s: %d frames at %d fps, %.3f s, %s / seed %d"
          % (a.out, day.frames, score.FPS, day.frames / score.FPS, s["key"], s["seed"]))


if __name__ == "__main__":
    main()
