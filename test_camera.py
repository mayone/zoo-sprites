import unittest

from camera import Shot, picture
from canvas import spans
from palette import BLUE, OUTLINE, TAN, YELLOW
from solid import ground_shadow, solid_of
from test_solid import BARE_DOTS, BLOCK, BLOCK_FILL, FACE, STRAY_LINE, TWO, block

PITCH = (0.42261826174069944, 0.9063077870366499)
LEVEL = (0.0, 1.0)
AS_DRAWN = (0.0, 1.0)
HALF_TURN = (0.0, -1.0)
QUARTER_TURN = (1.0, 0.0)
RIGHT_END_NEARER = (-0.7071067811865476, 0.7071067811865476)
LETTERS = {None: ".", OUTLINE: "#", TAN: "t", BLUE: "b", YELLOW: "y"}
# A pixel in shade, and a pixel of the shadow on the ground
IN_SHADE = {OUTLINE: "%", TAN: "T", BLUE: "B", YELLOW: "Y"}
SHADOW = "~"
SIDE = 40
AXIS = 20
GROUND = 33
# The ground of a flat frame is the bottom edge of row 30
RAISED = GROUND - 31


def shot(turn, pitch):
    return Shot(turn, pitch, SIDE, AXIS, GROUND)


def rows(frame, columns, lines):
    """The letters of a part of a frame: columns and lines are (first, last)."""
    return [
        "".join(LETTERS[frame[y][x]] for x in range(columns[0], columns[1] + 1))
        for y in range(lines[0], lines[1] + 1)
    ]


def lit_rows(image, columns, lines):
    """The letters of a part of a picture, with its shade and its shadow: columns and lines are (first, last)."""
    return [
        "".join(
            SHADOW if (x, y) in image.shadow
            else IN_SHADE[image.frame[y][x]] if (x, y) in image.shade
            else LETTERS[image.frame[y][x]]
            for x in range(columns[0], columns[1] + 1)
        )
        for y in range(lines[0], lines[1] + 1)
    ]


def shown(image):
    """The pixels of a picture that are not empty: the solid, its line and its shadow."""
    return colored(image.frame) | image.shadow


def lit_picture(frame, pivot, turn, pitch=PITCH):
    """The picture of the solid of a side drawing, with the shadow of the drawing on the ground."""
    solid = solid_of(frame, False)
    return picture(solid, pivot, shot(turn, pitch), ground_shadow([solid]))


def colored(frame):
    return {(x, y) for y, row in enumerate(frame) for x, pixel in enumerate(row) if pixel is not None}


def placed(frame, pivot, mirrored=False):
    """A flat frame in a picture: its pivot column on the axis and its ground on the ground row."""
    grid = [[None] * SIDE for _ in range(SIDE)]
    for y, row in enumerate(frame):
        for x, pixel in enumerate(row):
            if pixel is not None:
                grid[y + RAISED][(pivot - 1 - x if mirrored else x - pivot) + AXIS] = pixel
    return tuple(tuple(row) for row in grid)


