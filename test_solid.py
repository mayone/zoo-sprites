import unittest

from canvas import blank_frame, frozen, paint, put, spans
from palette import BLUE, OUTLINE, TAN, YELLOW
from solid import BARE, BODY, STRAY, Column, ground_shadow, solid_of


def block(fills, marks=()):
    grid = blank_frame()
    paint(grid, fills, OUTLINE)
    put(grid, marks, OUTLINE)
    return frozen(grid)


def dots(points, color):
    grid = blank_frame()
    put(grid, points, color)
    return frozen(grid)


BLOCK_FILL = spans({row: (14, 18) for row in range(25, 30)})
BLOCK = block([(BLOCK_FILL, TAN)])
LINE = block([(spans({27: (10, 20)}), TAN)])
TWO = block([
    (spans({row: (10, 14) for row in range(25, 30)}), TAN),
    (spans({row: (18, 22) for row in range(25, 30)}), BLUE),
])
FACE = block([
    (spans({row: (10, 12) for row in range(10, 13)}), TAN),
    (frozenset({(10, 11)}), BLUE),
    (frozenset({(11, 11)}), YELLOW),
])
BARE_DOTS = dots([(5, 5), (6, 5)], YELLOW)
STRAY_LINE = dots([(8, 8), (9, 8)], OUTLINE)
# A fill against the left edge of the canvas, with its line on the three other sides
EDGE_FILL = ((0, 10), (0, 11), (0, 12))
EDGE_LINE = ((0, 9), (0, 13), (1, 10), (1, 11), (1, 12))
# A plus of line pixels: only its middle has no clear pixel next to it
PLUS = ((11, 10), (10, 11), (11, 11), (12, 11), (11, 12))


def against_the_edge():
    grid = blank_frame()
    put(grid, EDGE_FILL, YELLOW)
    put(grid, EDGE_LINE, OUTLINE)
    return frozen(grid)


