import hashlib
import unittest

import gif
from canvas import CENTER, SIDE
from characters import CAST, COPIED, HOPPERS, NEW_STYLE
from looks import problems
from palette import BLUE, BROWN, ORANGE, OUTLINE, PINK, SLATE, WHITE, YELLOW

FLYERS = ("bird", "butterfly")
COPIED_GIFS = {
    "bunny": (
        "3311ca5edf29d7ae6143fd148212b84b706c239ad7f2adaeb303a056b874e9df",
        "8e575c66724708995fb5fa52c8a0fee7ecdc1acea347f7401162f6f59ccea89c",
    ),
    "bird": (
        "22489d146a954eb065393fd962afe48b2a0e55cf5883ae44ab8f544742c054d2",
        "22489d146a954eb065393fd962afe48b2a0e55cf5883ae44ab8f544742c054d2",
    ),
    "butterfly": (
        "1ee44e3f3824c60797e1064045c7a355673cbfcdc852c708be394a365137e171",
        "1ee44e3f3824c60797e1064045c7a355673cbfcdc852c708be394a365137e171",
    ),
}


def opaque(frame):
    return [(x, y) for y, row in enumerate(frame) for x, pixel in enumerate(row) if pixel is not None]


def differing_pixels(first, second):
    return sum(a != b for row_a, row_b in zip(first, second) for a, b in zip(row_a, row_b))


def numbered(character):
    numbers = {}
    return [
        tuple(tuple(None if pixel is None else numbers.setdefault(pixel, len(numbers)) for pixel in row) for row in frame)
        for frame in character.walk + character.idle
    ]


def colors_of(character):
    return {pixel for frame in character.walk + character.idle for row in frame for pixel in row if pixel is not None}


def shape_of(character):
    return [
        tuple(tuple(pixel is not None for pixel in row) for row in frame) for frame in character.walk + character.idle
    ]


class CastTest(unittest.TestCase):
    # Equivalence Class: the cast — the animals in the order of the preview, walkers before flyers
    def test_cast_lists_the_zoo_in_order(self):
        self.assertEqual(
            list(CAST),
            [
                "lion", "zebra", "giraffe", "elephant", "hippo", "penguin", "polar_bear", "seal", "bear", "panda",
                "fox", "bunny", "monkey", "crocodile", "capybara", "flamingo", "peacock", "kangaroo", "owl", "santa",
                "bird", "butterfly",
            ],
        )
        self.assertEqual([CAST[name].flies for name in CAST], [False] * 18 + [True, True, True, True])


class CopiedTest(unittest.TestCase):
    # Equivalence Class: the three copied animals — the GIF bytes they were copied with, whatever becomes of the palette
    def test_copied_animals_keep_their_bytes(self):
        self.assertEqual(tuple(COPIED_GIFS), COPIED)
        for name, (walk, idle) in COPIED_GIFS.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256(gif.encode(CAST[name].walk)).hexdigest(), walk)
                self.assertEqual(hashlib.sha256(gif.encode(CAST[name].idle)).hexdigest(), idle)


class FlyerTest(unittest.TestCase):
    # Equivalence Class: a copied flyer — it flies, and its walk and idle have two frames each, with the wings in another place
    def test_flyers_flap_in_two_frames(self):
        for name in FLYERS:
            with self.subTest(name=name):
                flyer = CAST[name]
                self.assertIs(flyer.flies, True)
                self.assertEqual((len(flyer.walk), len(flyer.idle)), (2, 2))
                self.assertNotEqual(flyer.walk[0], flyer.walk[1])

    # Equivalence Class: all frames of a copied flyer — at most 20 by 16 pixels, centered within one pixel
    def test_flyers_sit_in_the_middle_of_the_canvas(self):
        for name in FLYERS:
            with self.subTest(name=name):
                points = [point for frame in CAST[name].walk + CAST[name].idle for point in opaque(frame)]
                left, right = min(x for x, _ in points), max(x for x, _ in points)
                top, bottom = min(y for _, y in points), max(y for _, y in points)
                self.assertLessEqual(right - left + 1, 20)
                self.assertLessEqual(bottom - top + 1, 16)
                self.assertLessEqual(abs(left + right - (SIDE - 1)), 1)
                self.assertLessEqual(abs(top + bottom - (SIDE - 1)), 1)

    # Equivalence Class: the colors of a copied flyer — colors of the shared palette only
    def test_flyers_use_the_shared_colors(self):
        for name in FLYERS:
            with self.subTest(name=name):
                self.assertLessEqual(colors_of(CAST[name]), {OUTLINE, ORANGE, BLUE, YELLOW, BROWN})


