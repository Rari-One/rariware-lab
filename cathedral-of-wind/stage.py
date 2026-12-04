"""Cathedral of Wind — master 60-second clock, chapters, and vectorized Braille canvas."""
import math
import numpy as np

W, H = 124, 45
FPS, FRAMES = 15, 900               # 60.0 s exact — 100% of the v1 frame cap
DOT_W, DOT_H = W * 2, H * 4         # 248 x 180 square-aspect Braille dot plane
CX, CY = DOT_W * 0.5, DOT_H * 0.5
BG_HEX = "#070912"
BG = np.array([7, 9, 18], dtype=np.uint8)
BITS = np.array([[1, 8], [2, 16], [4, 32], [64, 128]], dtype=np.uint16)
BLOCKS = " ▁▂▃▄▅▆▇█"

YY, XX = np.mgrid[:DOT_H, :DOT_W].astype(np.float64)

# Five 12-second chapters (180 frames = 4 musical bars each) following a breath of wind.
CHAPTERS = [
    (0,   180, "I · THE BELLOWS",      "WIND CELLAR",    "16'  8' FLUTE"),
    (180, 360, "II · THE CONSOLE",     "OAK GALLERY",    "+ 8' PRIN  4' OCT"),
    (360, 540, "III · THE PIPE CHEST", "TIN & COPPER",   "+ 2'  MIXTURE III"),
    (540, 720, "IV · THE ROSE WINDOW", "GOTHIC NAVE",    "+ 8' TRUMPET TUTTI"),
    (720, 900, "V · THE VAULT",        "PICARDY STONE",  "RELEASE TO ROOM"),
]


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / max(e1 - e0, 1e-9))
    return t * t * (3.0 - 2.0 * t)


