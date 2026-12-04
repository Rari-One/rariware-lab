"""Build the Cathedral of Wind (.rwl) Lab Player package, or preview any frame in a terminal.

MIT License. Copyright (c) 2026 Rari-One.
Writes cathedral-of-wind.rwl beside this file, or to the path given as the first argument.

Pushes the version 1 Lab Player format near its bounds: 900 frames at 15 fps (60.0 s exact),
124 x 45 cells (99.8% of the 24 MiB decoded-cell cap), 11.52 MB of 48 kHz stereo PCM
(91.6% of the 12 MiB audio cap), 6 byte-identical source listings, and 30 Follow markers.
"""
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from chamber import VOICE_RGB, render_bellows, render_console, render_pipe_chest
from nave import render_rose_window, render_vault
from pipes import render as render_audio
from score import BAR_SEC, BARS_COUNT, voice_energies
from stage import BG_HEX, BLOCKS, FPS, FRAMES, H, W, chapter_info, put_text, smoothstep

ROOT = Path(__file__).resolve().parent
SOURCES = ["stage.py", "score.py", "pipes.py", "chamber.py", "nave.py", "pack.py"]
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

# 30 Follow markers touring every musical chapter, organ stop, and architectural chamber.
TOUR = [
    (0,   "score.py",   "# Chapter I — The Bellows",        '"G2:2 C3:2"'),
    (30,  "chamber.py", "# Twin giant oak-and-leather",     "cv.color[leather, 2] ="),
    (60,  "pipes.py",   "def _bellows_breath",              "return 0.08 * low * swell"),
    (90,  "chamber.py", "# Glowing pressurized air",        "radius=0.8)"),
    (120, "pipes.py",   "STOP_RECIPES = {",                 '"trumpet8":'),
    (150, "pipes.py",   "# Subtle pipe-mouth air chiff",    "chiff_env"),
    (180, "score.py",   "# Chapter II — The Console",       '"F2:1 D2:1 G2:2"'),
    (210, "chamber.py", "# Helper to draw a realistic",     "(148, 112, 62))"),
    (240, "chamber.py", "# Radiating wooden pedalboard",    "143.0, col)"),
    (270, "chamber.py", "# Six carved brass-and-ivory",     "overlays.append"),
    (300, "score.py",   "def registration_at",              "return levels"),
    (330, "pipes.py",   "# Manual voices build",            '"trumpet8",'),
    (360, "score.py",   "# Chapter III — The Pipe Chest",   '"Bb2:2 Eb3:2"'),
    (390, "chamber.py", "# Classic 5-tower organ facade",   "mouth_y ="),
    (420, "chamber.py", "# Cylindrical pipe body",          "base_b * sheen"),
    (450, "chamber.py", "# Pipe mouth lip:",                "radius=0.75)"),
    (480, "pipes.py",   "# Gentle organic wind-chest",      "base_phase ="),
    (510, "pipes.py",   "# Slight per-rank tuning offset",  "p_att * np.sin"),
    (540, "score.py",   "# Chapter IV — The Rose Window",   '"F2:1 D2:1 G2:2"'),
    (570, "nave.py",    "# 12-fold radial stained-glass",   "glass = inside & (~tracery)"),
    (600, "nave.py",    "# Color each concentric ring",     "0.0, 255.0)"),
    (630, "nave.py",    "# Sweeping diagonal volumetric",   "cv.add_glow(beam"),
    (660, "nave.py",    "# Expanding golden acoustic",      "fade * 0.85)"),
    (690, "pipes.py",   "# Alternate adjacent pipes",       "0.16 * wave, pipe_pan)"),
    (720, "score.py",   "# Chapter V — The Vault",          '"C3:2.5 R:1.5"'),
    (750, "nave.py",    "# Eight soaring diagonal stone",   "glow=True)"),
    (780, "nave.py",    "# Sculpted gilded keystone boss",  "(255, 246, 206))"),
    (810, "nave.py",    "# Golden incense & dust motes",    "radius=0.55)"),
    (840, "pack.py",    "# Smooth crossfades between",      "overlays = nxt_ov"),
    (870, "pipes.py",   "# Lush multi-tap cathedral stone", "return np.round(25600.0"),
]


def _render_chapter(ch_idx, frame, local):
    if ch_idx == 0:
        return render_bellows(frame, local)
    if ch_idx == 1:
        return render_console(frame, local)
    if ch_idx == 2:
        return render_pipe_chest(frame, local)
    if ch_idx == 3:
        return render_rose_window(frame, local)
    return render_vault(frame, local)