class BunnyTest(unittest.TestCase):
    # Equivalence Class: the hop — four different frames, on row 30 in the first, second, and fourth, in the air in the third
    def test_bunny_hops_in_four_frames(self):
        walk = CAST["bunny"].walk
        lowest = [max(y for _, y in opaque(frame)) for frame in walk]

        self.assertEqual(len(set(walk)), 4)
        self.assertEqual(lowest[:2] + lowest[3:], [30, 30, 30])
        self.assertLess(lowest[2], 30)

    # Equivalence Class: the idle frames — sitting on row 30, a sniff in the third and sixth, a blink in the last
    def test_bunny_sits_sniffs_and_blinks(self):
        idle = CAST["bunny"].idle
        sit, sniff, blink = idle[0], idle[2], idle[7]

        self.assertEqual(idle, (sit, sit, sniff, sit, sit, sniff, sit, blink))
        self.assertEqual(max(y for _, y in opaque(sit)), 30)
        self.assertEqual((sit[16][26], sit[15][26]), (PINK, WHITE))
        self.assertEqual((sniff[16][26], sniff[15][26]), (WHITE, PINK))
        self.assertEqual(differing_pixels(sniff, sit), 2)
        self.assertEqual((sit[15][23], blink[15][23]), (OUTLINE, WHITE))
        self.assertEqual(differing_pixels(blink, sit), 1)

    # Equivalence Class: every frame of the bunny — it faces right, so its rightmost pink pixel, the nose, is right of the middle
    def test_bunny_faces_right(self):
        for index, frame in enumerate(CAST["bunny"].walk + CAST["bunny"].idle):
            with self.subTest(frame=index):
                pink = [x for x, y in opaque(frame) if frame[y][x] == PINK]
                self.assertGreater(max(pink), CENTER)

    # Equivalence Class: the colors of the bunny — outline, white, and pink
    def test_bunny_uses_three_colors(self):
        self.assertEqual(colors_of(CAST["bunny"]), {OUTLINE, WHITE, PINK})


class BearTest(unittest.TestCase):
    # Equivalence Class: the polar bear — the pixels of the bear once each color is its order of appearance
    def test_polar_bear_shares_the_pixels_of_the_bear(self):
        self.assertEqual(numbered(CAST["polar_bear"]), numbered(CAST["bear"]))

    # Equivalence Class: the panda — the outline of the bear, white with slate ears, eye patches and limbs
    def test_panda_has_the_shape_of_the_bear(self):
        self.assertEqual(shape_of(CAST["panda"]), shape_of(CAST["bear"]))
        self.assertLessEqual({WHITE, SLATE}, colors_of(CAST["panda"]))
        self.assertNotIn(SLATE, colors_of(CAST["polar_bear"]))


class NewStyleTest(unittest.TestCase):
    # Equivalence Class: every animal drawn for the zoo — it breaks none of the look rules
    def test_new_animals_follow_the_look_rules(self):
        for name in NEW_STYLE:
            with self.subTest(name=name):
                self.assertEqual(problems(CAST[name], hops=name in HOPPERS), [])

    # Equivalence Class: the hoppers — every one is an animal that follows the look rules
    def test_hoppers_are_new_style(self):
        self.assertLessEqual(set(HOPPERS), set(NEW_STYLE))

    # Equivalence Class: the cast — every character is a copied one or follows the look rules, never both
    def test_every_character_is_new_style_or_copied(self):
        self.assertEqual(set(NEW_STYLE) | set(COPIED), set(CAST))
        self.assertFalse(set(NEW_STYLE) & set(COPIED))


class EveryCharacterTest(unittest.TestCase):
    # Equivalence Class: every frame of every character — 32 rows of 32 pixels, and at most 15 colors in walk and idle together
    def test_frames_fit_the_generator(self):
        for name, character in CAST.items():
            with self.subTest(name=name):
                for frame in character.walk + character.idle:
                    self.assertEqual([len(row) for row in frame], [SIDE] * SIDE)
                self.assertLessEqual(len(colors_of(character)), 15)


if __name__ == "__main__":
    unittest.main()