class PictureTest(unittest.TestCase):
    # Equivalence Class: a solid as it is drawn, from eye level — the flat frame again, with its line
    def test_level_view_is_the_drawing(self):
        frame = picture(solid_of(BLOCK, False), 16, shot(AS_DRAWN, LEVEL)).frame

        self.assertEqual([len(row) for row in frame], [SIDE] * SIDE)
        self.assertEqual(frame, placed(BLOCK, 16))

    # Equivalence Class: a side drawing after a half turn, from eye level — the flat frame mirrored around its axis
    def test_half_turn_mirrors_the_drawing(self):
        frame = picture(solid_of(TWO, False), 16, shot(HALF_TURN, LEVEL)).frame

        self.assertEqual(frame, placed(TWO, 16, mirrored=True))

    # Equivalence Class: a solid after a quarter turn, where each ray runs along a border between two layers — its end shows, as wide as its layers
    def test_quarter_turn_shows_the_end_of_the_solid(self):
        frame = picture(solid_of(BLOCK, False), 16, shot(QUARTER_TURN, LEVEL)).frame

        self.assertEqual(rows(frame, (16, 22), (26, 32)), [
            "..###..",
            ".#ttt#.",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            ".#ttt#.",
            "..###..",
        ])

    # Equivalence Class: a block as it is drawn, from 25 degrees above — its top shows, and its near side goes below the ground
    def test_block_from_above(self):
        frame = picture(solid_of(BLOCK, False), 16, shot(AS_DRAWN, PITCH)).frame

        self.assertEqual(rows(frame, (17, 23), (26, 33)), [
            ".#####.",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            ".#ttt#.",
            "..###..",
        ])
        self.assertEqual({(x, y) for x, y in colored(frame) if not (17 <= x <= 23 and 26 <= y <= 33)}, set())

    # Equivalence Class: two blocks, turned so that the right one is nearer and covers the left one — a line on the left one where they meet
    def test_nearer_part_puts_a_line_on_the_farther_part(self):
        frame = picture(solid_of(TWO, False), 16, shot(RIGHT_END_NEARER, PITCH)).frame

        self.assertEqual(rows(frame, (14, 26), (25, 34)), [
            ".#####.......",
            "#ttttt#......",
            "#ttttt####...",
            "#ttttt#bbb##.",
            "#tttt#bbbbbb#",
            "#tttt#bbbbbb#",
            ".#ttt#bbbbbb#",
            "..####bbbbbb#",
            "......#bbbb#.",
            ".......####..",
        ])

    # Equivalence Class: a fill with no line in the drawing — no line in the picture
    def test_bare_pixels_get_no_line(self):
        frame = picture(solid_of(BARE_DOTS, False), 6, shot(AS_DRAWN, LEVEL)).frame

        self.assertEqual(colored(frame), {(19, 7), (20, 7)})
        self.assertEqual((frame[7][19], frame[7][20]), (YELLOW, YELLOW))

    # Equivalence Class: a frame of line pixels only, with no fill — the line shows, as thin as it is drawn
    def test_stray_line_stays_as_thin_as_it_is_drawn(self):
        frame = picture(solid_of(STRAY_LINE, False), 9, shot(AS_DRAWN, LEVEL)).frame

        self.assertEqual(colored(frame), {(19, 10), (20, 10)})
        self.assertEqual((frame[10][19], frame[10][20]), (OUTLINE, OUTLINE))

    # Equivalence Class: a front drawing from behind — the far colors show, and the yellow middle of the face does not
    def test_far_half_shows_from_behind(self):
        frame = picture(solid_of(FACE, True), 11, shot(HALF_TURN, LEVEL)).frame

        self.assertEqual(frame[13][18:21], (TAN, BLUE, BLUE))

    # Equivalence Class: the same solid with its pixels in another order — the same picture, with the same shade and shadow
    def test_picture_does_not_depend_on_the_order_of_the_solid(self):
        solid = solid_of(TWO, False)
        backwards = dict(reversed(list(solid.items())))
        spots = ground_shadow([solid])

        self.assertEqual(
            picture(backwards, 16, shot(RIGHT_END_NEARER, PITCH), spots),
            picture(solid, 16, shot(RIGHT_END_NEARER, PITCH), spots),
        )

    # Equivalence Class: a solid that does not fit the picture — an error that names the pixel, and no cut picture
    def test_pixel_outside_the_canvas_is_an_error(self):
        with self.assertRaisesRegex(ValueError, r"pixel \(-?\d+, -?\d+\) is outside the 8x8 canvas"):
            picture(solid_of(BLOCK, False), 16, Shot(AS_DRAWN, LEVEL, 8, 4, GROUND))


