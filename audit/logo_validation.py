"""Validate and bound an owner-uploaded PNG without optional imaging dependencies.

Only PNG IHDR, IDAT, IEND (no metadata, APNG, ICC, text, SVG) are accepted.
Images are stored in the installation's SQLite database, not exposed as paths.
"""
import struct
import zlib
from django.core.exceptions import ValidationError

SIGNATURE = b"\\x89PNG\\r\\n\\x1a\\n"
MAX_BYTES = 96 * 1024
MAX_DIMENSION = 512
MAX_PIXELS = 512 * 512
MAX_DECODED = 2 * 1024 * 1024

def validate_logo_png(data):
    if not data or len(data) > MAX_BYTES or not data.startswith(SIGNATURE):
        raise ValidationError("Upload a PNG image no larger than 96 KB.")
    pos = len(SIGNATURE)
    seen_ihdr = False
    seen_idat = False
    seen_iend = False
    width = height = bit_depth = color_type = 0
    compressed = bytearray()
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos+4])[0]
        kind = data[pos+4:pos+8]
        end = pos + 12 + length
        if length > MAX_BYTES or end > len(data):
            raise ValidationError("Invalid PNG chunk length.")
        payload = data[pos+8:pos+8+length]
        crc = struct.unpack(">I", data[pos+8+length:end])[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            raise ValidationError("Invalid PNG checksum.")
        if not seen_ihdr:
            if kind != b"IHDR" or length != 13:
                raise ValidationError("PNG must start with IHDR.")
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if not (1 <= width <= MAX_DIMENSION and 1 <= height <= MAX_DIMENSION and width * height <= MAX_PIXELS):
                raise ValidationError("Logo dimensions must be 1–512 pixels.")
            if (bit_depth, color_type) not in ((8, 2), (8, 6)) or (compression, filtering, interlace) != (0, 0, 0):
                raise ValidationError("Use an 8-bit RGB or RGBA non-interlaced PNG.")
            seen_ihdr = True
        elif kind == b"IDAT" and not seen_iend:
            compressed.extend(payload)
            seen_idat = True
        elif kind == b"IEND" and seen_idat and length == 0:
            seen_iend = True
            if end != len(data):
                raise ValidationError("Trailing PNG data is not permitted.")
        else:
            raise ValidationError("Only simple PNG image chunks are accepted.")
        pos = end
        if seen_iend:
            break
    if not seen_iend:
        raise ValidationError("Missing PNG end marker.")
    channels = 4 if color_type == 6 else 3
    expected = height * (1 + width * channels)
    if expected > MAX_DECODED:
        raise ValidationError("Decoded PNG exceeds the size limit.")
    try:
        inflater = zlib.decompressobj()
        decoded = inflater.decompress(bytes(compressed), MAX_DECODED + 1)
        decoded += inflater.flush(MAX_DECODED + 1 - len(decoded))
    except zlib.error as exc:
        raise ValidationError("Invalid PNG image data.") from exc
    if len(decoded) != expected or not inflater.eof or inflater.unused_data:
        raise ValidationError("PNG image data is incomplete or excessive.")
    row_size = 1 + width * channels
    if any(decoded[row * row_size] > 4 for row in range(height)):
        raise ValidationError("Invalid PNG scanline filter.")
    return bytes(data)