def chapter_info(frame):
    idx = min(len(CHAPTERS) - 1, frame // 180)
    start, end, title, place, reg = CHAPTERS[idx]
    local = (frame - start) / (end - start)
    return idx, local, title, place, reg


class Canvas:
    """248 x 180 Braille dot plane with alpha blending, additive glow, and fast primitives."""

    def __init__(self):
        self.field = np.zeros((DOT_H, DOT_W), dtype=bool)
        self.color = np.zeros((DOT_H, DOT_W, 3), dtype=np.float64)

    def paint(self, mask, rgb, alpha=1.0):
        if not np.any(mask):
            return
        c = np.asarray(rgb, dtype=np.float64)
        if alpha >= 0.999:
            self.field |= mask
            self.color[mask] = c
        else:
            ex = self.field & mask
            fr = (~self.field) & mask
            if np.any(ex):
                self.color[ex] = (1.0 - alpha) * self.color[ex] + alpha * c
            if np.any(fr):
                self.field |= fr
                self.color[fr] = c

    def add_glow(self, mask, rgb, strength=1.0):
        if not np.any(mask):
            return
        c = np.asarray(rgb, dtype=np.float64) * strength
        ex = self.field & mask
        fr = (~self.field) & mask
        if np.any(ex):
            self.color[ex] = np.clip(self.color[ex] + c, 0.0, 255.0)
        if np.any(fr):
            self.field |= fr
            self.color[fr] = np.clip(c, 0.0, 255.0)

    def disc(self, cx, cy, rad, rgb):
        m = ((XX - cx) ** 2 + (YY - cy) ** 2) <= (rad * rad)
        self.paint(m, rgb)

    def ring(self, cx, cy, r_in, r_out, rgb):
        r2 = (XX - cx) ** 2 + (YY - cy) ** 2
        self.paint((r2 >= r_in * r_in) & (r2 <= r_out * r_out), rgb)

    def rect(self, x0, y0, x1, y1, rgb, alpha=1.0):
        m = (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)
        self.paint(m, rgb, alpha=alpha)

    def segment(self, x0, y0, x1, y1, thick, rgb, glow=False):
        vx, vy = x1 - x0, y1 - y0
        l2 = vx * vx + vy * vy
        if l2 < 1e-6:
            return
        pad = thick + 2.0
        bx0 = max(0, int(math.floor(min(x0, x1) - pad)))
        bx1 = min(DOT_W, int(math.ceil(max(x0, x1) + pad)))
        by0 = max(0, int(math.floor(min(y0, y1) - pad)))
        by1 = min(DOT_H, int(math.ceil(max(y0, y1) + pad)))
        if bx0 >= bx1 or by0 >= by1:
            return
        gx = XX[by0:by1, bx0:bx1]
        gy = YY[by0:by1, bx0:bx1]
        t = np.clip(((gx - x0) * vx + (gy - y0) * vy) / l2, 0.0, 1.0)
        m = ((gx - (x0 + t * vx)) ** 2 + (gy - (y0 + t * vy)) ** 2) <= (thick * thick)
        if not np.any(m):
            return
        sub_f = self.field[by0:by1, bx0:bx1]
        sub_c = self.color[by0:by1, bx0:bx1]
        c = np.asarray(rgb, dtype=np.float64)
        if glow:
            ex = sub_f & m
            fr = (~sub_f) & m
            if np.any(ex):
                sub_c[ex] = np.clip(sub_c[ex] + c, 0.0, 255.0)
            if np.any(fr):
                sub_f |= fr
                sub_c[fr] = np.clip(c, 0.0, 255.0)
        else:
            sub_f |= m
            sub_c[m] = c

    def points(self, xs, ys, rgbs, radius=0.0):
        ix = np.rint(xs).astype(np.int32)
        iy = np.rint(ys).astype(np.int32)
        ok = (ix >= 0) & (ix < DOT_W) & (iy >= 0) & (iy < DOT_H)
        if not np.any(ok):
            return
        ix, iy = ix[ok], iy[ok]
        col = np.asarray(rgbs, dtype=np.float64)
        if col.ndim == 2:
            col = col[ok]
        if radius <= 0.6:
            self.field[iy, ix] = True
            self.color[iy, ix] = col
        else:
            r_int = int(math.ceil(radius))
            for dy in range(-r_int, r_int + 1):
                for dx in range(-r_int, r_int + 1):
                    if dx * dx + dy * dy <= radius * radius:
                        jx, jy = ix + dx, iy + dy
                        v = (jx >= 0) & (jx < DOT_W) & (jy >= 0) & (jy < DOT_H)
                        if np.any(v):
                            self.field[jy[v], jx[v]] = True
                            self.color[jy[v], jx[v]] = col[v] if col.ndim == 2 else col

    def fade(self, factor):
        if factor < 0.999:
            self.color[self.field] = BG[None, :] + (self.color[self.field] - BG[None, :]) * factor

    def composite_over(self, other, alpha):
        """Crossfade another chapter canvas over this one."""
        if alpha <= 0.001:
            return
        if alpha >= 0.999:
            self.field = other.field.copy()
            self.color = other.color.copy()
            return
        self.fade(1.0 - alpha)
        m = other.field
        if np.any(m):
            oc = BG[None, :] + (other.color[m] - BG[None, :]) * alpha
            both = self.field & m
            only = (~self.field) & m
            if np.any(both):
                self.color[both] = np.clip(self.color[both] + oc[both[m]] - BG[None, :] * 0.4, 0.0, 255.0)
            if np.any(only):
                self.field |= only
                self.color[only] = oc[only[m]]

    def to_cells(self):
        """Pack the 248 x 180 Braille plane into a (45, 124) structured cell array."""
        dots = self.field.reshape(H, 4, W, 2)
        masks = (dots * BITS[None, :, None, :]).sum(axis=(1, 3))
        sums = (self.color * self.field[:, :, None]).reshape(H, 4, W, 2, 3).sum(axis=(1, 3))
        counts = np.maximum(1, dots.sum(axis=(1, 3)))[:, :, None]
        rgb = np.clip(np.rint(sums / counts), 0, 255).astype(np.uint8)
        cells = np.zeros((H, W), dtype=[("glyph", "<u2"), ("ink", "u1", 3)])
        cells["glyph"] = np.where(masks > 0, 0x2800 + masks, 32)
        cells["ink"] = np.where(masks[:, :, None] > 0, rgb, BG)
        return cells


def put_text(cells, row, col, text, rgb):
    for i, ch in enumerate(text):
        c = col + i
        if 0 <= row < H and 0 <= c < W:
            cells[row, c]["glyph"] = ord(ch)
            cells[row, c]["ink"] = rgb
