"""The Rain Loom: original drawing and sound from one timed score."""
from array import array
from math import cos, exp, pi, sin, sqrt, tau
import random
import struct
import sys

COLS, ROWS, FPS, SECONDS, RATE = 63, 56, 24, 20, 48000
FRAMES = FPS * SECONDS
W, H = COLS * 2, ROWS * 4
BG = (7, 13, 22)
INK, STEEL, GOLD = (34, 61, 75), (68, 107, 120), (220, 154, 79)
PALE = (252, 223, 150)
LEFT, RIGHT = 24, 101
FIRST, SPACING, TRAVEL = 2.5, 0.96, 0.80
NOTES = (57, 64, 60, 67, 62, 69, 64, 72, 67, 64, 60, 57)
PICKS = tuple((FIRST + i*SPACING, 102 + 7*i, i%2, note)
              for i, note in enumerate(NOTES))
DROPS = random.Random(718)
RAIN = [(DROPS.randrange(18, 110), DROPS.random(), DROPS.choice((3, 4, 5, 6)),
         DROPS.randrange(2, 8)) for _ in range(41)]
# Braille's bit order is down the left, down the right, then the bottom pair.
DOT = ((1, 8), (2, 16), (4, 32), (64, 128))
CELL = struct.Struct("<HBBB")
EMPTY = CELL.pack(32, *BG)


def clamp(t):
    return max(0.0, min(t, 1.0))


def smooth(t):
    """Smoothstep lets the shuttle start and stop without a hard jerk."""
    t = clamp(t)
    return t*t*(3-2*t)


def shade(color, weight):
    return tuple(round(a+(b-a)*weight) for a,b in zip(BG,color))


def carriage(progress, reverse):
    f = smooth(progress)
    return RIGHT - (RIGHT-LEFT)*f if reverse else LEFT + (RIGHT-LEFT)*f


