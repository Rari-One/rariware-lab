"""Render a self-contained Lab Player work from the score and elevation."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

import numpy as np
from facade import H, W, scene
from score import BEAT, BARS, FPS, SECONDS, SECTIONS
from wind import render
from notation import export

HERE = Path(__file__).resolve().parent
COLS, ROWS = W//2, H//4
BG = "#0a0e16"
BITS = np.array([[1,8],[2,16],[4,32],[64,128]], dtype=np.uint16)
CELL = np.dtype([("ch","<u2"),("ink","u1",3)])


def picture(frame):
    seconds=frame/FPS
    bar=frame//round(4*BEAT*FPS)
    dots=np.asarray(scene(seconds)).reshape(ROWS,4,COLS,2,3).transpose(0,2,1,3,4)
    lit=dots.max(axis=4)>36
    cells=np.zeros((ROWS,COLS),dtype=CELL)
    cells["ch"]=0x2800+(lit*BITS).sum(axis=(2,3))
    # Pick the brightest dot's ink, preserving the notes of light on the mouths.
    dots=dots.reshape(ROWS,COLS,8,3)
    brightest=dots.max(axis=3).argmax(axis=2)
    cells["ink"]=dots[np.arange(ROWS)[:,None],np.arange(COLS),brightest]
    def label(x,y,s,rgb):
        cells["ch"][y,x:x+len(s)]=[ord(c) for c in s]
        cells["ink"][y,x:x+len(s)]=rgb
    label(4,0,"THE WEIGHT OF AIR",(232,215,180))
    label(57,0,"ELEVATION FOR ORGAN",(150,164,178))
    label(110,0,SECTIONS[bar//4],(196,175,144))
    label(5,39,"UPPER MANUAL",(153,171,177))
    label(60,39,f"MEASURE  {bar+1:02} / 16",(220,204,172))
    label(121,39,"D  /  4/4",(153,171,177))
    return cells.tobytes()


def build():
    sources={f"source/{name}":(HERE/name).read_bytes()
             for name in ("score.py","wind.py","facade.py","notation.py","pack.py")}
    first=next(i for i,line in enumerate(sources["source/score.py"].decode().splitlines(),1)
               if line.startswith("BARS ="))+1
    ticks=round(4*BEAT*FPS)
    manifest=dict(version=1,title="The Weight of Air",cols=COLS,rows=ROWS,fps=FPS,
                  frames=round(SECONDS*FPS),background=BG,audio="audio.pcm",sources=list(sources),
                  markers=[dict(frame=i*ticks,file="source/score.py",line=first+i) for i in range(len(BARS))])
    members={"manifest.json":json.dumps(manifest).encode(),
             "frames.bin":b"".join(picture(i) for i in range(manifest["frames"])),
             "audio.pcm":render(),**sources,"LICENSE.txt":(HERE.parent/"LICENSE").read_bytes()}
    with ZipFile(HERE/"the-weight-of-air.rwl","w") as z:
        for name,body in members.items():
            info=ZipInfo(name)
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,body)


if __name__=="__main__":
    build()
    export(HERE/"the-weight-of-air.musicxml")
