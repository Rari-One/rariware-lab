"""Unit tests for player/build_package.py v0.4 checks (Python stdlib only)."""
import base64
import importlib.util
import json
import re
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "build_package", Path(__file__).resolve().parent / "build_package.py"
)
bp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bp)


def _load_valid_ogg_fixture():
    src = (Path(__file__).resolve().parent / "packages_test.go").read_text(encoding="utf-8")
    match = re.search(r"const testOgg48kStereo3Frames =(.*?)\n\nfunc ", src, re.S)
    assert match, "testOgg48kStereo3Frames not found in packages_test.go"
    b64 = "".join(re.findall(r'"([^"]*)"', match.group(1)))
    return base64.b64decode(b64)


def _make_ogg_page(header_type, granule, serial, seq, packets):
    segs = bytearray()
    body = bytearray()
    for pkt in packets:
        rem = pkt
        while len(rem) >= 255:
            segs.append(255)
            body += rem[:255]
            rem = rem[255:]
        segs.append(len(rem))
        body += rem
    page = bytearray(27 + len(segs) + len(body))
    page[0:4] = b"OggS"
    page[4] = 0
    page[5] = header_type
    struct.pack_into("<qIIIB", page, 6, granule, serial, seq, 0, len(segs))
    page[27:27 + len(segs)] = segs
    page[27 + len(segs):] = body
    struct.pack_into("<I", page, 22, bp.ogg_page_crc(page))
    return bytes(page)


def _valid_ident():
    p = bytearray(30)
    p[0:7] = b"\x01vorbis"
    struct.pack_into("<IBI", p, 7, 0, 2, 48000)
    p[28] = (11 << 4) | 8
    p[29] = 1
    return bytes(p)


def _valid_comment():
    p = bytearray(16)
    p[0:7] = b"\x03vorbis"
    p[15] = 1
    return bytes(p)


def _make_crafted_ogg(ident, comment, setup, granule=4800):
    return (
        _make_ogg_page(0x02, 0, 1, 0, [ident])
        + _make_ogg_page(0x00, 0, 1, 1, [comment, setup])
        + _make_ogg_page(0x04, granule, 1, 2, [b"\x00"])
    )


def _write_rwl(path, manifest, frames, extra=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest))
        z.writestr("frames.bin", frames)
        for name, data in (extra or {}).items():
            z.writestr(name, data)


class TestBuildPackageV04(unittest.TestCase):
    def setUp(self):
        self.valid_ogg = _load_valid_ogg_fixture()

    def test_valid_ogg_and_hd_portrait(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ok.rwl"
            m = dict(version=1, title="OK", cols=90, rows=80, fps=30, frames=3,
                     background="#080b14", audio="audio.ogg")
            frames = struct.pack("<HBBB", ord("✦"), 255, 220, 140) * (90 * 80 * 3)
            _write_rwl(p, m, frames, {"audio.ogg": self.valid_ogg})
            got = bp.check_package(p)
            self.assertEqual(got["title"], "OK")

    def test_rejects_grid_over_cell_budget(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "big.rwl"
            m = dict(version=1, title="Too Big", cols=100, rows=97, fps=30, frames=1, background="#080b14")
            _write_rwl(p, m, b"\x20\x00\xff\xff\xff" * (100 * 97))
            with self.assertRaises(bp.PackageError):
                bp.check_package(p)

    def test_rejects_corrupted_ogg_inputs(self):
        bad_crc = bytearray(self.valid_ogg)
        bad_crc[-1] ^= 0x01

        comment_count_bomb = bytearray(16)
        comment_count_bomb[0:7] = b"\x03vorbis"
        struct.pack_into("<I", comment_count_bomb, 11, 0x7FFFFFFF)
        comment_count_bomb[15] = 1

        vendor_len_bomb = bytearray(16)
        vendor_len_bomb[0:7] = b"\x03vorbis"
        struct.pack_into("<I", vendor_len_bomb, 7, 0x7FFFFFFF)
        vendor_len_bomb[15] = 1

        bad_block_ident = bytearray(_valid_ident())
        bad_block_ident[28] = (7 << 4) | 11  # bs0 > bs1

        mono_ident = bytearray(_valid_ident())
        mono_ident[11] = 1

        wrong_rate_ident = bytearray(_valid_ident())
        struct.pack_into("<I", wrong_rate_ident, 12, 44100)

        setup_stub = b"\x05vorbis" + b"\x00" * 8
        bad_setup = b"\x05notvrb" + b"\x00" * 8

        # Oversized comment packet (> 64 KiB) split across valid-CRC pages
        big_comment = bytearray(bp.MAX_VORBIS_HEADER_BYTES + 512)
        big_comment[0:7] = b"\x03vorbis"
        struct.pack_into("<I", big_comment, 7, len(big_comment) - 16)
        big_comment[-1] = 1
        oversized_ogg = bytearray(_make_ogg_page(0x02, 0, 1, 0, [_valid_ident()]))
        chunk_max = 255 * 250
        seq = 1
        off = 0
        while off < len(big_comment):
            end = off + chunk_max
            cont = 0x01 if off > 0 else 0x00
            if end < len(big_comment):
                chunk = big_comment[off:end]
                page = bytearray(27 + 250 + len(chunk))
                page[0:4] = b"OggS"
                page[5] = cont
                struct.pack_into("<qIIIB", page, 6, 0, 1, seq, 0, 250)
                page[27:27 + 250] = bytes([255] * 250)
                page[27 + 250:] = chunk
                struct.pack_into("<I", page, 22, bp.ogg_page_crc(page))
                oversized_ogg += page
            else:
                oversized_ogg += _make_ogg_page(cont, 0, 1, seq, [bytes(big_comment[off:]), setup_stub])
            off = end
            seq += 1
        oversized_ogg += _make_ogg_page(0x04, 4800, 1, seq, [b"\x00"])

        cases = [
            ("bad-crc", bytes(bad_crc)),
            ("comment-count-bomb", _make_crafted_ogg(_valid_ident(), bytes(comment_count_bomb), setup_stub)),
            ("vendor-len-bomb", _make_crafted_ogg(_valid_ident(), bytes(vendor_len_bomb), setup_stub)),
            ("oversized-comment", bytes(oversized_ogg)),
            ("bad-blocksize", _make_crafted_ogg(bytes(bad_block_ident), _valid_comment(), setup_stub)),
            ("mono-stream", _make_crafted_ogg(bytes(mono_ident), _valid_comment(), setup_stub)),
            ("44100-hz", _make_crafted_ogg(bytes(wrong_rate_ident), _valid_comment(), setup_stub)),
            ("bad-setup-magic", _make_crafted_ogg(_valid_ident(), _valid_comment(), bad_setup)),
            ("wrong-granule", _make_crafted_ogg(_valid_ident(), _valid_comment(), setup_stub, granule=4799)),
            ("chained-stream", self.valid_ogg + self.valid_ogg),
        ]

        with tempfile.TemporaryDirectory() as td:
            for name, ogg_bytes in cases:
                with self.subTest(name=name):
                    p = Path(td) / f"{name}.rwl"
                    m = dict(version=1, title=name, cols=2, rows=2, fps=30, frames=3,
                             background="#080b14", audio="audio.ogg")
                    _write_rwl(p, m, b"\x20\x00\xff\xff\xff" * 12, {"audio.ogg": ogg_bytes})
                    with self.assertRaises(bp.PackageError):
                        bp.check_package(p)


if __name__ == "__main__":
    unittest.main()