class Canvas:
    """Eight luminous dots share an RGB cell; average only the lit dots."""
    def __init__(self):
        self.dots, self.letters = {}, {}

    def dot(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            self.dots[x,y] = color

    def line(self, x, y, xx, yy, color):
        # Sample the major axis so shallow and steep threads are continuous.
        n = max(1,abs(xx-x),abs(yy-y))
        for i in range(n+1):
            self.dot(round(x+(xx-x)*i/n),round(y+(yy-y)*i/n),color)

    def label(self, y, value, color):
        x = (COLS-len(value))//2
        for i,ch in enumerate(value):
            self.letters[x+i,y] = ch,color

    def encode(self):
        packed = bytearray(EMPTY * (COLS*ROWS))
        sums = {}
        for (x,y), (r,g,b) in self.dots.items():
            key = x//2,y//4
            a = sums.setdefault(key,[0,0,0,0,0])
            a[0] |= DOT[y%4][x%2]
            a[1] += r
            a[2] += g
            a[3] += b
            a[4] += 1
        for (x,y),(mask,r,g,b,n) in sums.items():
            CELL.pack_into(packed,5*(y*COLS+x),0x2800+mask,r//n,g//n,b//n)
        for (x,y),(ch,color) in self.letters.items():
            CELL.pack_into(packed,5*(y*COLS+x),ord(ch),*color)
        return bytes(packed)


def draw_rain(c, t):
    """Integer cycles per loop; drops fade at both ends of their fall."""
    for x,offset,cycles,length in RAIN:
        phase = (offset + cycles*t/SECONDS) % 1
        y = round(39+50*phase)
        fade = min(1,7*phase,10*(1-phase))
        for j in range(length):
            c.dot(x,y-j,shade((79,146,182),fade*(1-j/length)*0.70))
    # Individual drops home in on the end of the shuttle before it starts.
    for start,y,reverse,_ in PICKS:
        p = (t-start+0.62)/0.62
        if 0 <= p < 1:
            x = RIGHT if reverse else LEFT
            tip = round(49+(y-49)*p*p)
            for j in range(14):
                c.dot(x,tip-j,shade((121,209,233),(1-j/14)*smooth(8*p)))
            c.dot(x+1,tip,PALE)


def draw_loom(c):
    """Sparse warp threads should still show through the wash of the cloth."""
    for x in range(LEFT,RIGHT+1,3):
        for y in range(97,188,3):
            c.dot(x,y,INK)
    for x in (16,18,107,109):
        c.line(x,89,x,190,STEEL if x in (18,107) else INK)
    for y in (86,88,91,189,191):
        c.line(14,y,111,y, STEEL if y in (88,189) else INK)
        for x in (14,19,106,111):
            c.dot(x,y,GOLD)
    for x in range(22,106,6):
        c.dot(x,89,GOLD)
        c.dot(x,190,STEEL)


def weave_pattern():
    """Alternating over-under dots carry a pair of interlocking wave crests."""
    cloth = {}
    for _,row,_,_ in PICKS:
        pts = []
        for y in range(row,row+7):
            for x in range(LEFT,RIGHT+1):
                u = (x-LEFT)/(RIGHT-LEFT)
                v = (y-102)/84
                folds = (sin(tau*(1.2*u-0.9*v))+sin(tau*(0.65*u+1.4*v)))*0.5
                ridge = clamp((abs(folds)-0.26)*1.38)
                over = ((x//2+y//2)%2 == 0)
                if not over and (x+3*y)%5 not in (0,1):
                    continue
                if x in (LEFT,LEFT+1,RIGHT-1,RIGHT):
                    color = GOLD if y%5 < 3 else (103,70,44)
                else:
                    cold = (32,81,154)
                    warm = (119,228,217) if folds > 0 else (82,150,224)
                    weight = ridge*(0.85 if over else 0.54)
                    color = tuple(round(a+(b-a)*weight) for a,b in zip(cold,warm))
                pts.append((x,y,color))
        cloth[row] = pts
    return cloth


CLOTH = weave_pattern()


def draw_cloth(c,t):
    """A row only exists on the side the shuttle has already crossed."""
    for i,(start,y,reverse,_) in enumerate(PICKS):
        if t < start:
            continue
        p = clamp((t-start)/TRAVEL)
        x_end = carriage(p,reverse)
        for x,yy,color in CLOTH[y]:
            if p < 1 and ((not reverse and x>x_end) or (reverse and x<x_end)):
                continue
            # The finished cloth evaporates bottom first into the next rain.
            wash = smooth((t-(18.75-0.19*i+0.22*sin(x*0.17)))/0.95)
            if wash < 1:
                c.dot(x,yy,shade(color,1-wash) if wash else color)
        if p < 1:
            x = round(x_end)
            sign = -1 if reverse else 1
            for j in range(10):
                c.dot(x-sign*j,y+3,shade(GOLD,1-j/11))
            for dx in range(-5,6):
                for dy in range(-3,4):
                    if abs(dx)/6+abs(dy)/4 <= 1:
                        c.dot(x+dx,y+3+dy,PALE if abs(dy)<2 else GOLD)
            c.dot(x,y+3,(255,248,211))


def frame(n):
    t = n/FPS
    c = Canvas()
    draw_rain(c,t)
    draw_loom(c)
    draw_cloth(c,t)
    for x,y in ((13,32),(112,32),(13,199),(112,199)):
        c.line(x-2,y,x+2,y,STEEL)
        c.line(x,y-2,x,y+2,STEEL)
    c.label(5,"T H E   R A I N   L O O M",PALE)
    c.label(7,"E T U D E   F O R   W A T E R   /   0 1",STEEL)
    c.label(51,"R A I N   /   W A R P   /   W E F T",STEEL)
    return c.encode()


def sound():
    """Damped partials sound struck. Pan the ring along the shuttle's path."""
    samples = SECONDS*RATE
    left, right = array("f",[0])*samples, array("f",[0])*samples

    def strike(at,note,volume,decay,pan):
        f = 440 * 2**((note-69)/12)
        for i in range(round((decay*6)*RATE)):
            t = i/RATE
            # A fast attack and a quicker-decaying bright partial soften clicks.
            env = min(1,t/0.009)*exp(-t/decay)*min(1,(decay*6-t)/0.03)
            voice = sin(tau*f*t)+0.32*exp(-8*t)*sin(tau*f*2.013*t)
            p = clamp(pan(t))
            k = (round(at*RATE)+i)%samples
            left[k] += volume*voice*env*sqrt(1-p)
            right[k] += volume*voice*env*sqrt(p)

    for i,(at,_,reverse,note) in enumerate(PICKS):
        strike(at-0.125,note+19,0.047,0.10,lambda t,r=reverse: 0.16+0.68*r)
        strike(at,note,0.19,0.43,lambda t,r=reverse:
               0.14+0.72*(carriage(t/TRAVEL,r)-LEFT)/(RIGHT-LEFT))
        strike(at+TRAVEL,note+12,0.070,0.22,lambda t,r=reverse: 0.84-0.68*r)
        if i%4 == 0:
            strike(at,note-12,0.095,0.85,lambda t: 0.5)
    for at,note,pan in ((0.42,81,0.31),(1.18,76,0.64),(1.90,84,0.49),
                        (15.23,72,0.58),(16.10,69,0.34),(17.47,64,0.54),
                        (18.77,76,0.70),(19.46,81,0.39)):
        strike(at,note,0.050,0.24,lambda t,p=pan: p)
    # Quantize to stereo signed 16-bit PCM at the very end.
    pcm = array("h")
    for a,b in zip(left,right):
        pcm.extend((round(max(-1,min(1,a))*32767),round(max(-1,min(1,b))*32767)))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()
