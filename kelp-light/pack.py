"""Build kelp-light.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                 # writes kelp-light.rwl in this folder
    python pack.py out.rwl         # or anywhere you like

Standard library only. Takes about half a minute: the sound and all 720
frames are computed in plain Python. Writes only the .rwl file, with fixed
timestamps, so running it twice gives the same bytes.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import kelp
import score
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["kelp.py", "score.py", "sound.py", "pack.py"]


def cue(seconds, file, first, last=None):
    """A Follow marker: a moment in the loop and the source lines that explain it."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = dict(frame=round(seconds * score.FPS), file="source/" + file, line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


# Each moment points at the code that explains what you see or hear then.
MARKERS = [
    cue(0.0, "score.py", "def minnaert_radius_mm", "return 3.26 / freq"),
    cue(1.5, "sound.py", "def ping", "return out"),
    cue(3.0, "kelp.py", "def bubbles", "return cells"),
    cue(4.5, "kelp.py", "class Kelp", "return dots"),
    cue(6.0, "score.py", "CHORDS = [", '("Aadd9"'),
    cue(7.5, "sound.py", "def pad_and_sub", "mix.add(start, drone(score.hz(root)"),
    cue(9.0, "kelp.py", "class Rays", "return light * math.exp"),
    cue(10.5, "kelp.py", "def water_color", "return tuple(s * math.exp"),
    cue(12.0, "sound.py", "def swell", "mix.add(0, out"),
    cue(13.5, "kelp.py", "def caustics", "return max(0.0"),
    cue(15.0, "score.py", "def compose", "return bubbles"),
    cue(16.5, "kelp.py", "def draw_water", "self.cells[y][x] = (chr(0x2800"),
    cue(18.0, "sound.py", "def reverb", "allpass(wet, [int(556 * scale) + spread"),
    cue(19.5, "kelp.py", "def draw_kelp", "self.cells[y][x] = (QUADRANTS"),
    cue(21.0, "sound.py", "Phone speakers can barely", "SUB_TONE = wavetable"),
    cue(22.5, "kelp.py", "def cycle", "return math.tau"),
]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "kelp-light.rwl")
    audio = sound.to_pcm16(*sound.render())
    assert len(audio) == score.FRAMES * score.SAMPLE_RATE // score.FPS * 4
    header = dict(version=1, title="Kelp Light", cols=kelp.W, rows=kelp.H,
                  fps=score.FPS, frames=score.FRAMES,
                  background="#%02x%02x%02x" % kelp.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=MARKERS, audio="audio.pcm")
    frames = b"".join(kelp.cells(kelp.Frame(n)) for n in range(score.FRAMES))
    with ZipFile(out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        add(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())
    print("%s: %d frames at %d fps, %.1f s, %d bubbles"
          % (out, score.FRAMES, score.FPS, score.LOOP, len(score.compose())))


if __name__ == "__main__":
    main()
