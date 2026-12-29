"""Package Worldseed into a deterministic Lab Player v0.4 .rwl archive.

    # Recommended (Ogg Vorbis ~9x smaller audio, byte-for-byte reproducible):
    python worldseed/sound.py --out worldseed-tmp.wav
    oggenc --serial 1 -q 6 -o worldseed-tmp.ogg worldseed-tmp.wav
    python worldseed/pack.py --audio worldseed-tmp.ogg

    # Or standard offline fallback (raw 48 kHz stereo PCM, no external encoder):
    python worldseed/pack.py

Requires NumPy (tested with numpy==2.5.5) and Pillow (tested with pillow==13.0.0).
Uses fixed ZIP timestamps so repeated runs in the same environment write
byte-for-byte identical .rwl archives. Uses no network and executes no subprocesses.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import score
import sound
import worldseed

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def zip_entry(name):
    info = ZipInfo(name, date_time=FIXED_DATE)
    info.compress_type = ZIP_DEFLATED
    return info


def find_line(path, needle):
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if needle in line:
            return lineno
    raise ValueError(f"Marker anchor {needle!r} not found in {path.name}")


def build_markers():
    """Anchor Follow markers across all 6 acts by searching source files."""
    ws = HERE / "worldseed.py"
    sc = HERE / "score.py"
    sd = HERE / "sound.py"

    specs = [
        # Act I: The Awakening Seed (0.0 - 9.0 s)
        (0,    ws, "Earthly mossy stone sanctuary", 12),
        (60,   sd, "def synth_heartbeat(", 7),
        (135,  ws, "Flared roots, sweeping boughs", 10),
        (210,  sc, "def camera_altitude(", 12),
        # Act II: The Rising Spire (9.0 - 21.0 s)
        (270,  ws, "Braided double-helix gnarled central trunk", 14),
        (345,  ws, "Beat-synced glowing cyan-gold sap pulses", 11),
        (420,  sc, "def compose_ostinato(", 14),
        (495,  ws, "Swaying bioluminescent willow-light vines", 12),
        (570,  ws, "Tiny perched lantern shrines", 10),
        # Act III: Piercing the Cloud Sea (21.0 - 30.0 s)
        (630,  ws, "Volumetric silver-violet cloud sea", 12),
        (720,  ws, "Gossamer emerald-cyan-magenta aurora", 10),
        (810,  sd, "def synth_choir_voice(", 14),
        # Act IV: The Cosmic Bloom (30.0 - 42.0 s)
        (900,  ws, "3D tilted rotating spiral galaxy", 14),
        (965,  sd, "Crescendo timpani roll", 7),
        (1022, sc, "BREATH_START =", 2),
        (1035, ws, "ACT IV COSMIC BLOOM:", 16),
        (1080, ws, "CLIMAX 1 — Double golden + cyan Cosmic Bloom", 14),
        (1170, ws, "Orbiting ringed sapphire planet", 10),
        # Act V: The Golden Withering (42.0 - 51.0 s)
        (1260, ws, "def wither_tint(", 12),
        (1320, sd, "def synth_solo_cello(", 13),
        (1395, ws, "ACT V GOLDEN WITHERING: Detaching autumn", 14),
        (1470, ws, "ACT V -> VI CHALICE HEART EMBER:", 12),
        # Act VI: The Final Pulse & Rebirth (51.0 - 60.0 s)
        (1530, sd, "CLIMAX 2: 50.65 s hushed inhale", 16),
        (1545, ws, "CLIMAX 2 — Final Rebirth Pulse shockwave", 14),
        (1635, ws, "The luminous Worldseed", 14),
        (1725, sd, "def hadamard_fdn(", 14),
    ]
    markers = []
    for frame, path, needle, span in specs:
        line = find_line(path, needle)
        markers.append({
            "frame": frame,
            "file": f"source/{path.name}",
            "line": line,
            "endLine": line + span,
        })
    return markers


def build_package(output_path, seed=score.DEFAULT_SEED, audio_ogg_path=None):
    events = score.compose(seed)
    frames_buf = bytearray()
    for f in range(score.FRAMES):
        frame_bytes, _, _ = worldseed.render_frame(f, events)
        frames_buf += frame_bytes

    if audio_ogg_path is not None:
        audio_member = "audio.ogg"
        audio_bytes = Path(audio_ogg_path).read_bytes()
    else:
        left, right = sound.render(seed)
        audio_member = "audio.pcm"
        audio_bytes = sound.to_pcm16(left, right)

    bg_hex = f"#{worldseed.BACKGROUND[0]:02x}{worldseed.BACKGROUND[1]:02x}{worldseed.BACKGROUND[2]:02x}"
    sources = [
        "source/worldseed.py",
        "source/score.py",
        "source/sound.py",
        "source/pack.py",
    ]
    manifest = {
        "version": 1,
        "title": "Worldseed",
        "cols": worldseed.W,
        "rows": worldseed.H,
        "fps": score.FPS,
        "frames": score.FRAMES,
        "background": bg_hex,
        "audio": audio_member,
        "sources": sources,
        "markers": build_markers(),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_path, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr(zip_entry("manifest.json"), json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))
        zf.writestr(zip_entry("frames.bin"), bytes(frames_buf))
        zf.writestr(zip_entry(audio_member), audio_bytes)
        for src in sources:
            name = src.split("/", 1)[1]
            zf.writestr(zip_entry(src), (HERE / name).read_bytes())
        zf.writestr(zip_entry("LICENSE.txt"), (REPO / "LICENSE").read_bytes())

    size_mib = output_path.stat().st_size / (1024 * 1024)
    print(f"{output_path}: {score.FRAMES} frames at {score.FPS} fps, {score.LOOP:.1f} s, "
          f"{worldseed.W}x{worldseed.H}, {audio_member} ({len(audio_bytes)/1048576:.2f} MiB), "
          f"{len(events)} sparks, {size_mib:.2f} MiB total")


def main():
    parser = argparse.ArgumentParser(description="Build worldseed.rwl for Lab Player v0.4.")
    parser.add_argument("output", nargs="?", type=Path, default=HERE / "worldseed.rwl")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument("--audio", type=Path, default=None,
                        help="Optional pre-encoded 48 kHz stereo audio.ogg (otherwise synthesizes raw audio.pcm)")
    args = parser.parse_args()
    build_package(args.output, seed=args.seed, audio_ogg_path=args.audio)


if __name__ == "__main__":
    main()
