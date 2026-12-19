"""Build the Lab Player artwork next to this script. Python 3.10+, no deps."""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.dont_write_bytecode = True
import loom

HERE = Path(__file__).resolve().parent
SOURCES = ("loom.py", "pack.py")


def cue(frame, first, last):
    lines = (HERE/"loom.py").read_text(encoding="utf-8").splitlines()
    a = next(i for i,s in enumerate(lines,1) if first in s)
    b = next(i for i,s in enumerate(lines,1) if last in s and i>a)
    return dict(frame=frame, file="source/loom.py", line=a, endLine=b)


def add(z, name, data):
    entry = ZipInfo(name, (1980,1,1,0,0,0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    z.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=9)


def main():
    markers = [
        cue(0,"def draw_rain","y = round"),
        cue(60,"def carriage","return RIGHT"),
        cue(120,"def draw_cloth","for x,yy,color"),
        cue(192,"def weave_pattern","ridge = clamp"),
        cue(274,"def strike","right[k] +="),
        cue(382,"# The finished cloth evaporates","if wash < 1"),
    ]
    m = dict(version=1,title="The Rain Loom",cols=loom.COLS,rows=loom.ROWS,
             fps=loom.FPS,frames=loom.FRAMES,background="#%02x%02x%02x"%loom.BG,
             sources=["source/"+n for n in SOURCES],markers=markers,audio="audio.pcm")
    frames=b"".join(loom.frame(i) for i in range(loom.FRAMES))
    pcm=loom.sound()
    assert len(frames)==5*loom.COLS*loom.ROWS*loom.FRAMES
    assert len(pcm)==4*loom.RATE*loom.SECONDS
    out=HERE/"the-rain-loom.rwl"
    with ZipFile(out,"w") as z:
        add(z,"manifest.json",json.dumps(m,indent=2)+"\n")
        add(z,"frames.bin",frames)
        add(z,"audio.pcm",pcm)
        for n in SOURCES:
            add(z,"source/"+n,(HERE/n).read_bytes())
        add(z,"LICENSE.txt",(HERE/"LICENSE").read_bytes())
    print(f"{out.name}: {loom.FRAMES} frames, {loom.FPS} fps, {loom.SECONDS}s stereo")


if __name__=="__main__":
    main()
