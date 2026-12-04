"""Cathedral of Wind — Chapters I–III: Bellows Cellar, Live Console, and Pipe Chest."""
import math
import numpy as np

from score import STOPS, active_notes, registration_at, voice_energies
from stage import CX, CY, DOT_H, DOT_W, XX, YY, Canvas, smoothstep

_RNG = np.random.default_rng(1685)
_NOISE = _RNG.random((DOT_H, DOT_W))
_WIND_PH = _RNG.uniform(0.0, 2.0 * math.pi, 90)
_WIND_SPD = _RNG.uniform(0.65, 1.35, 90)

# Distinct luminous ink colors for the four contrapuntal organ voices.
VOICE_RGB = (
    (255, 224, 124),   # Soprano: radiant gold
    (246, 152, 92),    # Alto: warm copper-amber
    (128, 206, 252),   # Tenor: silver-sapphire
    (238, 86, 98),     # Pedal: deep crimson-gold
)

# MIDI pitch-class lookup for white vs. black keys on the console manuals.
_IS_BLACK = {1, 3, 6, 8, 10}


def render_bellows(frame, local):
    """Chapter I: candlelit stone cellar with twin rising leather bellows and glowing wind trunk."""
    cv = Canvas()
    t = frame / 15.0
    energies = voice_energies(t)
    breath_energy = 0.45 + 0.55 * max(energies[0], energies[3])

    # Pointed stone cellar arch framing the bellows room.
    arch_d = np.hypot((XX - CX) * 0.72, (YY - 108.0) * 0.95)
    masonry = (arch_d >= 76.0) & (arch_d <= 84.0) & (YY <= 162.0)
    cv.paint(masonry, (66, 62, 74))
    # Stone floor slabs beneath the bellows frames.
    cv.rect(12.0, 154.0, DOT_W - 12.0, 162.0, (54, 52, 66))
    cv.segment(12.0, 154.0, DOT_W - 12.0, 154.0, 0.9, (112, 102, 92))

    # Central vertical oak wind-trunk carrying pressurized air up to the gallery above!
    trunk_w = 13.0
    cv.rect(CX - trunk_w, 16.0, CX + trunk_w, 154.0, (78, 52, 34))
    cv.segment(CX - trunk_w, 16.0, CX - trunk_w, 154.0, 1.1, (168, 124, 72))
    cv.segment(CX + trunk_w, 16.0, CX + trunk_w, 154.0, 1.1, (168, 124, 72))
    # Iron binding hoops every 28 dots up the wind trunk.
    for hy in range(32, 150, 28):
        cv.rect(CX - trunk_w - 1.5, hy, CX + trunk_w + 1.5, hy + 2.5, (142, 134, 126))

    # Glowing pressurized air ribbons rising inside the central wind trunk!
    for i in range(42):
        age = (t * 0.45 * _WIND_SPD[i] + i / 42.0) % 1.0
        wy = 150.0 - age * 134.0
        wx = CX + math.sin(age * 9.0 + _WIND_PH[i]) * (trunk_w - 3.5)
        fade = math.sin(math.pi * age) * breath_energy
        col = (128 + 120 * fade, 186 + 44 * fade, 248 - 40 * fade)
        cv.points(np.array([wx]), np.array([wy]), col, radius=0.8)

    # Twin giant oak-and-leather wedge bellows on the left and right, breathing alternately!
    for side in (-1.0, 1.0):
        # Hinged near the outer cellar wall; inner mouth feeds into the central wind trunk.
        hinge_x = CX + side * 88.0
        mouth_x = CX + side * (trunk_w + 2.0)
        base_y = 148.0
        lift = 24.0 + 22.0 * (0.5 + 0.5 * math.sin(t * 0.95 + (0.0 if side < 0 else math.pi)))
        top_y = base_y - lift

        # Wooden intake duct linking the bellows into the central wind trunk.
        cv.rect(min(mouth_x, CX + side * trunk_w), 132.0,
                max(mouth_x, CX + side * trunk_w), 148.0, (116, 82, 48))

        # Accordioned leather ribs folded between the bottom oak board and tilted top board.
        u = np.clip((XX - hinge_x) / (mouth_x - hinge_x), 0.0, 1.0)
        in_x = (XX >= min(hinge_x, mouth_x)) & (XX <= max(hinge_x, mouth_x))
        board_y = base_y - u * lift
        leather = in_x & (YY >= board_y) & (YY <= base_y)
        if np.any(leather):
            fold = 0.55 + 0.45 * np.sin((YY[leather] - board_y[leather]) * 0.65)
            cv.field |= leather
            cv.color[leather, 0] = 112.0 * fold
            cv.color[leather, 1] = 72.0 * fold
            cv.color[leather, 2] = 48.0 * fold

        # Heavy oak top & bottom bellows boards + cast-iron pressure counterweights.
        cv.segment(hinge_x, base_y, mouth_x, base_y, 2.2, (164, 118, 66))
        cv.segment(hinge_x, base_y - 2.0, mouth_x, top_y, 2.4, (206, 156, 88))
        # Cast-iron pressure stones resting on top of each bellows lid!
        wx0 = hinge_x + 0.58 * (mouth_x - hinge_x)
        wy0 = base_y - 0.58 * lift
        cv.rect(wx0 - 9.0, wy0 - 8.0, wx0 + 9.0, wy0 - 1.5, (124, 134, 152))
        cv.segment(wx0 - 9.0, wy0 - 8.0, wx0 + 9.0, wy0 - 8.0, 0.9, (198, 208, 224))

        # Horizontal stream of shimmering blue-gold wind pouring from the bellows into the trunk.
        for k in range(14):
            a_k = (t * 0.9 + k / 14.0) % 1.0
            px = mouth_x - side * a_k * 12.0 + side * 6.0
            py = 136.0 + math.sin(a_k * 6.0 + k) * 4.0
            cv.points(np.array([px]), np.array([py]), (158, 212, 255), radius=0.6)

        # Warm flickering cellar oil lantern hanging beside each bellows.
        lx = CX + side * 66.0
        ly = 56.0
        flick = 0.88 + 0.12 * math.sin(t * 7.5 + side)
        d_l = np.hypot(XX - lx, YY - ly)
        halo = (d_l < 24.0) & (_NOISE < 0.08 * flick * (1.0 - d_l / 24.0))
        cv.add_glow(halo, (255, 178, 78), 0.9)
        cv.segment(lx, 24.0, lx, ly - 5.0, 0.7, (112, 98, 82))
        cv.disc(lx, ly, 3.4 * flick, (255, 224, 132))

    return cv, []