class LightTest(unittest.TestCase):
    # Equivalence Class: a block as it is drawn, from 25 degrees above — its near side faces away from the light, and its shadow shows on each side of its foot
    def test_block_from_above_has_a_shade_and_a_shadow(self):
        image = lit_picture(BLOCK, 16, AS_DRAWN)

        self.assertEqual(lit_rows(image, (17, 23), (26, 33)), [
            ".#####.",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#TTTTT#",
            "~#TTT#~",
            "~~###~~",
        ])
        self.assertEqual({(x, y) for x, y in shown(image) if not (17 <= x <= 23 and 26 <= y <= 33)}, set())

    # Equivalence Class: two blocks turned so that the right one is nearer, from 25 degrees above — the shade on the sides that face down and to the right, and the shadow around both feet and behind them
    def test_turned_blocks_from_above_have_a_shade_and_a_shadow(self):
        image = lit_picture(TWO, 16, RIGHT_END_NEARER)

        self.assertEqual(lit_rows(image, (14, 26), (25, 35)), [
            ".#####.......",
            "#ttttt#......",
            "#ttttt####...",
            "#ttttt#bbb##.",
            "#tttt#bbbbbb#",
            "#TTTT#bbbbbb#",
            "~#TTT#BbbbbB#",
            ".~####BBbbbB#",
            "..~~~~#BBBB#.",
            ".....~~####~.",
            "........~~~..",
        ])
        self.assertEqual({(x, y) for x, y in shown(image) if not (14 <= x <= 26 and 25 <= y <= 35)}, set())

    # Equivalence Class: marks in the color of the line where the block faces away from the light — they stay in the color of the line, and the fill next to them is in shade
    def test_marks_in_the_color_of_the_line_are_never_in_shade(self):
        marked = block([(BLOCK_FILL, TAN)], marks=spans({29: (15, 17)}))

        image = lit_picture(marked, 16, AS_DRAWN)

        self.assertEqual(lit_rows(image, (17, 23), (30, 33)), [
            "#ttttt#",
            "#TTTTT#",
            "~#####~",
            "~~###~~",
        ])

    # Equivalence Class: a camera at eye level — it sees the ground from its edge, so no shadow, and the solid still has its shade
    def test_camera_at_eye_level_sees_no_shadow(self):
        image = lit_picture(BLOCK, 16, AS_DRAWN, LEVEL)

        self.assertEqual(image.shadow, frozenset())
        self.assertTrue(image.shade)

    # Equivalence Class: a picture without spots of shadow — no shadow, and the shade of the picture with them
    def test_picture_without_spots_has_no_shadow(self):
        solid = solid_of(TWO, False)

        image = picture(solid, 16, shot(RIGHT_END_NEARER, PITCH))

        self.assertEqual(image.shadow, frozenset())
        self.assertEqual(image.shade, lit_picture(TWO, 16, RIGHT_END_NEARER).shade)

    # Equivalence Class: a block two rows up, over the spots of the block on the ground — the shadow stays on the ground, so more of it shows under the block
    def test_shadow_stays_on_the_ground_under_a_lifted_solid(self):
        lifted_fill = frozenset((x, y - 2) for x, y in BLOCK_FILL)
        standing, lifted = solid_of(BLOCK, False), solid_of(block([(lifted_fill, TAN)]), False)
        spots = ground_shadow([standing, lifted])

        below = picture(standing, 16, shot(AS_DRAWN, PITCH), spots).shadow
        above = picture(lifted, 16, shot(AS_DRAWN, PITCH), spots).shadow

        self.assertEqual(spots, ground_shadow([standing]))
        self.assertLess(below, above)

    def test_lift_moves_the_picture_up_and_leaves_the_shadow_on_the_ground(self):
        solid = solid_of(BLOCK, False)
        spots = ground_shadow([solid])

        image = picture(solid, 16, shot(AS_DRAWN, PITCH), spots, lift=1)

        self.assertEqual(picture({}, 16, shot(AS_DRAWN, PITCH), spots).shadow, spans({32: (17, 23), 33: (17, 23)}))
        self.assertEqual(lit_rows(image, (17, 23), (25, 33)), [
            ".#####.",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#ttttt#",
            "#TTTTT#",
            ".#TTT#.",
            "~~###~~",
            "~~~~~~~",
        ])
        self.assertEqual({(x, y) for x, y in shown(image) if not (17 <= x <= 23 and 25 <= y <= 33)}, set())

    def test_lift_above_the_canvas_is_an_error(self):
        with self.assertRaisesRegex(ValueError, r"pixel \(\d+, -1\) is outside the 40x40 canvas"):
            picture(solid_of(BLOCK, False), 16, shot(AS_DRAWN, PITCH), lift=27)

    # Equivalence Class: the pixels in shade of the fixtures from four sides — each has a pixel in shade above, below, left or right of it
    def test_no_pixel_in_shade_stands_alone(self):
        for name, frame, faces_viewer, at in (("block", BLOCK, False, 16), ("two", TWO, False, 16), ("face", FACE, True, 11)):
            for turn in (AS_DRAWN, RIGHT_END_NEARER, QUARTER_TURN, HALF_TURN):
                with self.subTest(solid=name, turn=turn):
                    shade = picture(solid_of(frame, faces_viewer), at, shot(turn, PITCH)).shade
                    alone = [
                        (x, y) for x, y in shade if not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} & shade
                    ]

                    self.assertEqual(alone, [])


if __name__ == "__main__":
    unittest.main()
