"""Build latent-tide.rwl for the Lab Player: frames, sound, source and Follow markers.

    python pack.py                        # writes latent-tide.rwl in this folder
    python pack.py --key lydian out.rwl

Takes the same --seed and --key flags as synth.py, so a package always
matches a WAV rendered with the same flags. Needs NumPy for the sound.
Writes only the .rwl file, with fixed timestamps, so the same flags always
give the same bytes.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import latent_tide
import score
import synth

HERE = Path(__file__).resolve().parent
SOURCES = ["latent_tide.py", "score.py", "synth.py", "pack.py"]


def cue(frame, file, first, last=None):
    """A Follow marker: a frame and the source lines that explain it."""
    lines = (HERE / file).read_text(encoding="utf-8").splitlines()

    def locate(text, after=0):
        return next(i for i, line in enumerate(lines, 1) if i > after and text in line)

    marker = dict(frame=frame, file="source/" + file, line=locate(first))
    if last:
        marker["endLine"] = locate(last, marker["line"])
    return marker


def markers():
    at = lambda seconds: int(round(seconds * score.FPS))
    return [
        # Act 1: carrier sleep
        cue(0, "latent_tide.py", "def draw_tide", "c.dot(sx, y * 4 + 1"),
        cue(at(1.5), "synth.py", "def carrier", "return g * hum(cycles)"),
        cue(at(3.0), "latent_tide.py", "def draw_beacon", "(HORIZON + 0.4"),
        cue(at(4.0), "synth.py", "def ping", "return pan(0.16"),
        cue(at(5.0), "latent_tide.py", "def draw_carrier", "c.dot(sx, y * 4, mix(color, ICE"),
        # Act 2: constellation wake
        cue(at(score.WAKE), "score.py", "def constellation", "return nodes, edges"),
        cue(at(7.5), "latent_tide.py", "def project", "return px, py"),
        cue(at(9.0), "synth.py", "def glass", "return pan(0.11"),
        cue(at(10.5), "latent_tide.py", "def draw_structure", "c.put(x, y, ch, color, light, 0.6)"),
        cue(at(12.0), "synth.py", "def memory", "return pan(0.16"),
        # Act 3: electric-blue rain
        cue(at(score.RAIN), "score.py", "def rain", "return drops"),
        cue(at(14.0), "latent_tide.py", "def draw_rain", "c.dot(2 * x, row * 4"),
        cue(at(15.5), "synth.py", "def pluck", "return pan(0.17"),
        cue(at(17.0), "latent_tide.py", "def draw_ripples", "math.exp(-u / 0.3)), light)"),
        cue(at(18.0), "latent_tide.py", "def draw_aurora", "c.dot(sx, by, color, 0.12"),
        cue(at(19.0), "synth.py", "def choir", "return g * left, g * right"),
        # Act 4: the fold back to stillness
        cue(at(score.FOLD), "latent_tide.py", "def draw_embers", "else \"·\", hue, light, 0.3)"),
        cue(at(22.0), "score.py", "# The fold:", "add(n[\"off\"], \"glass\""),
        cue(at(23.5), "synth.py", "def room", "return wet_l * 0.5"),
        cue(at(25.0), "synth.py", "def wrap_add", "rest = rest[n:]"),
    ]


def add(archive, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def main():
    ap = argparse.ArgumentParser(description="Package Latent Tide for the Lab Player.")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--key", choices=sorted(score.KEYS))
    ap.add_argument("out", nargs="?", default=str(HERE / "latent-tide.rwl"))
    a = ap.parse_args()
    options = dict(seed=a.seed, key=a.key)

    dream = latent_tide.Dream(**options)
    s, mix = synth.render(**options)
    audio = synth.to_pcm16(mix)
    assert len(audio) == dream.frames * score.SAMPLE_RATE // score.FPS * 4

    header = dict(version=1, title="Latent Tide", cols=latent_tide.W, rows=latent_tide.H,
                  fps=score.FPS, frames=dream.frames,
                  background="#%02x%02x%02x" % latent_tide.BACKGROUND,
                  sources=["source/" + f for f in SOURCES],
                  markers=markers(),
                  audio="audio.pcm")
    frames = b"".join(latent_tide.cells(dream.frame(n)) for n in range(dream.frames))

    with ZipFile(a.out, "w") as archive:
        add(archive, "manifest.json", json.dumps(header, indent=1))
        add(archive, "frames.bin", frames)
        add(archive, "audio.pcm", audio)
        for f in SOURCES:
            add(archive, "source/" + f, (HERE / f).read_bytes())
        add(archive, "LICENSE.txt", (HERE.parent / "LICENSE").read_bytes())
    print("%s: %d frames at %d fps, %.3f s, %s / seed %d"
          % (a.out, dream.frames, score.FPS, dream.frames / score.FPS, s["key"], s["seed"]))


if __name__ == "__main__":
    main()