def render_console(frame, local):
    """Chapter II: carved oak organ console with live MIDI-lit manuals, pedals, and drawstops."""
    cv = Canvas()
    t = frame / 15.0
    notes = active_notes(t)
    reg = registration_at(t)

    # Map every currently sounding MIDI note to its voice color for instant key illumination.
    active_map = {}
    for v_idx, midi, age_s, _ in notes:
        pulse = 0.80 + 0.20 * math.exp(-5.0 * age_s)
        base = VOICE_RGB[v_idx]
        active_map[midi] = (v_idx, tuple(min(255.0, c * pulse) for c in base))

    # Carved mahogany console housing & gilded music desk above the manuals.
    cv.rect(14.0, 26.0, DOT_W - 14.0, 158.0, (44, 28, 22))
    cv.rect(16.0, 28.0, DOT_W - 16.0, 31.0, (198, 156, 84))
    cv.rect(50.0, 32.0, DOT_W - 50.0, 62.0, (66, 42, 30))
    # Illuminated parchment score sheet resting on the music desk with tiny musical staves.
    cv.rect(74.0, 35.0, DOT_W - 74.0, 58.0, (218, 202, 168))
    cv.segment(CX, 35.0, CX, 58.0, 0.9, (124, 102, 76))
    for sy in (40.0, 44.0, 50.0, 54.0):
        cv.segment(80.0, sy, CX - 4.0, sy, 0.5, (118, 98, 78))
        cv.segment(CX + 4.0, sy, DOT_W - 80.0, sy, 0.5, (118, 98, 78))

    # Helper to draw a realistic 3-octave organ manual (C3=48 to C6=84 = 22 white keys).
    def draw_manual(y_top, y_bot, voices_allowed):
        x0, x1 = 54.0, DOT_W - 54.0
        white_midis = [m for m in range(48, 85) if (m % 12) not in _IS_BLACK]
        key_w = (x1 - x0) / len(white_midis)
        # Ivory white keys.
        for idx, m in enumerate(white_midis):
            kx0 = x0 + idx * key_w + 0.5
            kx1 = x0 + (idx + 1) * key_w - 0.5
            hit = active_map.get(m)
            if hit and hit[0] in voices_allowed:
                cv.rect(kx0, y_top + 1.5, kx1, y_bot, hit[1])
            else:
                cv.rect(kx0, y_top, kx1, y_bot, (198, 192, 178))
        # Raised ebony black keys (sharps/flats) nestled between white keys.
        bk_h = (y_bot - y_top) * 0.60
        for idx, m in enumerate(white_midis[:-1]):
            if ((m + 1) % 12) in _IS_BLACK:
                bm = m + 1
                bx = x0 + (idx + 1) * key_w
                hit = active_map.get(bm)
                if hit and hit[0] in voices_allowed:
                    cv.rect(bx - key_w * 0.32, y_top, bx + key_w * 0.32, y_top + bk_h, hit[1])
                else:
                    cv.rect(bx - key_w * 0.32, y_top, bx + key_w * 0.32, y_top + bk_h, (24, 28, 38))
        cv.segment(x0, y_top, x1, y_top, 1.0, (148, 112, 62))

    # Upper Swell manual (Alto + Tenor) and Lower Great manual (Soprano + Alto).
    draw_manual(68.0, 92.0, {1, 2})
    draw_manual(98.0, 122.0, {0, 1})

    # Radiating wooden pedalboard beneath the manuals (C2=36 to G3=55) glowing crimson-gold!
    ped_midis = [m for m in range(36, 56) if (m % 12) not in _IS_BLACK]
    px0, px1 = 62.0, DOT_W - 62.0
    pw = (px1 - px0) / len(ped_midis)
    for idx, m in enumerate(ped_midis):
        kx0 = px0 + idx * pw + 1.0
        kx1 = px0 + (idx + 1) * pw - 1.0
        hit = active_map.get(m)
        if hit and hit[0] == 3:
            cv.rect(kx0, 134.0, kx1, 154.0, hit[1])
        else:
            cv.rect(kx0, 132.0, kx1, 154.0, (124, 92, 58))
    # Short raised sharp pedals.
    for idx, m in enumerate(ped_midis[:-1]):
        if ((m + 1) % 12) in _IS_BLACK:
            bm = m + 1
            bx = px0 + (idx + 1) * pw
            hit = active_map.get(bm)
            col = hit[1] if (hit and hit[0] == 3) else (58, 42, 32)
            cv.rect(bx - pw * 0.28, 132.0, bx + pw * 0.28, 143.0, col)

    # Six carved brass-and-ivory drawstops flanking the manuals (3 left, 3 right).
    overlays = []
    for s_idx, (label, _, _) in enumerate(STOPS):
        is_right = s_idx >= 3
        row_i = s_idx % 3
        sx = (DOT_W - 32.0) if is_right else 32.0
        sy = 74.0 + row_i * 22.0
        drawn = reg[s_idx] > 0.5
        # Drawn stop pulls visually toward the center and glows warm ivory-gold!
        pull = (-4.5 if is_right else 4.5) if drawn else 0.0
        cv.segment(sx, sy, sx + pull, sy, 1.4, (196, 156, 86))
        cv.ring(sx + pull, sy, 3.8, 5.4, (242, 202, 114) if drawn else (96, 78, 54))
        cv.disc(sx + pull, sy, 3.5, (255, 240, 198) if drawn else (68, 62, 58))
        # Crisp stop label right beneath each drawknob.
        tc = int(round(sx / 2.0 - len(label) * 0.5))
        tr = int(round((sy + 9.0) / 4.0))
        overlays.append((tr, tc, label, (238, 204, 132) if drawn else (96, 92, 92)))

    return cv, overlays


