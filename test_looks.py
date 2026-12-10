import unittest
from dataclasses import replace

from canvas import SIDE, blank_frame, frozen, paint, put, spans
from looks import centroid_x, dark_contrast, has_cross_mouth, lowest_row, problems
from palette import OUTLINE
from sprite import Character

TAN = (235, 175, 85)
BODY = spans({row: (10, 21) for row in range(14, 30)})
SMALL_BODY = spans({row: (12, 19) for row in range(12, 20)})
CROSS = ((14, 18), (16, 18), (15, 19), (14, 20), (16, 20))


def block(body, marks=()):
    grid = blank_frame()
    paint(grid, [(body, TAN)], OUTLINE)
    put(grid, marks, OUTLINE)
    return frozen(grid)


def moved_frame(frame, right, down):
    grid = blank_frame()
    for y, row in enumerate(frame):
        for x, pixel in enumerate(row):
            if pixel is not None:
                grid[y + down][x + right] = pixel
    return frozen(grid)


def raised(frame):
    return moved_frame(frame, 0, -1)


def shifted(frame, right):
    return moved_frame(frame, right, 0)


def lowered(frame, down):
    return moved_frame(frame, 0, down)


def recolored(character, old, new):
    def swap(frames):
        return tuple(tuple(tuple(new if pixel == old else pixel for pixel in row) for row in frame) for frame in frames)

    return replace(character, walk=swap(character.walk), idle=swap(character.idle))


