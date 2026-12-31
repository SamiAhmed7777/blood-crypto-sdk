"""Bounded, dependency-free canonical PNG validation for submitted brand assets.

The accepted subset is intentionally small: RGB/RGBA 8-bit non-interlaced
images, no ancillary chunks. The returned bytes are re-encoded from pixels,
not copied from potentially attacker-controlled PNG chunks.
"""
import struct
import zlib

from .core import ExplorerError

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_FILE = 262144
MAX_SIDE = 512


def _fail(message):
    raise ExplorerError(400, message)


def _chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff))


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def canonical_logo(raw):
    """Return a freshly encoded, metadata-free PNG or reject invalid input."""
    if not isinstance(raw, bytes) or len(raw) > MAX_FILE or not raw.startswith(SIGNATURE):
        _fail("invalid or oversized PNG")
    pos, header, compressed = len(SIGNATURE), None, bytearray()
    ended = False
    while pos < len(raw):
        if len(raw) - pos < 12:
            _fail("truncated PNG chunk")
        size, kind = struct.unpack_from(">I4s", raw, pos)
        end = pos + 12 + size
        if end > len(raw):
            _fail("truncated PNG chunk data")
        data = raw[pos + 8:end - 4]
        crc = struct.unpack_from(">I", raw, end - 4)[0]
        if zlib.crc32(kind + data) & 0xffffffff != crc:
            _fail("invalid PNG CRC")
        if kind == b"IHDR":
            if header is not None or pos != len(SIGNATURE) or size != 13:
                _fail("invalid PNG header")
            w, h, depth, color, compression, filter_method, interlace = struct.unpack(">IIBBBBB", data)
            if (not 1 <= w <= MAX_SIDE or not 1 <= h <= MAX_SIDE
                    or depth != 8 or color not in (2, 6)
                    or (compression, filter_method, interlace) != (0, 0, 0)):
                _fail("logo must be 8-bit non-interlaced RGB or RGBA, <=512x512")
            header = data
        elif kind == b"IDAT":
            if header is None:
                _fail("PNG data before header")
            compressed.extend(data)
        elif kind == b"IEND":
            if size or header is None or not compressed or end != len(raw):
                _fail("invalid PNG end or trailing data")
            ended = True
            break
        else:
            _fail("PNG logo must not contain ancillary or unsupported chunks")
        pos = end
    if not ended:
        _fail("missing PNG end")
    bpp = 3 if color == 2 else 4
    stride = w * bpp
    expected = h * (stride + 1)
    decoder = zlib.decompressobj()
    try:
        rows = decoder.decompress(bytes(compressed), expected + 1)
    except zlib.error as exc:
        raise ExplorerError(400, "invalid PNG compressed data") from exc
    if (len(rows) != expected or not decoder.eof or decoder.unconsumed_tail
            or decoder.unused_data):
        _fail("invalid or oversized PNG pixel stream")
    # Decode all five standard row filters to actual pixels. Re-encode using
    # filter 0; no original metadata or opaque bytes survive.
    output = bytearray()
    prev = bytearray(stride)
    for y in range(h):
        offset = y * (stride + 1)
        mode = rows[offset]
        if mode > 4:
            _fail("invalid PNG row filter")
        current = bytearray(rows[offset + 1:offset + 1 + stride])
        for x in range(stride):
            left = current[x - bpp] if x >= bpp else 0
            above = prev[x]
            upper_left = prev[x - bpp] if x >= bpp else 0
            predictor = (0 if mode == 0 else left if mode == 1 else above
                         if mode == 2 else (left + above) // 2
                         if mode == 3 else _paeth(left, above, upper_left))
            current[x] = (current[x] + predictor) & 255
        output.append(0)
        output.extend(current)
        prev = current
    # Canonical output can be slightly larger than compressed input. Reject
    # rather than allow an asset to exceed the same public size cap.
    result = SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(output, 9)) + _chunk(b"IEND", b"")
    if len(result) > MAX_FILE:
        _fail("canonical PNG exceeds logo size limit")
    return result
