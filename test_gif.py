import struct
import unittest
from dataclasses import dataclass, field

import gif
from canvas import SIDE

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)


@dataclass
class Gif:
    signature: bytes = b""
    width: int = 0
    height: int = 0
    table: list = field(default_factory=list)
    loops: bool = False
    frames: list = field(default_factory=list)
    delays: list = field(default_factory=list)
    disposals: list = field(default_factory=list)
    transparent: list = field(default_factory=list)
    interlaced: list = field(default_factory=list)
    widest_codes: list = field(default_factory=list)


def read_sub_blocks(data, position):
    body = bytearray()
    while True:
        size = data[position]
        position += 1
        if size == 0:
            return bytes(body), position
        body += data[position:position + size]
        position += size


def unpack_lzw(min_code_size, data):
    clear = 1 << min_code_size
    end = clear + 1
    size = min_code_size + 1
    widest = size
    table = []
    previous = None
    out = bytearray()
    bits = 0
    bit_count = 0
    for byte in data:
        bits |= byte << bit_count
        bit_count += 8
        while bit_count >= size:
            code = bits & ((1 << size) - 1)
            bits >>= size
            bit_count -= size
            if code == clear:
                table = [bytes([value]) for value in range(clear)] + [b"", b""]
                size = min_code_size + 1
                previous = None
                continue
            if code == end:
                return bytes(out), widest
            if previous is None:
                entry = table[code]
            elif code < len(table):
                entry = table[code]
                table.append(previous + entry[:1])
            elif code == len(table):
                entry = previous + previous[:1]
                table.append(entry)
            else:
                raise ValueError(f"LZW code {code} is not in the table of {len(table)} entries")
            out += entry
            previous = entry
            if len(table) == 1 << size and size < 12:
                size += 1
                widest = max(widest, size)
    raise ValueError("the LZW data has no end code")


def read_gif(data):
    result = Gif(signature=data[:6])
    result.width, result.height, flags = struct.unpack_from("<HHB", data, 6)
    position = 13
    if flags & 0x80:
        count = 2 << (flags & 0x07)
        raw = data[position:position + 3 * count]
        result.table = [tuple(raw[start:start + 3]) for start in range(0, len(raw), 3)]
        position += 3 * count
    delay = None
    disposal = None
    transparent = None
    while True:
        block = data[position]
        position += 1
        if block == 0x3B:
            if position != len(data):
                raise ValueError("bytes after the GIF trailer")
            return result
        if block == 0x21:
            label = data[position]
            body, position = read_sub_blocks(data, position + 1)
            if label == 0xF9:
                disposal = (body[0] >> 2) & 0x07
                delay = struct.unpack_from("<H", body, 1)[0]
                transparent = body[3] if body[0] & 0x01 else None
            elif label == 0xFF and body.startswith(b"NETSCAPE2.0"):
                result.loops = True
            continue
        if block != 0x2C:
            raise ValueError(f"unknown GIF block {block:#x}")
        left, top, width, height, image_flags = struct.unpack_from("<HHHHB", data, position)
        position += 9
        if image_flags & 0x80:
            raise ValueError("a local color table")
        if (left, top, width, height) != (0, 0, result.width, result.height):
            raise ValueError("a frame that does not cover the canvas")
        min_code_size = data[position]
        packed, position = read_sub_blocks(data, position + 1)
        indexes, widest = unpack_lzw(min_code_size, packed)
        if len(indexes) != width * height:
            raise ValueError(f"{len(indexes)} pixels in a frame of {width * height}")
        result.frames.append(tuple(
            tuple(None if index == transparent else result.table[index] for index in indexes[row * width:(row + 1) * width])
            for row in range(height)
        ))
        result.delays.append(delay)
        result.disposals.append(disposal)
        result.transparent.append(transparent)
        result.interlaced.append(bool(image_flags & 0x40))
        result.widest_codes.append(widest)


def frame(pixels, side=SIDE):
    return tuple(tuple(pixels.get((x, y)) for x in range(side)) for y in range(side))


A = frame({**{(x, y): RED for x in range(2, 6) for y in range(3, 7)}, (31, 31): GREEN})
B = frame({(x, 0): BLUE for x in range(SIDE)})


class EncodeTest(unittest.TestCase):
    # Equivalence Class: two frames with three colors and transparent pixels — the decoded frames are the same
    def test_frames_survive_a_round_trip(self):
        self.assertEqual(read_gif(gif.encode([A, B])).frames, [A, B])

    # Equivalence Class: a frame without repeating runs, so the LZW table outgrows its first code size — the decoded frame is the same
    def test_code_size_grows_inside_a_frame(self):
        colors = (None, RED, GREEN, BLUE, WHITE)
        noisy = frame({(x, y): colors[(x * 7 + y * 13) % 5] for x in range(SIDE) for y in range(SIDE)})

        decoded = read_gif(gif.encode([noisy]))

        self.assertEqual(decoded.frames, [noisy])
        self.assertGreaterEqual(decoded.widest_codes[0], 6)

    # Equivalence Class: a frame whose last code fills the table of the current code size, so the end code is one bit longer — the decoded frame is the same
    def test_end_code_follows_the_last_growth_of_the_code_size(self):
        colors = (None, RED, GREEN, BLUE)
        eleven_single_codes = (tuple(colors[index] for index in (0, 0, 1, 0, 2, 0, 3, 1, 1, 2, 1)),)

        self.assertEqual(read_gif(gif.encode([eleven_single_codes])).frames, [eleven_single_codes])

    # Equivalence Class: a frame of one color, one long run — the decoded frame is the same
    def test_one_color_frame_survives_a_round_trip(self):
        filled = frame({(x, y): RED for x in range(SIDE) for y in range(SIDE)})

        self.assertEqual(read_gif(gif.encode([filled])).frames, [filled])

    # Equivalence Class: the container of two frames — GIF89a, the canvas size, a loop, and for each frame the delay, disposal 2, transparent index 0, no interlace
    def test_container_fields(self):
        decoded = read_gif(gif.encode([A, B]))

        self.assertEqual(decoded.signature, b"GIF89a")
        self.assertEqual((decoded.width, decoded.height), (32, 32))
        self.assertIs(decoded.loops, True)
        self.assertEqual(decoded.delays, [12, 12])
        self.assertEqual(decoded.disposals, [2, 2])
        self.assertEqual(decoded.transparent, [0, 0])
        self.assertEqual(decoded.interlaced, [False, False])
        self.assertEqual(decoded.table[:4], [(0, 0, 0), RED, GREEN, BLUE])

    # Equivalence Class: another delay — every frame has it
    def test_delay_is_written(self):
        self.assertEqual(read_gif(gif.encode([A], delay=25)).delays, [25])

    # Equivalence Class: the same frames twice — the same bytes
    def test_same_frames_give_the_same_bytes(self):
        self.assertEqual(gif.encode([A, B]), gif.encode([A, B]))

    # Equivalence Class: frames of two sizes, or no frame — ValueError
    def test_frames_of_other_sizes_are_rejected(self):
        small = frame({(0, 0): RED}, side=16)
        for frames in ([A, small], []):
            with self.subTest(frames=len(frames)), self.assertRaises(ValueError):
                gif.encode(frames)


if __name__ == "__main__":
    unittest.main()