def render_frame(frame):
    """Render one complete 124 x 45 frame with seamless chapter dissolves and HUD."""
    ch_idx, local, title, place, reg = chapter_info(frame)
    cv, overlays = _render_chapter(ch_idx, frame, local)

    # Smooth crossfades between adjacent chambers (and from V back to I at the loop seam).
    fade_len = 18
    ch_frame = frame % 180
    if ch_frame >= 180 - fade_len:
        alpha = smoothstep(0.0, 1.0, (ch_frame - (180 - fade_len) + 1) / (fade_len + 1))
        nxt_idx = (ch_idx + 1) % 5
        nxt_cv, nxt_ov = _render_chapter(nxt_idx, frame, 0.0)
        cv.composite_over(nxt_cv, alpha)
        if alpha > 0.5:
            overlays = nxt_ov

    cells = cv.to_cells()
    for row, col, text, rgb in overlays:
        put_text(cells, row, col, text, rgb)

    # Corner workshop engravings: piece title, chapter, live measure, registration, and meters.
    brass_hi = (232, 194, 122)
    brass_mid = (156, 134, 98)
    brass_dim = (104, 94, 78)

    put_text(cells, 1, 2, "CATHEDRAL OF WIND", brass_hi)
    put_text(cells, 2, 2, title, brass_mid)

    t = frame / FPS
    bar_num = min(BARS_COUNT, int(t // BAR_SEC) + 1)
    bar_str = f"BAR {bar_num:02d} / {BARS_COUNT}"
    put_text(cells, 1, W - 2 - len(bar_str), bar_str, brass_hi)
    put_text(cells, 2, W - 2 - len(reg), reg, brass_dim)

    # Live four-voice fractional-block meters (Soprano, Alto, Tenor, Pedal).
    energies = voice_energies(t)
    for i, lvl in enumerate(energies):
        idx = max(1, min(8, int(round(lvl * 8.0))))
        put_text(cells, H - 3, 2 + i * 3, BLOCKS[idx] * 2, VOICE_RGB[i])
    put_text(cells, H - 2, 2, " S  A  T  P", brass_dim)

    # 60-second journey progress hairline in the lower-right corner.
    bar_w = 20
    filled = int(round((frame / (FRAMES - 1)) * bar_w))
    prog = "━" * filled + "─" * (bar_w - filled)
    put_text(cells, H - 2, W - 2 - bar_w, prog, brass_mid)

    return cells


def _locate(filename, first_phrase, last_phrase):
    lines = (ROOT / filename).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines, 1) if first_phrase in line)
    end = next(i for i, line in enumerate(lines[start - 1:], start) if last_phrase in line)
    return start, end


def _write_fixed(z, name, data):
    info = ZipInfo(name, FIXED_TIME)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def show_terminal_frame(frame):
    """Print a single frame to a 24-bit UTF-8 terminal."""
    cells = render_frame(max(0, min(FRAMES - 1, frame)))
    for r in range(H):
        line = "".join(
            f"\x1b[38;2;{int(rv)};{int(gv)};{int(bv)}m{chr(int(g))}"
            for g, (rv, gv, bv) in cells[r]
        )
        print(line + "\x1b[0m")


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--frame":
        show_terminal_frame(int(sys.argv[2]))
        return

    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / (ROOT.name + ".rwl")
    markers = []
    for frame, filename, first_p, last_p in TOUR:
        start, end = _locate(filename, first_p, last_p)
        markers.append({"frame": frame, "file": "source/" + filename, "line": start, "endLine": end})

    manifest = {
        "version": 1,
        "title": "Cathedral of Wind",
        "cols": W,
        "rows": H,
        "fps": FPS,
        "frames": FRAMES,
        "background": BG_HEX,
        "audio": "audio.pcm",
        "sources": ["source/" + s for s in SOURCES],
        "markers": markers,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    frame_bytes = b"".join(render_frame(n).tobytes() for n in range(FRAMES))
    with ZipFile(output, "w") as z:
        _write_fixed(z, "manifest.json", json.dumps(manifest, separators=(",", ":")).encode("utf-8"))
        for src in SOURCES:
            _write_fixed(z, "source/" + src, (ROOT / src).read_bytes())
        _write_fixed(z, "LICENSE.txt", (ROOT.parent / "LICENSE").read_bytes())
        _write_fixed(z, "audio.pcm", render_audio().tobytes())
        _write_fixed(z, "frames.bin", frame_bytes)

    size = output.stat().st_size
    print(f"Wrote {output.name}: {size:,} bytes ({size / (16 << 20):.1%} of 16 MiB limit)")


if __name__ == "__main__":
    main()