class SolidTest(unittest.TestCase):
    # Equivalence Class: a filled block with a line around it — the solid holds the fill and not the line
    def test_line_around_a_block_is_not_in_the_solid(self):
        solid = solid_of(BLOCK, False)

        self.assertEqual(set(solid), set(BLOCK_FILL))
        self.assertEqual({column.kind for column in solid.values()}, {BODY})

    # Equivalence Class: a block of 5 by 5 pixels — two layers on each side in its middle, one at its sides, none at its corners
    def test_block_is_thickest_in_its_middle(self):
        solid = solid_of(BLOCK, False)

        layers = [[solid[(x, row)].layers for x in range(14, 19)] for row in range(25, 30)]

        self.assertEqual(layers, [
            [0, 1, 1, 1, 0],
            [1, 2, 2, 2, 1],
            [1, 2, 2, 2, 1],
            [1, 2, 2, 2, 1],
            [0, 1, 1, 1, 0],
        ])

    # Equivalence Class: a fill that is one pixel wide — one voxel deep along its whole length
    def test_line_one_pixel_wide_has_one_layer(self):
        solid = solid_of(LINE, False)

        self.assertEqual(len(solid), 11)
        self.assertEqual({column.layers for column in solid.values()}, {0})

    # Equivalence Class: a limit on the half depth below one pixel — every pixel of a thick block is one voxel deep
    def test_thickest_limits_the_depth(self):
        solid = solid_of(BLOCK, False, thickest=0.5)

        self.assertEqual({column.layers for column in solid.values()}, {0})

    # Equivalence Class: a line pixel inside the fill — it stays in the solid with the color of the line
    def test_line_inside_the_body_stays(self):
        solid = solid_of(block([(BLOCK_FILL, TAN)], marks=[(16, 27)]), False)

        self.assertEqual(solid[(16, 27)].kind, BODY)
        self.assertEqual(solid[(16, 27)].near, OUTLINE)

    # Equivalence Class: a fill with no line around it — its pixels are bare
    def test_fill_without_a_line_is_bare(self):
        solid = solid_of(BARE_DOTS, False)

        self.assertEqual(solid, {(5, 5): Column(BARE, 0, YELLOW, YELLOW), (6, 5): Column(BARE, 0, YELLOW, YELLOW)})

    # Equivalence Class: a fill against the edge of the canvas, where its line would be outside — its pixels are bare
    def test_fill_at_the_edge_of_the_canvas_is_bare(self):
        solid = solid_of(against_the_edge(), False)

        self.assertEqual(solid, {point: Column(BARE, 0, YELLOW, YELLOW) for point in EDGE_FILL})

    # Equivalence Class: line pixels that touch no fill — they stay in the solid, one voxel deep
    def test_line_away_from_the_body_is_stray(self):
        solid = solid_of(STRAY_LINE, False)

        self.assertEqual(solid, {(8, 8): Column(STRAY, 0, OUTLINE, OUTLINE), (9, 8): Column(STRAY, 0, OUTLINE, OUTLINE)})

    # Equivalence Class: a side drawing — the far half of every pixel has the color of the near half
    def test_side_drawing_has_one_color_through(self):
        solid = solid_of(FACE, False)

        self.assertEqual(len(solid), 9)
        for point, column in solid.items():
            with self.subTest(point=point):
                self.assertEqual(column.far, column.near)

    # Equivalence Class: a front drawing — the far half takes the color of the nearest fill at the edge, and of two that are as near the first by column and row
    def test_front_drawing_hides_its_face_from_behind(self):
        solid = solid_of(FACE, True)

        self.assertEqual((solid[(11, 11)].near, solid[(11, 11)].far), (YELLOW, BLUE))
        self.assertEqual((solid[(12, 11)].near, solid[(12, 11)].far), (TAN, TAN))
        self.assertEqual((solid[(10, 11)].near, solid[(10, 11)].far), (BLUE, BLUE))

    # Equivalence Class: a front drawing with no fill at its edge — the far half keeps the color of the pixel
    def test_front_drawing_without_a_fill_at_its_edge_keeps_its_color(self):
        solid = solid_of(dots(PLUS, OUTLINE), True)

        self.assertEqual(solid, {(11, 11): Column(BODY, 0, OUTLINE, OUTLINE)})


def spot_rows(spots, columns, layers):
    """The spots of a shadow on the ground, a line for each layer from the back to the front: columns and layers are (first, last)."""
    return [
        "".join("#" if (x, z) in spots else "." for x in range(columns[0], columns[1] + 1))
        for z in range(layers[0], layers[1] + 1)
    ]


class GroundShadowTest(unittest.TestCase):
    # Equivalence Class: the solid of a block, five columns wide and two layers deep on each side of its middle — an ellipse that reaches one column past its sides and one layer past its front and its back
    def test_shadow_of_a_block_is_an_ellipse_one_spot_past_it(self):
        spots = ground_shadow([solid_of(BLOCK, False)])

        self.assertEqual(spot_rows(spots, (12, 20), (-4, 4)), [
            ".........",
            "...###...",
            "..#####..",
            ".#######.",
            ".#######.",
            ".#######.",
            "..#####..",
            "...###...",
            ".........",
        ])

    # Equivalence Class: the solids of the frames of a walk, the second one four columns to the right — one ellipse around both, as deep as the deepest one
    def test_shadow_of_a_walk_goes_around_all_of_its_frames(self):
        moved = block([(frozenset((x + 4, y) for x, y in BLOCK_FILL), TAN)])

        spots = ground_shadow([solid_of(BLOCK, False), solid_of(moved, False)])

        self.assertEqual((min(x for x, _ in spots), max(x for x, _ in spots)), (13, 23))
        self.assertEqual({z for x, z in spots if x == 18}, set(range(-3, 4)))
        self.assertEqual({(x, -z) for x, z in spots}, spots)


if __name__ == "__main__":
    unittest.main()
