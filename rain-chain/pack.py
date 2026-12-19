"""Build rain-chain.rwl for the Lab Player: frames, sound, source, markers.

    python pack.py                 # writes rain-chain.rwl in this folder
    python pack.py out.rwl         # or anywhere you like

Standard library only. Fixed timestamps, so running it twice gives
the same bytes.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import chain
import score
import sound

HERE = Path(__file__).resolve().parent
SOURCES = ["chain.py", "score.py", "sound.py", "pack.py"]


def cue(seconds, file, first, last=None):
    """A Follow marker, found by searching the source, not hard-coded."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1)
                    if i > after and text in line)

    marker = dict(frame=round(seconds * score.FPS), file="source/" + file,
                  line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


# Each moment points at the code behind what you see or hear then.
MARKERS = [
    cue(0.0, "score.py", "def compose", "return droplets"),
    cue(2.0, "chain.py", "def draw_chain", "self.put(CHAIN_X, y + 1"),
    cue(4.0, "sound.py", "def link_note", "return out"),
    cue(6.0, "score.py", "def link_times", "return out"),
    cue(8.0, "chain.py", "def draw_droplets", "lerp(BACKGROUND, bright"),
    cue(10.0, "sound.py", "def splash", "return out"),
    cue(12.0, "chain.py", "def draw_basin", "lerp(BACKGROUND, rgb, 0.6)"),
    cue(14.0, "sound.py", "def rain_bed", "return out"),
    cue(16.0, "chain.py", "def draw_rain", "lerp(BACKGROUND, rgb, 0.5)"),
    cue(18.0, "score.py", "SCALE = [", "196.00]"),
]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "rain-chain.rwl")
    audio = sound.to_pcm16(*sound.render())
    assert len(audio) == score.FRAMES * score.SAMPLE_RATE // score.FPS * 4
    header = dict(version=1, title="Rain Chain", cols=chain.W, rows=chain.H,
                  fps=score.FPS, frames=score.FRAMES,
                  background="#%02x%02x%02x" % chain.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=MARKERS, audio="audio.pcm")
    frames = b"".join(chain.cells(chain.Frame(n))
                      for n in range(score.FRAMES))
    with ZipFile(out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        license_path = HERE.parent / "LICENSE"
        if license_path.exists():
            add(archive, "LICENSE.txt", license_path.read_bytes())
    print("%s: %d frames at %d fps, %.1f s, %d droplets"
          % (out, score.FRAMES, score.FPS, score.LOOP,
             len(score.compose())))


if __name__ == "__main__":
    main()