def render_pipe_chest(frame, local):
    """Chapter III: towering tin-and-copper organ pipe forest with speaking mouths and air plumes."""
    cv = Canvas()
    t = frame / 15.0
    notes = active_notes(t)

    # 31 graduated facade pipes arranged in 5 cathedral towers (M-shaped crown profile).
    n_pipes = 31
    x_start, x_end = 18.0, DOT_W - 18.0
    spacing = (x_end - x_start) / (n_pipes - 1)
    chest_y = 148.0

    # Map each active MIDI note (36..84) cleanly onto a pipe index (0..30) and voice color.
    lit_pipes = {}
    for v_idx, midi, age_s, _ in notes:
        p_idx = int(round((midi - 36) / (84 - 36) * (n_pipes - 1)))
        p_idx = max(0, min(n_pipes - 1, p_idx))
        glow_str = 0.72 + 0.28 * math.exp(-4.5 * age_s)
        lit_pipes[p_idx] = (VOICE_RGB[v_idx], glow_str, age_s)

    # Oak windchest base across the bottom of the pipe forest.
    cv.rect(10.0, chest_y, DOT_W - 10.0, 162.0, (88, 58, 36))
    cv.segment(10.0, chest_y, DOT_W - 10.0, chest_y, 1.2, (218, 174, 96))

    # Draw all 31 cylindrical tin-and-copper pipes with conical feet and Gothic mouths.
    for i in range(n_pipes):
        px = x_start + i * spacing
        u = (i / (n_pipes - 1)) * 2.0 - 1.0  # -1..+1 across facade
        # Classic 5-tower organ facade crown: tallest at outer towers & center spire!
        tower = (
            1.00 * math.exp(-((abs(u) - 0.88) / 0.20) ** 2)
            + 0.94 * math.exp(-(u / 0.22) ** 2)
            + 0.64 * math.exp(-((abs(u) - 0.46) / 0.16) ** 2)
        )
        pipe_h = 46.0 + 78.0 * min(1.0, tower)
        pipe_r = 2.1 + 1.5 * min(1.0, tower)
        top_y = chest_y - pipe_h
        mouth_y = chest_y - 16.0 - 8.0 * min(1.0, tower)

        active = lit_pipes.get(i)
        is_copper = (i % 6 == 0)

        # Conical pipe foot tapering down into the oak windchest.
        foot_t = np.clip((YY - mouth_y) / max(chest_y - mouth_y, 1.0), 0.0, 1.0)
        foot_w = pipe_r * (1.0 - 0.68 * foot_t)
        foot = (YY >= mouth_y) & (YY <= chest_y) & (np.abs(XX - px) <= foot_w)

        # Cylindrical pipe body rising from mouth to top bevel.
        body = (YY >= top_y) & (YY < mouth_y) & (np.abs(XX - px) <= pipe_r)
        pipe_m = body | foot

        if np.any(pipe_m):
            nx = np.clip((XX[pipe_m] - px) / max(pipe_r, 1.0), -1.0, 1.0)
            sheen = 0.45 + 0.55 * np.clip(0.35 - 0.65 * nx + 0.55 * np.sqrt(np.maximum(0.0, 1.0 - nx * nx)), 0.0, 1.0)
            cv.field |= pipe_m
            if is_copper:
                base_r, base_g, base_b = 198.0, 132.0, 82.0
            else:
                base_r, base_g, base_b = 158.0, 174.0, 196.0
            if active is not None:
                ac, gs, _ = active
                cv.color[pipe_m, 0] = np.clip(base_r * sheen * 0.45 + ac[0] * gs * 0.72, 0.0, 255.0)
                cv.color[pipe_m, 1] = np.clip(base_g * sheen * 0.45 + ac[1] * gs * 0.72, 0.0, 255.0)
                cv.color[pipe_m, 2] = np.clip(base_b * sheen * 0.45 + ac[2] * gs * 0.72, 0.0, 255.0)
            else:
                cv.color[pipe_m, 0] = base_r * sheen
                cv.color[pipe_m, 1] = base_g * sheen
                cv.color[pipe_m, 2] = base_b * sheen

        # Pipe mouth lip: flares bright molten gold when speaking!
        if active is not None:
            ac, gs, age_s = active
            cv.disc(px, mouth_y, pipe_r * 0.95, (255, 242, 186))
            # Rising ribbon of luminous vibrating wind pouring out the top of the speaking pipe!
            for k in range(8):
                ay = (age_s * 28.0 + k * 4.2) % 34.0
                wy = top_y - 2.0 - ay
                if wy > 14.0:
                    wx = px + math.sin(ay * 0.4 + i) * (1.2 + ay * 0.08)
                    fade = max(0.0, 1.0 - ay / 34.0) * gs
                    cv.points(np.array([wx]), np.array([wy]),
                              (ac[0] * fade, ac[1] * fade, ac[2] * fade), radius=0.75)
        else:
            cv.rect(px - pipe_r * 0.65, mouth_y - 1.2, px + pipe_r * 0.65, mouth_y + 1.2, (26, 30, 42))

    # Carved Gothic pipe-rack crossbar framing the five towers.
    cv.rect(12.0, 114.0, DOT_W - 12.0, 117.5, (186, 144, 76), alpha=0.85)
    return cv, []
