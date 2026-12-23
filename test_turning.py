import ast
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from camera import Shot, picture
from characters import CAST, COPIED, NEW_STYLE
from looks import MAX_SHIFT, centroid_x
from palette import ORANGE, OUTLINE, SHADOW, WHITE, in_shade
from solid import ground_shadow, solid_of
from test_camera import placed
from turning import (
    AXIS,
    DIRECTIONS,
    FROM_THE_SIDE,
    GROUND,
    HEADINGS,
    LEVEL,
    PITCH,
    SHADED_CAST,
    SIDE,
    THIN,
    TURNING_CAST,
    pivot,
    strip,
    turn_of,
    turning_of,
)

ROOT = Path(__file__).parent
# The side of a flat frame
CANVAS = 32
AS_DRAWN = (0.0, 1.0)
HALF_TURN = (0.0, -1.0)
# The names of math that give the same digits on every computer and Python
SAME_EVERYWHERE = {"sqrt", "floor", "ceil", "inf"}


def every_frame(turning):
    return [frame for direction in turning.walk for frame in direction] + list(turning.idle)


def colors_of(frames):
    return {pixel for frame in frames for row in frame for pixel in row if pixel is not None}


def shadow_of(frame, shaded):
    """The pixels of the shadow in a frame with shadows: where the frame with depth is empty."""
    return {
        (x, y)
        for y, (row, shaded_row) in enumerate(zip(frame, shaded))
        for x, (color, shown) in enumerate(zip(row, shaded_row))
        if color is None and shown is not None
    }


def opaque(frame):
    return {(x, y) for y, row in enumerate(frame) for x, pixel in enumerate(row) if pixel is not None}


def mirrored(frame):
    return tuple(tuple(reversed(row)) for row in frame)


def raised(frame, lift):
    return frame[lift:] + ((None,) * len(frame[0]),) * lift


def front_lifts(name):
    return {"seal": (0, 1, 0, 0), "kangaroo": (0, 0, 3, 0), "owl": (0, 0), "santa": (0, 0)}.get(name, (0, 1, 0, 1))


def body_of(frame, shaded):
    return tuple(
        tuple(shown if color is not None else None for color, shown in zip(row, shaded_row))
        for row, shaded_row in zip(frame, shaded)
    )


def drawings(name):
    """Each different flat frame of an animal: its frames, the frame, and whether it faces the viewer."""
    character = CAST[name]
    for frames, faces_viewer in ((character.walk, False), (character.idle, name in NEW_STYLE)):
        for frame in dict.fromkeys(frames):
            yield frames, frame, faces_viewer


