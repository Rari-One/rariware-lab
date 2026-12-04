"""Cathedral of Wind — Chapters IV & V: Stained-Glass Rose Window and Ribbed Gothic Vault."""
import math
import numpy as np

from score import active_notes, voice_energies
from stage import CX, CY, DOT_H, DOT_W, XX, YY, Canvas, smoothstep

_RNG = np.random.default_rng(1750)
_NOISE = _RNG.random((DOT_H, DOT_W))
_MOTE_X = _RNG.uniform(20.0, DOT_W - 20.0, 110)
_MOTE_Y = _RNG.uniform(16.0, DOT_H - 16.0, 110)
_MOTE_S = _RNG.uniform(0.45, 1.25, 110)

# Jewel-toned stained-glass cathedral palette: ruby, sapphire, emerald, molten amber.
GLASS_PALETTE = (
    (236, 62, 82),     # ruby
    (74, 142, 246),    # cobalt sapphire
    (64, 198, 134),    # emerald
    (252, 194, 82),    # cathedral amber
)


def render_rose_window(frame, local):
    """Chapter IV: colossal stained-glass Rose Window blazing on every Tutti Trumpet chord."""
    cv = Canvas()
    t = frame / 15.0
    energies = voice_energies(t)
    tutti_glow = 0.65 + 0.35 * max(energies)

    rcx, rcy = CX, 86.0
    r_rose = 64.0
    dx, dy = XX - rcx, YY - rcy
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    # Gothic stone nave pillars framing the left and right edges of the window.
    for px in (22.0, DOT_W - 22.0):
        cv.rect(px - 10.0, 16.0, px + 10.0, 166.0, (52, 54, 68))
        cv.segment(px - 10.0, 16.0, px - 10.0, 166.0, 1.1, (108, 106, 118))
        cv.segment(px + 10.0, 16.0, px + 10.0, 166.0, 1.1, (108, 106, 118))

    # Sweeping diagonal volumetric sunbeams pouring through the stained glass into the nave!
    beam_shift = math.sin(local * math.pi) * 14.0
    for b_i, (bx, col) in enumerate(((CX - 40.0, (236, 94, 112)),
                                     (CX,        (255, 206, 102)),
                                     (CX + 40.0, (96, 168, 252)))):
        d_b = np.abs((XX - (bx + beam_shift)) * 0.86 - (YY - 80.0) * 0.50)
        beam = (r > r_rose - 4.0) & (d_b < 22.0) & (_NOISE < 0.055 * tutti_glow * (1.0 - d_b / 22.0))
        cv.add_glow(beam, col, 0.72)

    # 12-fold radial stained-glass Rose Window with concentric rings & stone tracery!
    inside = r <= r_rose
    sector = np.floor(((ang + math.pi) / (2.0 * math.pi)) * 12.0).astype(np.int32) % 12
    # Radial stone spokes and three concentric tracery circles.
    deg = (np.degrees(ang) + 360.0) % 360.0
    spoke_d = np.minimum(deg % 30.0, 30.0 - deg % 30.0)
    tracery = inside & (
        (r >= r_rose - 3.6)
        | (np.abs(r - 45.0) <= 1.7)
        | (np.abs(r - 24.0) <= 1.6)
        | (np.abs(r - 10.0) <= 1.5)
        | ((r >= 10.0) & (spoke_d < (2.4 * 32.0 / np.maximum(r, 12.0))))
    )
    glass = inside & (~tracery)

    # Color each concentric ring & petal using the four voice energies so the window sings!
    if np.any(glass):
        rg = r[glass]
        sg = sector[glass]
        ring_idx = np.where(rg < 10.0, 3, np.where(rg < 24.0, 0, np.where(rg < 45.0, 1, 2)))
        col_idx = (sg + ring_idx) % 4
        # Petals flare brightly in sync with their voice's live energy envelope.
        e_lut = np.array([energies[0], energies[1], energies[2], energies[3]], dtype=np.float64)
        p_lut = np.array(GLASS_PALETTE, dtype=np.float64)
        boost = 0.52 + 0.58 * e_lut[ring_idx]
        # Subtle lead-came jewel shimmer inside each petal.
        shimmer = 0.82 + 0.18 * np.sin(rg * 0.35 + t * 2.2)
        cv.field |= glass
        cv.color[glass] = np.clip(p_lut[col_idx] * (boost * shimmer)[:, None], 0.0, 255.0)

    # Warm carved limestone tracery ribs framing the stained glass.
    cv.paint(tracery, (94, 88, 96))
    cv.ring(rcx, rcy, r_rose, r_rose + 3.2, (148, 134, 118))

    # Radiant golden sunburst center oculus pulsing with the Trumpet reed!
    cv.disc(rcx, rcy, 8.2, (255, 224 * tutti_glow, 118 * tutti_glow))
    cv.disc(rcx, rcy, 4.2, (255, 248, 214))

    # Expanding golden acoustic standing-wave rings pulsing on every new note onset!
    for v_idx, _, age_s, _ in active_notes(t):
        if v_idx == 0 and age_s < 1.2:
            rad = 12.0 + age_s * 68.0
            fade = (1.0 - age_s / 1.2) ** 1.3
            wave_m = (np.abs(r - rad) < 2.0) & (_NOISE < 0.65)
            cv.add_glow(wave_m, (255, 228, 138), fade * 0.85)

    return cv, []


