"""Build heron-at-dawn.rwl for the Lab Player: frames, sound, source, markers.

    python pack.py                 # writes heron-at-dawn.rwl in this folder
    python pack.py out.rwl         # or anywhere you like

Standard library only. Reads the repository LICENSE and writes only the .rwl file, with fixed timestamps,
so running it twice gives the same bytes.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import dawn
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["dawn.py", "sound.py", "pack.py"]


def cue(seconds, file, first, last=None):
    """A Follow marker: a moment in the loop and the source lines that explain it."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = dict(frame=round(seconds * dawn.FPS), file="source/" + file,
                  line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


# Each moment points at the code that explains what you see or hear then.
MARKERS = [
    cue(0.0, "dawn.py", "def sky_color", "return stops[-1][1]"),
    cue(1.5, "sound.py", "def chirp", "return out"),
    cue(3.0, "dawn.py", "def draw_reeds", "cv.ellipse(x0 + sway"),
    cue(4.5, "dawn.py", "POSES = [", "(LOOP, 66, 66"),
    cue(6.0, "sound.py", "CHORDS = [", "(45, [57,"),
    cue(7.0, "dawn.py", "def pose", "return POSES[0][1]"),
    cue(dawn.STRIKE_T, "sound.py", "def splash", "return out"),
    cue(9.0, "dawn.py", "def draw_ripples_and_splash", "0.6 - 0.09 * age"),
    cue(10.5, "dawn.py", "the fish: silver", "cv.disc(fx + 3.5"),
    cue(12.0, "sound.py", "def pluck", "for i in range(n)]"),
    cue(14.0, "dawn.py", "def draw_sky_and_water", "cv.disc(sun_x, sun_y, 5"),
    cue(16.0, "sound.py", "def water", "return out"),
    cue(18.0, "dawn.py", "def draw_motes", "cv.disc(x, y, 0.9"),
]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "heron-at-dawn.rwl")
    audio = sound.to_pcm16(*sound.render())
    assert len(audio) == dawn.FRAMES * sound.SAMPLE_RATE // dawn.FPS * 4
    header = dict(version=1, title="Heron at Dawn", cols=dawn.W, rows=dawn.H,
                  fps=dawn.FPS, frames=dawn.FRAMES,
                  background="#%02x%02x%02x" % dawn.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=MARKERS, audio="audio.pcm")
    frames = b"".join(dawn.cells(dawn.frame(n)) for n in range(dawn.FRAMES))
    with ZipFile(out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        add(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())
    print("%s: %d frames at %d fps, %.1f s" % (out, dawn.FRAMES, dawn.FPS, dawn.LOOP))


if __name__ == "__main__":
    main()
