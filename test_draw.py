import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import draw
from canvas import SIDE
from characters import CAST, COPIED, NEW_STYLE
from test_gif import read_gif
from turning import SHADED_CAST, TURNING_CAST, strip

ROOT = Path(__file__).parent
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PREVIEW = Path("preview.png")
PREVIEW_3D = Path("preview3d.png")
PREVIEW_3D_SHADED = Path("preview3d-shaded.png")
BACKGROUND = (128, 128, 128)
LIGHT_PAGE = (246, 241, 231)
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

    # Equivalence Class: a render into an empty directory — walk.gif and idle.gif for each character of the cast, flat, with depth, and with depth and shadows, and the three previews
    def test_every_character_gets_six_gifs_and_the_previews(self):
        expected = sorted(
            [PREVIEW, PREVIEW_3D, PREVIEW_3D_SHADED]
            + [
                Path(folder, name, f"{kind}.gif")
                for folder in ("sprites", "sprites3d", "sprites3d-shaded")
                for name in CAST
                for kind in ("walk", "idle")
            ]
        )

        self.assertEqual(len(expected), 3 * 2 * len(CAST) + 3)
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

    # Equivalence Class: the 3D GIFs of a new animal — a walk whose frames each hold the nine directions side by side, and an idle of one cell
    def test_3d_gifs_of_a_new_animal_hold_its_strip_and_its_idle(self):
        for name in NEW_STYLE:
            turning = TURNING_CAST[name]
            for kind, frames, size in (("walk", strip(turning.walk), (360, 40)), ("idle", turning.idle, (40, 40))):
                with self.subTest(name=name, kind=kind):
                    decoded = read_gif((self.out / "sprites3d" / name / f"{kind}.gif").read_bytes())
                    self.assertEqual(decoded.frames, list(frames))
                    self.assertEqual((decoded.width, decoded.height), size)
                    self.assertEqual(set(decoded.interlaced), {False})
                    self.assertEqual(set(decoded.delays), {12})

    # Equivalence Class: the 3D GIFs of a copied animal, which has one view — a walk and an idle of one cell
    def test_3d_gifs_of_a_copied_animal_hold_one_direction(self):
        for name in COPIED:
            turning = TURNING_CAST[name]
            for kind, frames in (("walk", turning.walk[0]), ("idle", turning.idle)):
                with self.subTest(name=name, kind=kind):
                    decoded = read_gif((self.out / "sprites3d" / name / f"{kind}.gif").read_bytes())
                    self.assertEqual(decoded.frames, list(frames))
                    self.assertEqual((decoded.width, decoded.height), (40, 40))
                    self.assertEqual(set(decoded.interlaced), {False})
                    self.assertEqual(set(decoded.delays), {12})

    # Equivalence Class: the GIFs with shadows of each animal — the format of its 3D GIFs, with its frames with shadows: a strip of the nine directions for a new animal, and one cell for a copied one
    def test_shaded_gifs_hold_the_frames_with_shadows(self):
        for name, shaded in SHADED_CAST.items():
            walk = strip(shaded.walk) if name in NEW_STYLE else shaded.walk[0]
            for kind, frames, size in (("walk", walk, (40 * len(shaded.walk), 40)), ("idle", shaded.idle, (40, 40))):
                with self.subTest(name=name, kind=kind):
                    decoded = read_gif((self.out / "sprites3d-shaded" / name / f"{kind}.gif").read_bytes())
                    self.assertEqual(decoded.frames, list(frames))
                    self.assertEqual((decoded.width, decoded.height), size)
                    self.assertEqual(set(decoded.interlaced), {False})
                    self.assertEqual(set(decoded.delays), {12})
                    self.assertNotEqual(
                        (self.out / "sprites3d-shaded" / name / f"{kind}.gif").read_bytes(),
                        (self.out / "sprites3d" / name / f"{kind}.gif").read_bytes(),
                    )

    # Equivalence Class: the preview with shadows — the layout of the 3D preview, on the color of a light page, where a shadow shows
    def test_shaded_preview_shows_each_animal_on_a_light_page(self):
        image = read_png((self.out / PREVIEW_3D_SHADED).read_bytes())

        self.assertEqual((len(image[0]), len(image)), (9 * 40 * SCALE, len(CAST) * 40 * SCALE))
        for row, shaded in enumerate(SHADED_CAST.values()):
            for column in range(9):
                for y in range(40):
                    for x in range(40):
                        pixel = shaded.walk[column][1][y][x] if column < len(shaded.walk) else None
                        left = (column * 40 + x) * SCALE
                        top = (row * 40 + y) * SCALE
                        expected = LIGHT_PAGE if pixel is None else pixel
                        if image[top][left] != expected or image[top + SCALE - 1][left + SCALE - 1] != expected:
                            self.fail(f"animal {row}, direction {column}, pixel {(x, y)} is not {expected}")

    # Equivalence Class: the 3D preview — a row for each animal, its second walk frame in each of its directions, each pixel four times as large on gray
    def test_preview_3d_shows_each_animal_in_each_direction(self):
        image = read_png((self.out / PREVIEW_3D).read_bytes())

        self.assertEqual((len(image[0]), len(image)), (9 * 40 * SCALE, len(CAST) * 40 * SCALE))
        for row, turning in enumerate(TURNING_CAST.values()):
            for column in range(9):
                for y in range(40):
                    for x in range(40):
                        pixel = turning.walk[column][1][y][x] if column < len(turning.walk) else None
                        left = (column * 40 + x) * SCALE
                        top = (row * 40 + y) * SCALE
                        expected = BACKGROUND if pixel is None else pixel
                        if image[top][left] != expected or image[top + SCALE - 1][left + SCALE - 1] != expected:
                            self.fail(f"animal {row}, direction {column}, pixel {(x, y)} is not {expected}")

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

    # Equivalence Class: the files in the repository — the GIF files have the bytes of a fresh render, and each preview has its pixels
    def test_committed_files_are_current(self):
        for path in files_under(self.out):
            with self.subTest(path=str(path)):
                committed = (ROOT / path).read_bytes()
                fresh = (self.out / path).read_bytes()
                if path in (PREVIEW, PREVIEW_3D, PREVIEW_3D_SHADED):
                    same_pixels = read_png(committed) == read_png(fresh)
                    self.assertTrue(same_pixels, f"{path} does not show what draw.py draws")
                else:
                    self.assertEqual(committed, fresh)

    # Equivalence Class: the sprites folder of the repository — one folder for each character of the cast and no other
    def test_sprites_folder_holds_only_the_cast(self):
        self.assertEqual(sorted(path.name for path in (ROOT / "sprites").iterdir()), sorted(CAST))

    # Equivalence Class: the sprites3d folder of the repository — one folder for each character of the cast and no other
    def test_sprites3d_folder_holds_only_the_cast(self):
        self.assertEqual(sorted(path.name for path in (ROOT / "sprites3d").iterdir()), sorted(CAST))

    # Equivalence Class: the sprites3d-shaded folder of the repository — one folder for each character of the cast and no other
    def test_sprites3d_shaded_folder_holds_only_the_cast(self):
        self.assertEqual(sorted(path.name for path in (ROOT / "sprites3d-shaded").iterdir()), sorted(CAST))


if __name__ == "__main__":
    unittest.main()
