import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import draw
from canvas import SIDE
from characters import CAST
from test_gif import read_gif

ROOT = Path(__file__).parent
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PREVIEW = Path("preview.png")
BACKGROUND = (128, 128, 128)
SCALE = 4


def files_under(directory):
    return sorted(path.relative_to(directory) for path in directory.rglob("*") if path.is_file())


def read_png(data):
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    position = len(PNG_SIGNATURE)
    packed = b""
    width = height = 0
    while position < len(data):
        length, tag = struct.unpack_from(">I4s", data, position)
        body = data[position + 8:position + 8 + length]
        if tag == b"IHDR":
            width, height, depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if (depth, color_type, interlace) != (8, 2, 0):
                raise ValueError("not an 8-bit RGB image without interlace")
        elif tag == b"IDAT":
            packed += body
        position += 12 + length
    raw = zlib.decompress(packed)
    stride = 1 + 3 * width
    rows = []
    for y in range(height):
        line = raw[y * stride:(y + 1) * stride]
        if line[0] != 0:
            raise ValueError(f"row {y} has filter {line[0]}")
        rows.append([tuple(line[1 + 3 * x:4 + 3 * x]) for x in range(width)])
    return rows


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        draw.render(cls.out)

    # Equivalence Class: a render into an empty directory — walk.gif and idle.gif for each character of the cast, and preview.png
    def test_every_character_gets_two_gifs_and_the_preview(self):
        expected = sorted(
            [PREVIEW] + [Path("sprites", name, f"{kind}.gif") for name in CAST for kind in ("walk", "idle")]
        )

        self.assertEqual(files_under(self.out), expected)

    # Equivalence Class: each written GIF — the frames of its character, 32 by 32, no interlace, 12 centiseconds a frame
    def test_gifs_hold_the_frames_of_the_cast(self):
        for name, character in CAST.items():
            for kind, frames in (("walk", character.walk), ("idle", character.idle)):
                with self.subTest(name=name, kind=kind):
                    decoded = read_gif((self.out / "sprites" / name / f"{kind}.gif").read_bytes())
                    self.assertEqual(decoded.frames, list(frames))
                    self.assertEqual((decoded.width, decoded.height), (32, 32))
                    self.assertEqual(set(decoded.interlaced), {False})
                    self.assertEqual(set(decoded.delays), {12})

    # Equivalence Class: the preview — a row for each character, walk frames then idle frames, each pixel four times as large on gray
    def test_preview_shows_every_frame_enlarged(self):
        image = read_png((self.out / PREVIEW).read_bytes())
        columns = max(len(character.walk) + len(character.idle) for character in CAST.values())

        self.assertEqual((len(image[0]), len(image)), (columns * SIDE * SCALE, len(CAST) * SIDE * SCALE))
        for row, character in enumerate(CAST.values()):
            frames = character.walk + character.idle
            for column in range(columns):
                for y in range(SIDE):
                    for x in range(SIDE):
                        pixel = frames[column][y][x] if column < len(frames) else None
                        left = (column * SIDE + x) * SCALE
                        top = (row * SIDE + y) * SCALE
                        expected = BACKGROUND if pixel is None else pixel
                        if image[top][left] != expected or image[top + SCALE - 1][left + SCALE - 1] != expected:
                            self.fail(f"character {row}, frame {column}, pixel {(x, y)} is not {expected}")

    # Equivalence Class: a second render — every file has the same bytes
    def test_rendering_twice_gives_the_same_bytes(self):
        again = Path(self.enterContext(tempfile.TemporaryDirectory()))

        draw.render(again)

        for path in files_under(self.out):
            with self.subTest(path=str(path)):
                self.assertEqual((again / path).read_bytes(), (self.out / path).read_bytes())

    # Equivalence Class: the files in the repository — the GIF files have the bytes of a fresh render, and the preview has its pixels
    def test_committed_files_are_current(self):
        for path in files_under(self.out):
            with self.subTest(path=str(path)):
                committed = (ROOT / path).read_bytes()
                fresh = (self.out / path).read_bytes()
                if path == PREVIEW:
                    same_pixels = read_png(committed) == read_png(fresh)
                    self.assertTrue(same_pixels, "preview.png does not show what draw.py draws")
                else:
                    self.assertEqual(committed, fresh)

    # Equivalence Class: the sprites folder of the repository — one folder for each character of the cast and no other
    def test_sprites_folder_holds_only_the_cast(self):
        self.assertEqual(sorted(path.name for path in (ROOT / "sprites").iterdir()), sorted(CAST))


if __name__ == "__main__":
    unittest.main()
