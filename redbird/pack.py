"""Build redbird.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                          # writes redbird.rwl in this folder
    python pack.py --progression macro out.rwl

Takes the same --seed, --bpm, --progression, --intensity and --bars flags
as synth.py, so a package always matches a WAV rendered with the same
flags. Needs NumPy for the sound (see synth.py). Writes only the .rwl
file, with fixed timestamps, so the same flags give the same bytes.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import redbird
import score
import synth

HERE = Path(__file__).resolve().parent
SOURCES = ["redbird.py", "score.py", "synth.py", "pack.py"]


def cue(frame, file, first, last=None):
    """A Follow marker: a frame and the source lines that explain it."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = dict(frame=frame, file="source/" + file, line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


def markers(frames_per_bar):
    bar = lambda b: int(round(b * frames_per_bar))
    return [
        cue(0, "redbird.py", "A hop on every beat", "y -= 1"),
        cue(bar(0.5), "score.py", "Drums: a soft kick", "add(t0 + k * beat / 4"),
        cue(bar(1), "redbird.py", "Camera: the world scrolls", "self.scroll.append(x)"),
        cue(bar(1.6), "redbird.py", "The wings beat down", "x -= 1"),
        cue(bar(2), "score.py", "Melody: a seeded", "0.75 if step % 4 == 0"),
        cue(bar(3), "synth.py", "def pluck", "return pan(0.30"),
        cue(bar(3.6), "redbird.py", "Each melody note leaves a spark", "put(grid, x, y, ch, color)"),
        cue(bar(4.2), "synth.py", "def pad", "return g * left * env"),
        cue(bar(4.8), "score.py", "def voice_lead", "return best"),
        cue(bar(5.4), "synth.py", "def kick", "return pan(0.52"),
        cue(bar(6), "synth.py", "def duck", "return gain"),
        cue(bar(6.6), "redbird.py", "Thirty bands from deep bass", "return [1 - math.exp"),
        cue(bar(7.3), "synth.py", "def room", "return out"),
        cue(bar(8), "redbird.py", "The day: (time as a fraction", "(1.00,"),
        cue(bar(9), "redbird.py", "The world is a ring", "self.lap = lap"),
        cue(bar(10), "synth.py", "Fade the last 0.4 s", "return s, mix"),
    ]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    ap = argparse.ArgumentParser(description="Package Redbird for the Lab Player.")
    for flag, kind in (("--seed", int), ("--bpm", float), ("--bars", int)):
        ap.add_argument(flag, type=kind)
    ap.add_argument("--progression", choices=sorted(score.PROGRESSIONS))
    ap.add_argument("--intensity", choices=("sparse", "full"))
    ap.add_argument("out", nargs="?", default=str(HERE / "redbird.rwl"))
    a = ap.parse_args()
    options = dict(seed=a.seed, bpm=a.bpm, progression=a.progression,
                   intensity=a.intensity, bars=a.bars)

    journey = redbird.Journey(**options)
    if journey.frames > 900:
        raise SystemExit("%d frames is over the Lab Player's 900; use fewer bars or a faster tempo"
                         % journey.frames)
    s, mix = synth.render(**options)
    audio = synth.to_pcm16(mix)
    assert len(audio) == journey.frames * score.SAMPLE_RATE // score.FPS * 4

    frames_per_bar = journey.bar * score.FPS
    header = dict(version=1, title="Redbird", cols=redbird.W, rows=redbird.H,
                  fps=score.FPS, frames=journey.frames,
                  background="#%02x%02x%02x" % redbird.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=[m for m in markers(frames_per_bar) if m["frame"] < journey.frames],
                  audio="audio.pcm")
    frames = b"".join(redbird.cells(journey.frame(n)) for n in range(journey.frames))

    with ZipFile(a.out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        add(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())
    print("%s: %d frames at %d fps, %.3f s, %s / %s / seed %d"
          % (a.out, journey.frames, score.FPS, journey.frames / score.FPS,
             s["progression"], s["intensity"], s["seed"]))


if __name__ == "__main__":
    main()
