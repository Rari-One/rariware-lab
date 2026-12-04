"""An organ elevation drawn on a 288 by 160 dot grid."""
from math import cos, pi, sin
import numpy as np
from PIL import Image, ImageDraw
from score import BEAT, NOTES

W, H = 288, 160
STONE = (99, 100, 111)
SHADE = (49, 53, 70)
GOLD = (186, 135, 74)
SILVER = (155, 176, 180)
GLOW = ((255, 220, 137), (166, 212, 221), (197, 173, 224), (229, 157, 113))


def arch(d, cx, foot, half, rise, ink):
    # Two circular arcs meet; moving their centers apart makes the pointed crown.
    flank = [((2*cos(t)-1)*half, -sin(t)*rise/.8660254)
             for t in np.linspace(0,pi/3,48)]
    for side in (-1,1):
        d.line([(round(cx+side*x),round(foot+y)) for x,y in flank], fill=ink)


def stonework():
    im = Image.new("RGB",(W,H))
    d = ImageDraw.Draw(im)
    for cx in (-4, 48, 240, 292):
        for gap in (0,3,8):
            arch(d,cx,61,29-gap,47-gap, SHADE if gap!=3 else STONE)
        for x in (cx-22,cx+22):
            d.line((x,61,x,114),fill=STONE)
            d.line((x+2,61,x+2,114),fill=SHADE)
        for i in (-1,0,1):
            x=cx+i*9
            d.line((x,61-abs(i)*2,x,99),fill=(60,89,111))
            arch(d,x,66,4,14,(89,124,136))
            for y in range(70,98,8):
                d.polygon([(x,y-3),(x+2,y),(x,y+3),(x-2,y)],fill=(68,96,121))
    # Perspective ribs fan out from the capitals above the organ loft.
    for side in (-1,1):
        for j in range(4):
            d.line([(144+side*(123-j*6),85),(144+side*(111-j*8),52),
                    (144+side*(83-j*12),28),(144+side*(40-j*13),9)],fill=SHADE)
    d.line((5,114,282,114),fill=GOLD)
    for x in range(10,282,6):
        d.line((x,116,x+2,121,x+4,116),fill=(97,70,50))
    d.line((7,123,281,123),fill=STONE)
    return im


def rank_plan():
    # Pitch increases as pipe length falls. Alternate sides of each tower.
    banks=[(23,59,3,0),(63,106,1,0),(110,178,0,0),(182,225,2,0),(229,265,3,1)]
    pipes=[]
    for left,right,voice,side in banks:
        pitches=sorted({n.pitch for n in NOTES if n.voice==voice})
        if voice==3: pitches=pitches[side::2]
        width=(right-left+1)/len(pitches)
        for k,p in enumerate(pitches):
            slot=(len(pitches)-1)//2 + ((k+1)//2)*(1 if k%2 else -1)
            x=round(left+(slot+.5)*width)
            length=round((85 if voice in (0,3) else 68)*2**(-(p-pitches[0])/22))
            pipes.append((x,max(3,round(width)-1),105-length,voice,p))
    return pipes


PIPES=rank_plan()
BASE=stonework()
d=ImageDraw.Draw(BASE)
for left,right,peak in [(20,61,13),(61,108,31),(108,180,12),(180,227,31),(227,268,13)]:
    mid=(left+right)//2
    d.polygon([(left,108),(left,peak+18),(mid,peak),(right,peak+18),(right,108)],fill=(18,16,23))
    for y,ink in [(0,GOLD),(3,(119,80,48)),(6,(83,57,47))]:
        d.line([(left,peak+18+y),(mid,peak+y),(right,peak+18+y)],fill=ink)
    for x in (left,right):
        d.line((x,peak+18,x,111),fill=GOLD)
        d.line((x+1,peak+20,x+1,110),fill=(96,67,52))
    d.ellipse((mid-2,peak-4,mid+2,peak),outline=GOLD)
for x,width,top,voice,pitch in PIPES:
    l=x-width//2
    r=l+width-1
    d.rectangle((l,top,r,98),fill=(57,72,84))
    d.line((l,top,l,97),fill=SILVER)
    d.line((l,top,r,top),fill=(203,191,161))
    d.line((r,top+1,r,97),fill=(81,97,110))
    d.polygon([(l,98),(r,98),(x,105)],fill=(104,113,119))
    d.line((l,92,r,91),fill=(14,18,28))
for y,ink in [(106,GOLD),(108,(94,61,42)),(111,(212,158,81))]:
    d.line((18,y,270,y),fill=ink)
# One seated player gives the facade a human scale.
d.rectangle((138,111,151,116),fill=(62,39,32))
d.line((138,112,151,112),fill=(200,182,140))
d.ellipse((142,107,145,110),fill=(180,151,127))
d.line((144,111,143,117,148,118,149,121),fill=(146,120,101),width=2)
d.line((142,113,139,112),fill=(186,161,137))
d.line((139,118,145,118),fill=GOLD)
d.line((140,119,140,122),fill=GOLD)


def staff_y(name):
    step=(int(name[-1])-4)*7+"CDEFGAB".index(name[0])
    return 149-step*1.55


def scene(seconds):
    im=BASE.copy()
    d=ImageDraw.Draw(im)
    beat=seconds/BEAT
    phrase=int(beat//16)
    for y in range(5):
        h=round(149-(2+2*y)*1.55)
        d.line((9,h,279,h),fill=(56,62,76))
    for b in range(5):
        x=10+b*67
        d.line((x,134,x,146),fill=STONE)
    for n in NOTES:
        age=beat-n.beat
        active=0<=age<n.length-.035
        if n.voice==0 and n.bar//4==phrase:
            x=14+round((n.beat%16)*16.75)
            y=round(staff_y(n.name))
            ink=GLOW[0] if active else (156,164,167)
            d.ellipse((x-2,y-1,x+2,y+1),outline=ink,fill=ink if n.length<2 else None)
            stem=1 if y<139 else -1
            sx=x-2 if stem==1 else x+2
            d.line((sx,y,sx,y+stem*7),fill=ink)
            if n.length==.5:d.line((sx,y+stem*7,sx+3,y+stem*4),fill=ink)
            if n.length in (1.5,3):d.point((x+4,y),fill=ink)
            if n.name[1:-1]=="#":d.line((x-5,y-2,x-5,y+2),fill=ink);d.point((x-6,y),fill=ink)
            for ledger in (149,130):
                if (ledger==149 and y>=149) or (ledger==130 and y<=130):
                    d.line((x-3,ledger,x+3,ledger),fill=ink)
        if active:
            for x,width,top,voice,p in PIPES:
                if voice==n.voice and p==n.pitch:
                    ink=GLOW[voice]
                    d.line((x,top+1,x,89),fill=ink)
                    d.line((x-width//2,93,x+(width-1)//2,92),fill=ink)
                    d.point((x,104),fill=ink)
    x=14+round((beat%16)*16.75)
    d.polygon([(x-2,153),(x+2,153),(x,150)],fill=GLOW[0])
    return im
