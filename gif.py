import struct
from collections.abc import Sequence

from canvas import Color, Frame

TRANSPARENT_INDEX = 0
DISPOSE_TO_BACKGROUND = 2
HAS_TRANSPARENCY = 1
GLOBAL_TABLE = 0x80
COLOR_RESOLUTION = 0x70
LARGEST_TABLE = 256
LZW_CODES = 4096
LONGEST_CODE = 12
SUB_BLOCK_BYTES = 255


def encode(frames: Sequence[Frame], delay: int = 12) -> bytes:
    if not frames:
        raise ValueError("no frame to encode")
    height = len(frames[0])
    width = len(frames[0][0])
    if any(len(frame) != height or any(len(row) != width for row in frame) for frame in frames):
        raise ValueError("the frames have different sizes")

    numbers: dict[Color, int] = {}
    indexed = [
        bytes(
            TRANSPARENT_INDEX if pixel is None else numbers.setdefault(pixel, len(numbers) + 1)
            for row in frame
            for pixel in row
        )
        for frame in frames
    ]
    entries = len(numbers) + 1
    if entries > LARGEST_TABLE:
        raise ValueError(f"{len(numbers)} colors, a GIF holds {LARGEST_TABLE - 1} next to the transparent one")
    table_bits = max(1, (entries - 1).bit_length())
    table = [(0, 0, 0), *numbers] + [(0, 0, 0)] * ((1 << table_bits) - entries)
    min_code_size = max(2, table_bits)

    data = bytearray(b"GIF89a")
    data += struct.pack("<HHBBB", width, height, GLOBAL_TABLE | COLOR_RESOLUTION | (table_bits - 1), 0, 0)
    data += bytes(part for color in table for part in color)
    data += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01" + struct.pack("<H", 0) + b"\x00"
    for indexes in indexed:
        flags = (DISPOSE_TO_BACKGROUND << 2) | HAS_TRANSPARENCY
        data += b"\x21\xF9\x04" + struct.pack("<BHB", flags, delay, TRANSPARENT_INDEX) + b"\x00"
        data += b"\x2C" + struct.pack("<HHHHB", 0, 0, width, height, 0)
        data.append(min_code_size)
        packed = _pack_lzw(min_code_size, indexes)
        for start in range(0, len(packed), SUB_BLOCK_BYTES):
            block = packed[start:start + SUB_BLOCK_BYTES]
            data.append(len(block))
            data += block
        data.append(0)
    data.append(0x3B)
    return bytes(data)


def _pack_lzw(min_code_size: int, indexes: bytes) -> bytes:
    clear = 1 << min_code_size
    end = clear + 1
    out = bytearray()
    bits = 0
    bit_count = 0
    size = min_code_size + 1

    def emit(code: int) -> None:
        nonlocal bits, bit_count
        bits |= code << bit_count
        bit_count += size
        while bit_count >= 8:
            out.append(bits & 0xFF)
            bits >>= 8
            bit_count -= 8

    table = {bytes([value]): value for value in range(clear)}
    next_code = clear + 2
    emit(clear)
    current = b""
    for index in indexes:
        candidate = current + bytes([index])
        if candidate in table:
            current = candidate
            continue
        emit(table[current])
        if next_code == LZW_CODES:
            emit(clear)
            table = {bytes([value]): value for value in range(clear)}
            next_code = clear + 2
            size = min_code_size + 1
        else:
            table[candidate] = next_code
            next_code += 1
            if next_code > 1 << size and size < LONGEST_CODE:
                size += 1
        current = bytes([index])
    emit(table[current])
    if next_code == 1 << size and size < LONGEST_CODE:
        size += 1
    emit(end)
    if bit_count:
        out.append(bits & 0xFF)
    return bytes(out)