def arithmetic_that_can_differ(source):
    """What in a module can give other digits on another computer or Python.

    The parts of math that are not in SAME_EVERYWHERE, under any name; sum, pow
    and round; and a power that is not a whole number that is written out.
    """
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module == "math":
            found.append("from math import")
        elif isinstance(node, ast.Import) and any(alias.name == "math" and alias.asname for alias in node.names):
            found.append("import math as")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "math":
            if node.attr not in SAME_EVERYWHERE:
                found.append(f"math.{node.attr}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("sum", "pow", "round"):
            found.append(f"{node.func.id}()")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if not (isinstance(node.right, ast.Constant) and type(node.right.value) is int):
                found.append("a power that is not a whole number")
    return found


class HeadingsTest(unittest.TestCase):
    # Equivalence Class: the nine directions — from facing the viewer, over facing the right, to facing away
    def test_headings_go_from_the_front_over_the_right_to_the_back(self):
        self.assertEqual(len(HEADINGS), DIRECTIONS)
        self.assertEqual((HEADINGS[0], HEADINGS[4], HEADINGS[8]), ((0.0, 1.0), (1.0, 0.0), (0.0, -1.0)))
        sines = [sine for sine, _ in HEADINGS[:5]]
        self.assertEqual(sines, sorted(set(sines)))
        for direction in range(5):
            with self.subTest(direction=direction):
                sine, cosine = HEADINGS[direction]
                self.assertEqual(HEADINGS[8 - direction], (sine, -cosine))

    # Equivalence Class: a direction between two axes of the picture — the turn of the solid is smaller, because the camera sees the ground squashed
    def test_headings_allow_for_the_squashed_ground(self):
        expected = {
            1: (0.1724321482694466, 0.9850213978605661),
            2: (0.38928162063502497, 0.9211187870387665),
            3: (0.714172571469341, 0.6999696694578051),
        }
        for direction, (sine, cosine) in expected.items():
            with self.subTest(direction=direction):
                self.assertAlmostEqual(HEADINGS[direction][0], sine, places=12)
                self.assertAlmostEqual(HEADINGS[direction][1], cosine, places=12)

    # Equivalence Class: the turn of a drawing for a direction — none for a front drawing toward the viewer and for a side drawing to the right
    def test_turn_of_a_drawing_depends_on_where_it_faces(self):
        self.assertEqual(turn_of(0, True), (0.0, 1.0))
        self.assertEqual(turn_of(2, True), HEADINGS[2])
        self.assertEqual(turn_of(4, False), (0.0, 1.0))
        self.assertEqual(turn_of(0, False), (-1.0, 0.0))
        self.assertEqual(turn_of(8, False), (1.0, 0.0))
        self.assertLess(turn_of(3, False)[0], 0)
        self.assertGreater(turn_of(5, False)[0], 0)


class PivotTest(unittest.TestCase):
    # Equivalence Class: the frames of a walk or an idle — the column whose left edge is nearest the middle of all the pixels that they draw, which the tail of the lion pulls less than the middle of its columns
    def test_pivot_is_the_middle_of_the_drawn_pixels(self):
        self.assertEqual(pivot(CAST["lion"].walk), 16)
        self.assertEqual(pivot(CAST["lion"].idle), 17)


class TurningCastTest(unittest.TestCase):
    # Equivalence Class: the animals with depth — every animal of the cast, in its order
    def test_every_animal_turns_in_the_order_of_the_cast(self):
        self.assertEqual(list(TURNING_CAST), list(CAST))

    # Equivalence Class: a new animal — a walk for each of the nine directions and an idle, with the frame counts of the flat animal, each 40 by 40
    def test_new_animal_walks_in_nine_directions(self):
        for name in NEW_STYLE:
            with self.subTest(name=name):
                turning = TURNING_CAST[name]
                self.assertEqual([len(direction) for direction in turning.walk], [len(CAST[name].walk)] * 9)
                self.assertEqual(len(turning.idle), len(CAST[name].idle))
                for frame in every_frame(turning):
                    self.assertEqual([len(row) for row in frame], [40] * 40)

    # Equivalence Class: a copied animal, which has one view — a walk in one direction, with the frame counts of the flat animal, each 40 by 40
    def test_copied_animal_walks_in_one_direction(self):
        for name in COPIED:
            with self.subTest(name=name):
                turning = TURNING_CAST[name]
                self.assertEqual([len(direction) for direction in turning.walk], [len(CAST[name].walk)])
                self.assertEqual(len(turning.idle), len(CAST[name].idle))
                for frame in every_frame(turning):
                    self.assertEqual([len(row) for row in frame], [40] * 40)

    def test_side_drawing_walks_and_front_drawing_rises_with_the_steps_of_the_animal(self):
        for name in NEW_STYLE:
            character, thickest = CAST[name], THIN.get(name)
            for direction, walk in enumerate(TURNING_CAST[name].walk):
                with self.subTest(name=name, direction=direction):
                    if direction in (3, 4, 5):
                        shot = Shot(turn_of(direction, False), PITCH, SIDE, AXIS, GROUND)
                        expected = tuple(
                            picture(solid_of(frame, False, thickest), pivot(character.walk), shot).frame
                            for frame in character.walk
                        )
                    else:
                        shot = Shot(turn_of(direction, True), PITCH, SIDE, AXIS, GROUND)
                        front = picture(solid_of(character.idle[0], True, thickest), pivot(character.idle), shot).frame
                        expected = tuple(raised(front, lift) for lift in front_lifts(name))
                    self.assertEqual(walk, expected)

    def test_front_drawing_of_a_hop_rises_as_high_as_the_side_drawing_is_above_the_ground(self):
        crouch, launch, flight, land = CAST["kangaroo"].walk
        jumper = replace(CAST["kangaroo"], walk=(crouch, launch, raised(flight, 1), land))

        walk = turning_of("kangaroo", jumper).walk[0]

        self.assertEqual(walk, tuple(raised(walk[0], lift) for lift in (0, 0, 4, 0)))

    # Equivalence Class: a new animal that walks toward the viewer — the picture of its first idle frame
    def test_walk_toward_the_viewer_is_the_first_idle_frame(self):
        for name in NEW_STYLE:
            with self.subTest(name=name):
                self.assertEqual(TURNING_CAST[name].walk[0][0], TURNING_CAST[name].idle[0])

    # Equivalence Class: a new animal that walks to the right — its side drawing as it is drawn, seen from 25 degrees above
    def test_walk_to_the_right_is_the_side_drawing_from_above(self):
        for name in NEW_STYLE:
            walk = CAST[name].walk
            for number, frame in enumerate(walk):
                with self.subTest(name=name, number=number):
                    expected = picture(
                        solid_of(frame, False, THIN.get(name)), pivot(walk), Shot(AS_DRAWN, PITCH, SIDE, AXIS, GROUND)
                    ).frame
                    self.assertEqual(TURNING_CAST[name].walk[4][number], expected)

    # Equivalence Class: a new animal that rests — the front drawing of each idle frame toward the viewer, seen from 25 degrees above
    def test_idle_of_a_new_animal_is_its_front_drawing_toward_the_viewer(self):
        for name in NEW_STYLE:
            idle = CAST[name].idle
            for number, frame in enumerate(idle):
                with self.subTest(name=name, number=number):
                    expected = picture(
                        solid_of(frame, True, THIN.get(name)), pivot(idle), Shot(AS_DRAWN, PITCH, SIDE, AXIS, GROUND)
                    ).frame
                    self.assertEqual(TURNING_CAST[name].idle[number], expected)

    # Equivalence Class: a new animal that walks away — the front drawing of its first idle frame after a half turn, so that its back shows
    def test_walk_away_is_the_front_drawing_from_behind(self):
        for name in NEW_STYLE:
            with self.subTest(name=name):
                idle = CAST[name].idle
                expected = picture(
                    solid_of(idle[0], True, THIN.get(name)), pivot(idle), Shot(HALF_TURN, PITCH, SIDE, AXIS, GROUND)
                ).frame
                self.assertEqual(TURNING_CAST[name].walk[8][0], expected)

    # Equivalence Class: a copied animal that walks — the side drawing of each walk frame as it is drawn, seen from 25 degrees above
    def test_walk_of_a_copied_animal_is_its_side_drawing(self):
        for name in COPIED:
            walk = CAST[name].walk
            for number, frame in enumerate(walk):
                with self.subTest(name=name, number=number):
                    expected = picture(
                        solid_of(frame, False, THIN.get(name)), pivot(walk), Shot(AS_DRAWN, PITCH, SIDE, AXIS, GROUND)
                    ).frame
                    self.assertEqual(TURNING_CAST[name].walk[0][number], expected)

    # Equivalence Class: a copied animal that rests — the side drawing of each idle frame as it is drawn, seen from 25 degrees above
    def test_idle_of_a_copied_animal_is_its_side_drawing(self):
        for name in COPIED:
            idle = CAST[name].idle
            for number, frame in enumerate(idle):
                with self.subTest(name=name, number=number):
                    expected = picture(
                        solid_of(frame, False, THIN.get(name)), pivot(idle), Shot(AS_DRAWN, PITCH, SIDE, AXIS, GROUND)
                    ).frame
                    self.assertEqual(TURNING_CAST[name].idle[number], expected)

    # Equivalence Class: an animal that stops after it walks to the right — its idle starts at most MAX_SHIFT pixels aside of its walk, as the flat animal does
    def test_idle_starts_where_the_walk_to_the_right_stops(self):
        for name, turning in TURNING_CAST.items():
            with self.subTest(name=name):
                to_the_right = turning.walk[4 if name in NEW_STYLE else 0]
                self.assertLessEqual(abs(centroid_x(to_the_right[0]) - centroid_x(turning.idle[0])), MAX_SHIFT)

    # Equivalence Class: a new animal that turns one direction at a time, as a program shows it when it starts or stops a walk — each step moves it at most MAX_SHIFT pixels aside
    def test_each_step_of_a_turn_keeps_the_animal_in_place(self):
        for name in NEW_STYLE:
            walk = TURNING_CAST[name].walk
            for direction in range(DIRECTIONS - 1):
                with self.subTest(name=name, direction=direction):
                    step = abs(centroid_x(walk[direction][0]) - centroid_x(walk[direction + 1][0]))
                    self.assertLessEqual(step, MAX_SHIFT)

    # Equivalence Class: every different frame of every animal, as it is drawn, from eye level — the flat frame again, pixel for pixel
    def test_level_view_is_the_flat_frame(self):
        for name in CAST:
            for number, (frames, frame, faces_viewer) in enumerate(drawings(name)):
                with self.subTest(name=name, number=number):
                    solid = solid_of(frame, faces_viewer, THIN.get(name))
                    level = picture(solid, pivot(frames), Shot(AS_DRAWN, LEVEL, SIDE, AXIS, GROUND)).frame
                    self.assertEqual(level, placed(frame, pivot(frames)))

    # Equivalence Class: every different side drawing, after a half turn, from eye level — the flat frame mirrored
    def test_half_turn_of_a_side_drawing_is_the_mirrored_flat_frame(self):
        for name in CAST:
            for number, (frames, frame, faces_viewer) in enumerate(drawings(name)):
                if faces_viewer:
                    continue
                with self.subTest(name=name, number=number):
                    solid = solid_of(frame, False, THIN.get(name))
                    level = picture(solid, pivot(frames), Shot(HALF_TURN, LEVEL, SIDE, AXIS, GROUND)).frame
                    self.assertEqual(level, placed(frame, pivot(frames), mirrored=True))

    # Equivalence Class: the frames of an animal with depth — no color that its flat frames do not have
    def test_frames_use_only_the_colors_of_the_flat_frames(self):
        for name, turning in TURNING_CAST.items():
            with self.subTest(name=name):
                flat = colors_of(CAST[name].walk + CAST[name].idle)
                self.assertLessEqual(colors_of(every_frame(turning)), flat)

    # Equivalence Class: every animal with depth — a cell side, a count of walk cells and a count of colors that the shader generator of the dotfiles reads
    def test_frames_fit_the_generator(self):
        self.assertEqual(SIDE % 8, 0)
        self.assertLessEqual(SIDE, 96)
        for name, turning in TURNING_CAST.items():
            with self.subTest(name=name):
                self.assertLessEqual(len(turning.walk), 16)
                self.assertLessEqual(len(turning.walk) * len(turning.walk[0]), 64)
                self.assertLessEqual(len(colors_of(every_frame(turning))), 15)

    # Equivalence Class: the butterfly, whose wings are thin — one voxel deep, so its picture differs from the picture of a butterfly with the depth of its shape
    def test_butterfly_is_one_voxel_thick(self):
        walk = CAST["butterfly"].walk
        thin = solid_of(walk[0], False, THIN["butterfly"])
        shot = Shot(AS_DRAWN, PITCH, SIDE, AXIS, GROUND)

        self.assertEqual({column.layers for column in thin.values()}, {0})
        self.assertEqual(TURNING_CAST["butterfly"].walk[0][0], picture(thin, pivot(walk), shot).frame)
        self.assertNotEqual(
            TURNING_CAST["butterfly"].walk[0][0], picture(solid_of(walk[0], False), pivot(walk), shot).frame
        )

    # Equivalence Class: an animal that does not fit its cell — an error that names the animal and the pixel
    def test_animal_that_does_not_fit_names_itself(self):
        with mock.patch("turning.SIDE", 24):
            with self.assertRaisesRegex(ValueError, r"^lion: pixel \(-?\d+, -?\d+\) is outside the 24x24 canvas$"):
                turning_of("lion", CAST["lion"])


class ShadedCastTest(unittest.TestCase):
    # Equivalence Class: the animals with shadows — every animal of the cast, in its order, with the walks and the frames of its frames with depth, each 40 by 40
    def test_every_animal_has_frames_with_shadows(self):
        self.assertEqual(list(SHADED_CAST), list(CAST))
        for name, shaded in SHADED_CAST.items():
            with self.subTest(name=name):
                turning = TURNING_CAST[name]
                self.assertEqual([len(walk) for walk in shaded.walk], [len(walk) for walk in turning.walk])
                self.assertEqual(len(shaded.idle), len(turning.idle))
                for frame in every_frame(shaded):
                    self.assertEqual([len(row) for row in frame], [SIDE] * SIDE)

    # Equivalence Class: each pixel of a frame with shadows — the pixel of the frame with depth, its fill in shade, or the shadow where that frame is empty; an animal that walks has all three, and a flyer has no shadow
    def test_frames_with_shadows_are_the_frames_with_a_shade_and_a_shadow(self):
        for name in CAST:
            with self.subTest(name=name):
                kinds = set()
                for frame, shaded in zip(every_frame(TURNING_CAST[name]), every_frame(SHADED_CAST[name])):
                    for row, shaded_row in zip(frame, shaded):
                        for color, shown in zip(row, shaded_row):
                            if shown == color:
                                kinds.add("as with depth")
                            elif color not in (None, OUTLINE) and shown == in_shade(color):
                                kinds.add("in shade")
                            elif color is None and shown == SHADOW:
                                kinds.add("shadow")
                            else:
                                self.fail(f"{name}: {color} with depth is {shown} with shadows")
                expected = {"as with depth", "in shade"} | (set() if CAST[name].flies else {"shadow"})
                self.assertEqual(kinds, expected)

    # Equivalence Class: the frames of one walk or of the idle — the shadow stays still: each frame shows the shadow of the others where it does not cover it
    def test_shadow_stays_still_in_a_walk(self):
        for name, shaded in SHADED_CAST.items():
            turning = TURNING_CAST[name]
            for label, frames, shaded_frames in (
                *((f"walk {number}", walk, shaded_walk) for number, (walk, shaded_walk) in enumerate(zip(turning.walk, shaded.walk))),
                ("idle", turning.idle, shaded.idle),
            ):
                with self.subTest(name=name, frames=label):
                    shadows = [shadow_of(frame, shaded_frame) for frame, shaded_frame in zip(frames, shaded_frames)]
                    everywhere = set().union(*shadows)
                    for frame, shadow in zip(frames, shadows):
                        self.assertLessEqual(everywhere - shadow, opaque(frame))

    def test_shadow_of_a_front_walk_is_the_ground_shadow_of_its_picture_where_the_animal_leaves_it_bare(self):
        for name in NEW_STYLE:
            character = CAST[name]
            front = solid_of(character.idle[0], True, THIN.get(name))
            spots = frozenset() if character.flies else ground_shadow([front])
            for direction in range(DIRECTIONS):
                if direction in FROM_THE_SIDE:
                    continue
                with self.subTest(name=name, direction=direction):
                    shot = Shot(turn_of(direction, True), PITCH, SIDE, AXIS, GROUND)
                    ground = picture({}, pivot(character.idle), shot, spots).shadow
                    walk, shaded_walk = TURNING_CAST[name].walk[direction], SHADED_CAST[name].walk[direction]
                    for frame, shaded_frame in zip(walk, shaded_walk):
                        self.assertEqual(shadow_of(frame, shaded_frame), ground - opaque(frame))

    def test_shade_of_a_front_walk_rises_with_the_animal(self):
        for name in NEW_STYLE:
            for direction in range(DIRECTIONS):
                if direction in FROM_THE_SIDE:
                    continue
                with self.subTest(name=name, direction=direction):
                    walk, shaded_walk = TURNING_CAST[name].walk[direction], SHADED_CAST[name].walk[direction]
                    bodies = [body_of(frame, shaded) for frame, shaded in zip(walk, shaded_walk)]
                    self.assertEqual(bodies, [raised(bodies[0], lift) for lift in front_lifts(name)])

    # Equivalence Class: the frames with shadows next to the frames with depth — at most 15 pairs of a color with depth and a color with shadows, which the shader generator of the dotfiles holds as one color each
    def test_frames_with_shadows_fit_the_generator(self):
        for name, shaded in SHADED_CAST.items():
            with self.subTest(name=name):
                pairs = {
                    pair
                    for frame, shaded_frame in zip(every_frame(TURNING_CAST[name]), every_frame(shaded))
                    for row, shaded_row in zip(frame, shaded_frame)
                    for pair in zip(row, shaded_row)
                    if pair != (None, None)
                }
                self.assertLessEqual(len(pairs), 15)

    # Equivalence Class: the color of a fill in shade — the shade laid over it: white gets darker and bluer, and orange darker, with a little more blue
    def test_color_in_shade_is_darker_and_bluer(self):
        self.assertEqual(in_shade(WHITE), (199, 207, 224))
        self.assertEqual(in_shade(ORANGE), (187, 94, 48))


class MirrorTest(unittest.TestCase):
    # Equivalence Class: each frame with shadows, mirrored as a display mirrors it for a walk to the left — the shade and the shadow of its drawing mirrored and turned the other way, because the light comes from no side
    def test_mirrored_frame_has_the_light_of_the_mirrored_drawing(self):
        checked = 0
        for name, character in CAST.items():
            thickest = THIN.get(name)
            views = []
            if name in NEW_STYLE:
                for direction in range(DIRECTIONS):
                    if direction in FROM_THE_SIDE:
                        views += [(character.walk, character.walk, frame, False, direction, 0, ("walk", direction, number)) for number, frame in enumerate(character.walk)]
                    else:
                        views += [(character.idle, character.idle[:1], character.idle[0], True, direction, lift, ("walk", direction, number)) for number, lift in enumerate(front_lifts(name))]
                views += [(character.idle, character.idle, frame, True, 0, 0, ("idle", number)) for number, frame in enumerate(character.idle)]
            else:
                views += [(character.walk, character.walk, frame, False, None, 0, ("walk", 0, number)) for number, frame in enumerate(character.walk)]
                views += [(character.idle, character.idle, frame, False, None, 0, ("idle", number)) for number, frame in enumerate(character.idle)]
            # The mirrored solids of a drawing, and the spots of the shadow around some of its frames
            mirrors = {}
            for frames, faces_viewer in ((character.walk, False), (character.idle, name in NEW_STYLE)):
                mirrors[frames] = {frame: solid_of(mirrored(frame), faces_viewer, thickest) for frame in frames}
            spots = {
                (frames, under): frozenset() if character.flies else ground_shadow([mirrors[frames][frame] for frame in under])
                for frames, under in {view[:2] for view in views}
            }
            done = set()
            for frames, under, frame, faces_viewer, direction, lift, place in views:
                if (under, frame, faces_viewer, direction, lift) in done:
                    continue
                done.add((under, frame, faces_viewer, direction, lift))
                with self.subTest(name=name, place=place):
                    turning, shaded = TURNING_CAST[name], SHADED_CAST[name]
                    if place[0] == "walk":
                        flat, lit = turning.walk[place[1]][place[2]], shaded.walk[place[1]][place[2]]
                    else:
                        flat, lit = turning.idle[place[1]], shaded.idle[place[1]]
                    sine, cosine = AS_DRAWN if direction is None else turn_of(direction, faces_viewer)
                    flipped = picture(
                        mirrors[frames][frame],
                        CANVAS - pivot(frames),
                        Shot((-sine, cosine), PITCH, SIDE, AXIS, GROUND),
                        spots[frames, under],
                        lift,
                    )
                    shade = {(x, y) for x, y in opaque(flat) if lit[y][x] != flat[y][x]}

                    self.assertEqual({(2 * AXIS - 1 - x, y) for x, y in shade}, flipped.shade)
                    self.assertEqual({(2 * AXIS - 1 - x, y) for x, y in shadow_of(flat, lit)}, flipped.shadow)
                    checked += 1
        self.assertGreater(checked, 300)


class StripTest(unittest.TestCase):
    # Equivalence Class: the walk of an animal as a strip — one picture a frame, with the directions side by side from left to right
    def test_strip_puts_the_directions_side_by_side(self):
        walk = TURNING_CAST["lion"].walk

        frames = strip(walk)

        self.assertEqual(len(frames), 4)
        for number, frame in enumerate(frames):
            self.assertEqual([len(row) for row in frame], [SIDE * DIRECTIONS] * SIDE)
            for direction in range(DIRECTIONS):
                cell = tuple(row[direction * SIDE:(direction + 1) * SIDE] for row in frame)
                self.assertEqual(cell, walk[direction][number])


class SourceTest(unittest.TestCase):
    # Equivalence Class: code whose result can differ between two computers or two Pythons — each kind is found
    def test_arithmetic_that_can_differ_is_found(self):
        samples = {
            "y = math.hypot(x, x)": ["math.hypot"],
            "y = math.sin(x)": ["math.sin"],
            "from math import sin": ["from math import"],
            "import math as m": ["import math as"],
            "y = sum(values)": ["sum()"],
            "y = pow(x, 2)": ["pow()"],
            "y = round(x)": ["round()"],
            "y = x ** 0.5": ["a power that is not a whole number"],
            "y = x ** n": ["a power that is not a whole number"],
        }
        for source, expected in samples.items():
            with self.subTest(source=source):
                self.assertEqual(arithmetic_that_can_differ(source), expected)

    # Equivalence Class: the arithmetic that every computer agrees on, next to a comment that names another function — nothing is found
    def test_arithmetic_that_is_the_same_everywhere_is_not_found(self):
        source = "import math\ny = math.floor(math.sqrt(x * x + n ** 2) / 2 - math.inf)  # not math.sin\n"

        self.assertEqual(arithmetic_that_can_differ(source), [])

    # Equivalence Class: the modules that draw the solids and their light — only arithmetic that every computer agrees on, so that the files have the same bytes everywhere
    def test_modules_use_only_arithmetic_that_every_computer_agrees_on(self):
        for module in ("solid.py", "camera.py", "turning.py", "palette.py"):
            with self.subTest(module=module):
                self.assertEqual(arithmetic_that_can_differ((ROOT / module).read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
