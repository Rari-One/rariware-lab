"""Package Worldseed into a deterministic Lab Player v0.4 .rwl archive.

    python worldseed/sound.py --out worldseed-tmp.wav
    oggenc --serial 1 -q 6 -o worldseed-tmp.ogg worldseed-tmp.wav
    python worldseed/pack.py --audio worldseed-tmp.ogg

Requires NumPy (tested with numpy==2.5.5), Pillow (tested with pillow==13.0.0),
and a pre-encoded 48 kHz stereo Ogg Vorbis track (audio.ogg). Full-quality
60-second 90 x 80 HD frames plus raw 48 kHz stereo PCM would exceed Lab Player
v0.4's 24 MiB package limit, so Ogg Vorbis is required and the assembled archive
is checked against the 24 MiB ceiling before replacing an existing package.

Uses fixed ZIP timestamps so repeated runs in the same environment write
byte-for-byte identical .rwl archives. Uses no network and executes no subprocesses.
"""
import argparse
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import score
import worldseed

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
FIXED_DATE = (2026, 1, 1, 0, 0, 0)
MAX_ARCHIVE_BYTES = 24 * 1024 * 1024  # Lab Player v0.4 archive limit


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


def _load_ogg_audio(audio_ogg_path):
    if audio_ogg_path is None:
        raise ValueError(
            "An Ogg Vorbis soundtrack (--audio path/to/audio.ogg) is required so the "
            "full-quality 60 s 90x80 archive stays within Lab Player v0.4's 24 MiB limit."
        )
    path = Path(audio_ogg_path)
    if not path.is_file():
        raise ValueError(f"Ogg Vorbis audio file not found: {path}")
    audio_bytes = path.read_bytes()
    if len(audio_bytes) < 4 or audio_bytes[:4] != b"OggS":
        raise ValueError(f"Expected an Ogg Vorbis file starting with 'OggS': {path}")
    if len(audio_bytes) >= MAX_ARCHIVE_BYTES:
        raise ValueError(
            f"Audio file {path} is {len(audio_bytes) / 1048576:.2f} MiB, exceeding "
            f"Lab Player v0.4's {MAX_ARCHIVE_BYTES // 1048576} MiB archive limit."
        )
    return audio_bytes


def _write_checked_archive(output_path, archive_bytes, max_bytes=MAX_ARCHIVE_BYTES):
    """Reject oversized archives before atomically replacing any existing package."""
    if len(archive_bytes) > max_bytes:
        raise ValueError(
            f"Assembled archive is {len(archive_bytes) / 1048576:.2f} MiB, exceeding "
            f"Lab Player v0.4's {max_bytes / 1048576:.0f} MiB limit; existing "
            f"{output_path} was left untouched."
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=output_path.parent,
        prefix=f".{output_path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(archive_bytes)
        os.replace(tmp_name, output_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def build_package(output_path, audio_ogg_path, seed=score.DEFAULT_SEED, max_archive_bytes=MAX_ARCHIVE_BYTES):
    audio_bytes = _load_ogg_audio(audio_ogg_path)
    events = score.compose(seed)
    frames_buf = bytearray()
    for f in range(score.FRAMES):
        frame_bytes, _, _ = worldseed.render_frame(f, events)
        frames_buf += frame_bytes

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
        "audio": "audio.ogg",
        "sources": sources,
        "markers": build_markers(),
    }

    archive_buf = io.BytesIO()
    with ZipFile(archive_buf, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr(zip_entry("manifest.json"), json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))
        zf.writestr(zip_entry("frames.bin"), bytes(frames_buf))
        zf.writestr(zip_entry("audio.ogg"), audio_bytes)
        for src in sources:
            name = src.split("/", 1)[1]
            zf.writestr(zip_entry(src), (HERE / name).read_bytes())
        zf.writestr(zip_entry("LICENSE.txt"), (REPO / "LICENSE").read_bytes())

    archive_bytes = archive_buf.getvalue()
    _write_checked_archive(output_path, archive_bytes, max_bytes=max_archive_bytes)

    size_mib = len(archive_bytes) / 1048576
    print(f"{output_path}: {score.FRAMES} frames at {score.FPS} fps, {score.LOOP:.1f} s, "
          f"{worldseed.W}x{worldseed.H}, audio.ogg ({len(audio_bytes)/1048576:.2f} MiB), "
          f"{len(events)} sparks, {size_mib:.2f} MiB total")


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Build worldseed.rwl for Lab Player v0.4. Requires a pre-encoded 48 kHz "
            "stereo Ogg Vorbis file (--audio) so the full-quality 60 s 90x80 archive "
            "stays within the 24 MiB package limit."
        )
    )
    parser.add_argument("output", nargs="?", type=Path, default=HERE / "worldseed.rwl")
    parser.add_argument("--seed", type=int, default=score.DEFAULT_SEED)
    parser.add_argument(
        "--audio",
        type=Path,
        required=True,
        help="Path to pre-encoded 48 kHz stereo Ogg Vorbis audio (audio.ogg)",
    )
    args = parser.parse_args()
    try:
        build_package(args.output, audio_ogg_path=args.audio, seed=args.seed)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