def with_colors(character, count):
    grid = [list(row) for row in character.idle[7]]
    for index in range(count - 2):
        grid[16 + index // 12][10 + index % 12] = (200, 100 + index, 60)
    return replace(character, idle=character.idle[:7] + (frozen(grid),))


def with_cross(frame):
    grid = [list(row) for row in frame]
    put(grid, CROSS, OUTLINE)
    return frozen(grid)


STAND = block(BODY)
GOOD = Character(
    walk=(STAND, block(BODY, [(13, 18)]), STAND, block(BODY, [(18, 18)])),
    idle=(STAND,) * 7 + (block(BODY, [(15, 16), (16, 16)]),),
    flies=False,
)
WINGS_UP = block(SMALL_BODY)
WINGS_DOWN = block(SMALL_BODY, [(15, 15), (16, 15)])
GOOD_FLYER = Character(walk=(WINGS_UP, WINGS_DOWN), idle=(WINGS_UP, WINGS_DOWN) * 4, flies=True)
GOOD_HOPPER = Character(
    walk=(
        block(BODY, [(12, 20)]),
        block(BODY, [(14, 20)]),
        raised(raised(block(BODY, [(16, 20)]))),
        block(BODY, [(18, 20)]),
    ),
    idle=GOOD.idle,
    flies=False,
)


class ProblemsTest(unittest.TestCase):
    # Equivalence Class: a walker and a flyer that follow every rule — no problem
    def test_animals_that_follow_every_rule_have_no_problems(self):
        self.assertEqual(problems(GOOD), [])
        self.assertEqual(problems(GOOD_FLYER), [])

    # Equivalence Class: a walker with three walk frames, or with the same step twice — one problem about the walk
    def test_a_wrong_walk_cycle_is_a_problem(self):
        for walk in (GOOD.walk[:3], (GOOD.walk[0], GOOD.walk[1], GOOD.walk[0], GOOD.walk[1])):
            with self.subTest(frames=len(walk)):
                found = problems(replace(GOOD, walk=walk))
                self.assertEqual(len(found), 1)
                self.assertIn("walk", found[0])

    # Equivalence Class: seven idle frames — one problem about the idle
    def test_seven_idle_frames_are_a_problem(self):
        found = problems(replace(GOOD, idle=GOOD.idle[:7]))
        self.assertEqual(len(found), 1)
        self.assertIn("idle", found[0])

    # Equivalence Class: a walker one row above the ground in one frame — one problem that names row 30
    def test_feet_above_row_30_are_a_problem(self):
        lifted = (GOOD.walk[0], raised(GOOD.walk[1]), GOOD.walk[2], GOOD.walk[3])
        found = problems(replace(GOOD, walk=lifted))
        self.assertEqual(len(found), 1)
        self.assertIn("row 30", found[0])

    # Equivalence Class: an idle two pixels to the right of the walk — one problem about the jump aside; 1.5 pixels or less is none
    def test_an_idle_two_pixels_aside_is_a_problem(self):
        found = problems(replace(GOOD, idle=tuple(shifted(frame, 2) for frame in GOOD.idle)))
        self.assertEqual(len(found), 1)
        self.assertIn("aside", found[0])
        self.assertEqual(problems(replace(GOOD, idle=tuple(shifted(frame, 1) for frame in GOOD.idle))), [])

    # Equivalence Class: a fill of pure black — one problem about the dark page; the outline color itself is none
    def test_a_fill_that_the_dark_page_hides_is_a_problem(self):
        found = problems(recolored(GOOD, TAN, (0, 0, 0)))
        self.assertEqual(len(found), 1)
        self.assertIn("dark page", found[0])

    # Equivalence Class: sixteen colors — one problem about the colors
    def test_sixteen_colors_are_a_problem(self):
        found = problems(with_colors(GOOD, 16))
        self.assertEqual(len(found), 1)
        self.assertIn("colors", found[0])

    # Equivalence Class: five outline pixels as an X on the face in one frame — one problem about the cross mouth
    def test_a_cross_mouth_is_a_problem(self):
        found = problems(replace(GOOD, idle=GOOD.idle[:7] + (with_cross(GOOD.idle[7]),)))
        self.assertEqual(len(found), 1)
        self.assertIn("cross mouth", found[0])

    # Equivalence Class: a flyer three pixels below the middle of the canvas — one problem about the middle
    def test_a_flyer_off_the_middle_is_a_problem(self):
        low = replace(
            GOOD_FLYER,
            walk=tuple(lowered(frame, 3) for frame in GOOD_FLYER.walk),
            idle=tuple(lowered(frame, 3) for frame in GOOD_FLYER.idle),
        )
        found = problems(low)
        self.assertEqual(len(found), 1)
        self.assertIn("middle", found[0])


class HopTest(unittest.TestCase):
    # Equivalence Class: a hopper with four different frames and the third in the air — no problem when it is checked as a hopper
    def test_a_hopper_has_no_problems_as_a_hopper(self):
        self.assertEqual(problems(GOOD_HOPPER, hops=True), [])

    # Equivalence Class: the same hopper checked as a walker — problems, so the walker rules do not let a hop pass
    def test_a_hopper_fails_the_walker_rules(self):
        self.assertTrue(problems(GOOD_HOPPER))

    # Equivalence Class: a hop whose third frame stays on row 30 — one problem that says in the air
    def test_a_hop_whose_third_frame_stays_down_is_a_problem(self):
        first, second, _, fourth = GOOD_HOPPER.walk
        grounded = replace(GOOD_HOPPER, walk=(first, second, block(BODY, [(15, 22)]), fourth))
        found = problems(grounded, hops=True)
        self.assertEqual(len(found), 1)
        self.assertIn("in the air", found[0])

    # Equivalence Class: a hop with the same frame twice, or with three frames — one problem that counts the different frames
    def test_a_hop_with_a_repeated_frame_is_a_problem(self):
        first, second, third, fourth = GOOD_HOPPER.walk
        for walk in ((first, second, third, first), (first, second, third)):
            with self.subTest(frames=len(walk)):
                self.assertEqual(
                    problems(replace(GOOD_HOPPER, walk=walk), hops=True),
                    [f"a hop has 4 frames that all differ, this walk has 3 different frames out of {len(walk)}"],
                )

    # Equivalence Class: a hop whose second frame is off the ground — one problem that names row 30
    def test_a_hop_that_leaves_the_ground_early_is_a_problem(self):
        first, second, third, fourth = GOOD_HOPPER.walk
        found = problems(replace(GOOD_HOPPER, walk=(first, raised(second), third, fourth)), hops=True)
        self.assertEqual(len(found), 1)
        self.assertIn("row 30", found[0])

    # Equivalence Class: a flyer checked as a hopper — one problem, because the hop rules do not apply to a flyer
    def test_a_flyer_checked_as_a_hopper_is_a_problem(self):
        self.assertEqual(problems(GOOD_FLYER, hops=True), ["a flyer does not hop"])


class MeasureTest(unittest.TestCase):
    # Equivalence Class: the measures of the block fixture — its middle column, its outline row, and white brighter than the page
    def test_measures_of_the_block(self):
        self.assertEqual(centroid_x(GOOD.walk[0]), (SIDE - 1) / 2)
        self.assertEqual(lowest_row(GOOD.walk[0]), 30)
        self.assertGreater(dark_contrast((255, 255, 255)), 1.5)
        self.assertLess(dark_contrast((20, 20, 20)), 1.5)
        self.assertFalse(has_cross_mouth(GOOD.walk[0]))


if __name__ == "__main__":
    unittest.main()
