import unittest

from camera import Shot, picture
from palette import BLUE, OUTLINE, TAN, YELLOW
from solid import solid_of
from test_solid import BARE_DOTS, BLOCK, FACE, STRAY_LINE, TWO

PITCH = (0.42261826174069944, 0.9063077870366499)
LEVEL = (0.0, 1.0)
AS_DRAWN = (0.0, 1.0)
HALF_TURN = (0.0, -1.0)
QUARTER_TURN = (1.0, 0.0)
RIGHT_END_NEARER = (-0.7071067811865476, 0.7071067811865476)
LETTERS = {None: ".", OUTLINE: "#", TAN: "t", BLUE: "b", YELLOW: "y"}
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
        frame = picture(solid_of(BLOCK, False), 16, shot(AS_DRAWN, LEVEL))

        self.assertEqual([len(row) for row in frame], [SIDE] * SIDE)
        self.assertEqual(frame, placed(BLOCK, 16))

    # Equivalence Class: a side drawing after a half turn, from eye level — the flat frame mirrored around its axis
    def test_half_turn_mirrors_the_drawing(self):
        frame = picture(solid_of(TWO, False), 16, shot(HALF_TURN, LEVEL))

        self.assertEqual(frame, placed(TWO, 16, mirrored=True))

    # Equivalence Class: a solid after a quarter turn, where each ray runs along a border between two layers — its end shows, as wide as its layers
    def test_quarter_turn_shows_the_end_of_the_solid(self):
        frame = picture(solid_of(BLOCK, False), 16, shot(QUARTER_TURN, LEVEL))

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
        frame = picture(solid_of(BLOCK, False), 16, shot(AS_DRAWN, PITCH))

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
        frame = picture(solid_of(TWO, False), 16, shot(RIGHT_END_NEARER, PITCH))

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
        frame = picture(solid_of(BARE_DOTS, False), 6, shot(AS_DRAWN, LEVEL))

        self.assertEqual(colored(frame), {(19, 7), (20, 7)})
        self.assertEqual((frame[7][19], frame[7][20]), (YELLOW, YELLOW))

    # Equivalence Class: a frame of line pixels only, with no fill — the line shows, as thin as it is drawn
    def test_stray_line_stays_as_thin_as_it_is_drawn(self):
        frame = picture(solid_of(STRAY_LINE, False), 9, shot(AS_DRAWN, LEVEL))

        self.assertEqual(colored(frame), {(19, 10), (20, 10)})
        self.assertEqual((frame[10][19], frame[10][20]), (OUTLINE, OUTLINE))

    # Equivalence Class: a front drawing from behind — the far colors show, and the yellow middle of the face does not
    def test_far_half_shows_from_behind(self):
        frame = picture(solid_of(FACE, True), 11, shot(HALF_TURN, LEVEL))

        self.assertEqual(frame[13][18:21], (TAN, BLUE, BLUE))

    # Equivalence Class: the same solid with its pixels in another order — the same picture
    def test_picture_does_not_depend_on_the_order_of_the_solid(self):
        solid = solid_of(TWO, False)
        backwards = dict(reversed(list(solid.items())))

        self.assertEqual(
            picture(backwards, 16, shot(RIGHT_END_NEARER, PITCH)), picture(solid, 16, shot(RIGHT_END_NEARER, PITCH))
        )

    # Equivalence Class: a solid that does not fit the picture — an error that names the pixel, and no cut picture
    def test_pixel_outside_the_canvas_is_an_error(self):
        with self.assertRaisesRegex(ValueError, r"pixel \(-?\d+, -?\d+\) is outside the 8x8 canvas"):
            picture(solid_of(BLOCK, False), 16, Shot(AS_DRAWN, LEVEL, 8, 4, GROUND))


if __name__ == "__main__":
    unittest.main()