def render_vault(frame, local):
    """Chapter V: soaring ribbed Gothic stone vault bathed in golden C-major Picardy light."""
    cv = Canvas()
    t = frame / 15.0
    energies = voice_energies(t)
    # Climax warmth through bars 16-18, then serene stone decay in the final bar (bar 19).
    picardy_warmth = (1.0 - smoothstep(0.72, 0.98, local)) * (0.65 + 0.35 * max(energies))

    vcx, vcy = CX, CY - 2.0
    dx, dy = XX - vcx, YY - vcy
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    # Warm golden cathedral light radiating outward from the central ceiling boss!
    sun_wash = (r < 98.0) & (_NOISE < 0.075 * picardy_warmth * (1.0 - r / 98.0))
    cv.add_glow(sun_wash, (255, 212, 118), 0.9)

    # Four pointed clerestory windows glowing softly in the four cardinal bays.
    for a_deg in (0.0, 90.0, 180.0, 270.0):
        a = math.radians(a_deg)
        wx = vcx + 76.0 * math.cos(a)
        wy = vcy + 62.0 * math.sin(a)
        d_w = np.hypot(XX - wx, YY - wy)
        win = (d_w < 16.0) & (_NOISE < 0.22 * (0.35 + 0.65 * picardy_warmth))
        cv.add_glow(win, (148 + 102 * picardy_warmth, 182 + 44 * picardy_warmth, 238 - 68 * picardy_warmth), 0.8)

    # Concentric Gothic tierceron stone vault rings receding gracefully toward the boss.
    for ring_r in (26.0, 52.0, 78.0, 102.0):
        depth = 1.0 - ring_r / 120.0
        col = (
            78 + 132 * picardy_warmth * depth,
            68 + 106 * picardy_warmth * depth,
            62 + 54 * picardy_warmth * depth,
        )
        cv.ring(vcx, vcy, ring_r - 1.4, ring_r + 1.4, col)

    # Eight soaring diagonal stone ribs converging into the gilded ceiling keystone boss!
    for k in range(8):
        a = k * (math.pi / 4.0) + local * 0.08
        x1 = vcx + 128.0 * math.cos(a)
        y1 = vcy + 104.0 * math.sin(a)
        rib_col = (
            106 + 136 * picardy_warmth,
            92 + 104 * picardy_warmth,
            78 + 46 * picardy_warmth,
        )
        cv.segment(vcx, vcy, x1, y1, 1.8, rib_col)
        # Fine golden molding highlight along each stone rib.
        cv.segment(vcx, vcy, x1, y1, 0.7, (252, 224, 146), glow=True)

    # Sculpted gilded keystone boss at the crown of the vault.
    cv.ring(vcx, vcy, 9.0, 12.2, (238, 194, 104))
    cv.disc(vcx, vcy, 8.8, (186 + 68 * picardy_warmth, 142 + 78 * picardy_warmth, 72 + 56 * picardy_warmth))
    cv.disc(vcx, vcy, 3.6, (255, 246, 206))

    # Golden incense & dust motes drifting serenely upward toward the sunlit vault crown.
    mx = (_MOTE_X + np.sin(t * 0.7 + _MOTE_Y * 0.05) * 6.0) % DOT_W
    my = (_MOTE_Y - t * 5.2 * _MOTE_S) % DOT_H
    m_fade = 0.45 + 0.55 * picardy_warmth
    cv.points(mx, my, (255 * m_fade, 222 * m_fade, 138 * m_fade), radius=0.55)

    return cv, []
