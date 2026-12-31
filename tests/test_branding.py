import contextlib
import io
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from blood_crypto_sdk.branding import SIGNATURE, _chunk, canonical_logo
from blood_crypto_sdk.check_profiles import main
from blood_crypto_sdk.core import ExplorerError


def png(rows=b"\0\1\2\3", w=1, h=1, color=2, chunks=(), payload=None, suffix=b""):
    hdr = struct.pack(">IIBBBBB", w, h, 8, color, 0, 0, 0)
    compressed = zlib.compress(rows) if payload is None else payload
    return SIGNATURE + _chunk(b"IHDR", hdr) + b"".join(chunks) + _chunk(b"IDAT", compressed) + _chunk(b"IEND", b"") + suffix


def pixels(raw):
    pos = len(SIGNATURE)
    data = b""
    while pos < len(raw):
        n, kind = struct.unpack_from(">I4s", raw, pos)
        if kind == b"IDAT":
            data += raw[pos+8:pos+8+n]
        pos += n+12
    return zlib.decompress(data)


class Branding(unittest.TestCase):
    def test_rgb_and_rgba(self):
        for color, row in ((2,b"\0\1\2\3"),(6,b"\0\1\2\3\4")):
            with self.subTest(color=color):
                canonical = canonical_logo(png(row,color=color))
                self.assertEqual(pixels(canonical),row)
                self.assertEqual(canonical_logo(canonical),canonical)
    def test_decode_all_filters(self):
        # Two RGB pixels on five rows. Identical color across rows; choose
        # residual values to recover the same pixels with each PNG filter.
        first = b"\x10\x20\x30"
        second = b"\x20\x40\x60"
        base = first+second
        rows = (b"\0"+base+b"\1"+first+first+b"\2"+b"\0"*6
                +b"\3"+bytes([8,16,24,8,16,24])+b"\4"+b"\0"*6)
        self.assertEqual(pixels(canonical_logo(png(rows,w=2,h=5))),(b"\0"+base)*5)
    def test_split_idat(self):
        data=zlib.compress(b"\0\1\2\3")
        raw=SIGNATURE+_chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+_chunk(b"IDAT",data[:3])+_chunk(b"IDAT",data[3:])+_chunk(b"IEND",b"")
        self.assertEqual(pixels(canonical_logo(raw)),b"\0\1\2\3")
    def test_header_only_rejected(self):
        with self.assertRaises(ExplorerError):
            canonical_logo(SIGNATURE+_chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0)))
    def test_bad_crc_rejected(self):
        raw=bytearray(png()); raw[29] ^= 1
        with self.assertRaises(ExplorerError): canonical_logo(bytes(raw))
    def test_trailing_and_truncated_rejected(self):
        for raw in (png(suffix=b"payload"),png()[:-1],png()[:-12]):
            with self.subTest(raw=raw[-12:]),self.assertRaises(ExplorerError):
                canonical_logo(raw)
    def test_oversize_dimensions_and_inflation_rejected(self):
        for raw in (png(w=513),png(b"\0"*1048576)):
            with self.assertRaises(ExplorerError): canonical_logo(raw)
    def test_bad_filter_or_pixel_count_rejected(self):
        for raw in (png(b"\5\1\2\3"),png(b"\0\1"),png(b"\0\1\2\3\4")):
            with self.assertRaises(ExplorerError): canonical_logo(raw)
    def test_zlib_trailing_stream_rejected(self):
        data=zlib.compress(b"\0\1\2\3")
        for raw in (png(payload=data+b"x"),png(payload=data+data),png(payload=data[:-1]),png(payload=b"not zlib")):
            with self.assertRaises(ExplorerError): canonical_logo(raw)
    def test_ancillary_rejected(self):
        with self.assertRaises(ExplorerError): canonical_logo(png(chunks=(_chunk(b"tEXt",b"key\0value"),)))
    def test_cli_pass_and_invalid_profile(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(Path(__file__).resolve().parents[1]/"profiles")]),0)
        self.assertIn("7 valid manifests; 0 approved",out.getvalue())
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()) as err:
            Path(tmp,"invalid.json").write_text("{bad")
            self.assertEqual(main([tmp]),1)
            self.assertIn("invalid profile JSON",err.getvalue())
