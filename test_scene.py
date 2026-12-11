import itertools
import json
import math
import random
import re
import subprocess
import sys
import unittest
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from canvas import Color, Frame, blank_frame, frozen, moved, paint, put, spans
from scene import (
    DARK_PAGE, DARK_TEXT, Group, Settings, blend, contrast, direction_toward, layers, outline, render_scene,
    scenes_module,
)

OUTLINE = (20, 20, 20)
WHITE = (255, 255, 255)
BLUE = (0, 95, 170)
YELLOW = (250, 205, 35)
SVG = "{http://www.w3.org/2000/svg}"
BLOCK = spans({row: (10, 21) for row in range(12, 28)})
EYES = frozenset({(13, 16), (18, 16)})
DOT = spans({13: (15, 17), 14: (14, 18), 15: (14, 18), 16: (14, 18), 17: (15, 17)})


@dataclass(frozen=True)
class FixtureSprite:
    walk: tuple[Frame, ...]
    idle: tuple[Frame, ...]


def block(body: Color, lift: int = 0, eyes: bool = True) -> Frame:
    grid = blank_frame()
    paint(grid, [(moved(BLOCK, 0, -lift), body)], OUTLINE)
    if eyes:
        put(grid, moved(EYES, 0, -lift), OUTLINE)
    return frozen(grid)


def block_sprite(body: Color) -> FixtureSprite:
    stand = block(body)
    return FixtureSprite(walk=(stand, block(body, lift=1)), idle=(stand, block(body, eyes=False)))


def dot(lift: int) -> Frame:
    grid = blank_frame()
    paint(grid, [(moved(DOT, 0, -lift), YELLOW)], OUTLINE)
    return frozen(grid)


DOT_FRAMES = (dot(0), dot(1))
CAST = {
    "white_block": block_sprite(WHITE),
    "blue_block": block_sprite(BLUE),
    "dot": FixtureSprite(walk=DOT_FRAMES, idle=DOT_FRAMES),
}
SETTINGS = Settings(scale=3, opacity=0.6, speed=24, segment=24, contrast=3)
GROUP = Group("alpha", walk=("white_block", "blue_block"), fly=("dot",))


@dataclass(frozen=True)
class FixtureTurning:
    walk: tuple[tuple[Frame, ...], ...]
    idle: tuple[Frame, ...]


def pointer(body: Color, direction: int, lift: int = 0) -> Frame:
    grid = blank_frame()
    paint(grid, [(moved(BLOCK, 0, -lift), body)], OUTLINE)
    put(grid, [(11 + direction, 14 - lift)], OUTLINE)
    return frozen(grid)


def turning_block(body: Color) -> FixtureTurning:
    return FixtureTurning(
        walk=tuple((pointer(body, direction), pointer(body, direction, lift=1)) for direction in range(9)),
        idle=(block(body), block(body, eyes=False)),
    )


TURNING = {"white_block": turning_block(WHITE), "blue_block": turning_block(BLUE)}
ONE_VIEW = FixtureTurning(walk=(DOT_FRAMES,), idle=DOT_FRAMES)


def keyframes(svg: str, name: str) -> list[tuple[str, str]]:
    body = re.search(rf"@keyframes k-{name}\{{(.*?\}})\}}", svg).group(1)
    return re.findall(r"([\d.]+%)\{([^}]*)\}", body)


def legs(svg: str, position: int) -> list[tuple[str, str, int]]:
    stops = keyframes(svg, f"s{position}-path")[:-1]
    places = [tuple(float(part) for part in re.findall(r"-?[\d.]+", declaration)) for _, declaration in stops]
    return [
        (stops[leg][0], stops[leg + 1][0], direction_toward(
            places[leg + 1][0] - places[leg][0], places[leg + 1][1] - places[leg][1]
        )[0])
        for leg in range(0, len(stops), 2)
    ]


def filled(path: str) -> set[tuple[int, int]]:
    """The pixels that a path of M, h, v and z paints with the nonzero rule: those around which it winds."""
    edges = []
    start = here = (0, 0)
    for command, value in re.findall(r"([Mhvz])([-\d ]*)", path):
        if command == "M":
            start = here = tuple(int(part) for part in value.split())
        elif command == "h":
            here = (here[0] + int(value), here[1])
        elif command == "v":
            edges.append((here[0], here[1], here[1] + int(value)))
            here = (here[0], here[1] + int(value))
        else:
            assert here[0] == start[0] or here[1] == start[1], f"z draws a slanted edge in {path}"
            if here[0] == start[0]:
                edges.append((here[0], here[1], start[1]))
            here = start
    return {
        (column, row)
        for row in range(min(min(top, bottom) for _, top, bottom in edges), max(max(top, bottom) for _, top, bottom in edges))
        for column in range(max(x for x, _, _ in edges))
        if sum(1 if bottom > top else -1 for x, top, bottom in edges if x > column and min(top, bottom) <= row < max(top, bottom))
    }


def painted_frames(svg: str) -> dict[str, list[list[int]]]:
    frames = {}
    for name, body in re.findall(r'<g id="([^"]+)">(.*?)</g>', svg):
        grid = [[0] * 32 for _ in range(32)]
        for color, path in re.findall(r'<path class="c(\d+)" d="([^"]*)"/>', body):
            for x, y in filled(path):
                grid[y][x] = int(color)
        frames[name] = grid
    return frames


def first_path(svg: str, name: str) -> set[tuple[int, int]]:
    body = re.search(rf'<g id="{name}">(.*?)</g>', svg).group(1)
    return filled(re.search(r'<path class="c\d+" d="([^"]*)"/>', body).group(1))


def dark_block(svg: str) -> str:
    return re.search(r"@media \(prefers-color-scheme:dark\)\{(.*?\})\}", svg).group(1)


class RenderSceneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svg = render_scene(GROUP, CAST, SETTINGS)

    # Equivalence Class: any group — one well-formed SVG with the fixed view box that fills any window
    def test_scene_is_one_svg_that_fills_the_window(self):
        self.assertTrue(self.svg.startswith(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice"'
        ))
        self.assertTrue(self.svg.endswith("</svg>"))
        ElementTree.fromstring(self.svg)

    # Equivalence Class: the same group, cast and settings twice — the same text
    def test_same_input_gives_the_same_scene(self):
        self.assertEqual(render_scene(GROUP, CAST, SETTINGS), self.svg)

    # Equivalence Class: any scene — vector only, with local links and nothing embedded or fetched
    def test_scene_embeds_nothing(self):
        self.assertEqual(set(re.findall(r'href="(.)', self.svg)), {"#"})
        for word in ("data:", "<image", "url(", "@import", "<script"):
            with self.subTest(word=word):
                self.assertNotIn(word, self.svg)

    # Equivalence Class: every id in a scene — holds a hyphen, so the desktop app keeps it
    def test_every_id_has_a_hyphen(self):
        names = re.findall(r' id="([^"]+)"', self.svg)
        self.assertTrue(names)
        self.assertTrue(all("-" in name for name in names), names)

    # Equivalence Class: two sprites with the same pixels in other colors — the pixels are stored once
    def test_recolored_sprites_share_their_pixels(self):
        self.assertEqual(self.svg.count("<g id="), 5)

    # Equivalence Class: the markup with its animation taken out — each sprite shows its first idle frame alone
    def test_still_markup_shows_the_first_idle_frame(self):
        groups = list(ElementTree.fromstring(self.svg).iter(f"{SVG}g"))
        walks = [g for g in groups if g.get("class", "").endswith("-walk")]
        rests = [g for g in groups if g.get("class", "").endswith("-rest")]

        self.assertEqual(len(rests), 3)
        self.assertEqual(len(walks), 3)
        self.assertEqual({g.get("opacity") for g in walks}, {"0"})
        for rest in rests:
            uses = rest.findall(f"{SVG}use")
            self.assertIsNone(uses[0].get("visibility"))
            self.assertEqual({use.get("visibility") for use in uses[1:]}, {"hidden"})

    # Equivalence Class: a sprite in the fly list — it hovers, and a walker does not
    def test_only_flyers_hover(self):
        self.assertEqual(self.svg.count('<g class="hover">'), len(GROUP.fly))

    # Equivalence Class: dark mode — every sprite color keeps the text at the contrast floor over the dark page
    def test_dark_colors_keep_the_text_readable(self):
        colors = re.findall(r"--c\d+:#([0-9a-f]{6})", dark_block(self.svg))

        self.assertTrue(colors)
        for code in colors:
            color = tuple(int(code[i:i + 2], 16) for i in (0, 2, 4))
            with self.subTest(color=code):
                self.assertGreaterEqual(contrast(DARK_TEXT, blend(DARK_PAGE, color, 0.6)), 3 - 0.01)

    # Equivalence Class: a white body — white in light mode, darker in dark mode
    def test_bright_colors_get_darker_in_dark_mode(self):
        light = self.svg[:self.svg.index("@media")]

        self.assertIn("--c2:#ffffff", light)
        self.assertNotIn("--c2:#ffffff", dark_block(self.svg))

    # Equivalence Class: every sprite path — it ends where it starts, so the loop has no jump
    def test_paths_end_where_they_start(self):
        paths = re.findall(r"@keyframes k-s\d+-path\{(.*?)\}\}", self.svg)

        self.assertEqual(len(paths), 3)
        for path in paths:
            places = re.findall(r"translate\(([^)]*)\)", path)
            self.assertEqual(places[0], places[-1])


class TurningSceneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svg = render_scene(GROUP, CAST, SETTINGS, TURNING)
        cls.tree = ElementTree.fromstring(cls.svg)

    def groups(self, ending: str) -> list:
        return [g for g in self.tree.iter(f"{SVG}g") if re.search(ending, g.get("class", ""))]

    # Equivalence Class: no sprite with depth — the scene that the same call without the argument gives
    def test_scene_without_depth_is_the_flat_scene(self):
        self.assertEqual(render_scene(GROUP, CAST, SETTINGS, {}), render_scene(GROUP, CAST, SETTINGS))
        self.assertNotEqual(self.svg, render_scene(GROUP, CAST, SETTINGS))

    # Equivalence Class: a sprite with depth on each leg of its path — the walk of the direction of that leg shows from its start to its arrival, and no other walk
    def test_each_leg_shows_the_walk_of_its_direction(self):
        for position in (0, 1):
            shown = {
                int(g.get("class").rsplit("-d", 1)[1]): dict(keyframes(self.svg, g.get("class")))
                for g in self.groups(rf"^s{position}-d\d$")
            }
            for begins, arrives, direction in legs(self.svg, position):
                with self.subTest(sprite=position, begins=begins):
                    self.assertEqual(shown[direction].get(begins), "opacity:1")
                    self.assertEqual(shown[direction].get(arrives), "opacity:0")
                    for other, track in shown.items():
                        if other != direction:
                            self.assertNotEqual(track.get(begins), "opacity:1")

    # Equivalence Class: the directions that a sprite with depth gets — those of its legs and no other
    def test_sprite_holds_only_the_directions_of_its_legs(self):
        for position in (0, 1):
            with self.subTest(sprite=position):
                held = {int(g.get("class").rsplit("-d", 1)[1]) for g in self.groups(rf"^s{position}-d\d$")}

                self.assertEqual(held, {direction for _, _, direction in legs(self.svg, position)})

    # Equivalence Class: the markup with its animation taken out — a sprite with depth shows its first idle frame alone, and none of its walks
    def test_still_markup_shows_the_first_idle_frame(self):
        walks = self.groups(r"^s\d-d\d$")
        rests = self.groups(r"-rest$")

        self.assertTrue(walks)
        self.assertEqual({g.get("opacity") for g in walks}, {"0"})
        self.assertEqual(len(rests), 3)
        for rest in rests:
            uses = rest.findall(f"{SVG}use")
            self.assertIsNone(uses[0].get("visibility"))
            self.assertEqual({use.get("visibility") for use in uses[1:]}, {"hidden"})

    # Equivalence Class: a walk group of a sprite with depth — the frames of that direction, the first one visible in the still markup
    def test_walk_group_cycles_the_frames_of_its_direction(self):
        for group in self.groups(r"^s0-d\d$"):
            uses = group.findall(f"{SVG}use")

            self.assertEqual(len(uses), 2)
            self.assertIsNone(uses[0].get("visibility"))
            self.assertEqual(uses[1].get("visibility"), "hidden")
            self.assertEqual(len({use.get("href") for use in uses}), 2)

    # Equivalence Class: the stored frames — those of the directions in use and of the idle, once for the two blocks that share a shape, next to the flat frames of the dot
    def test_only_the_frames_in_use_are_stored(self):
        directions = {direction for position in (0, 1) for _, _, direction in legs(self.svg, position)}
        stored = re.findall(r'<g id="([^"]+)">', self.svg)

        self.assertEqual(len(stored), len(set(stored)))
        self.assertEqual(len(stored), 2 * len(directions) + 2 + 2)
        self.assertEqual({href[1:] for href in re.findall(r'href="([^"]+)"', self.svg)}, set(stored))

    # Equivalence Class: the stored frames of a sprite with depth — painted path after path, they are the frames of its walks and of its idle, in the colors of its palette
    def test_stored_frames_paint_the_pixels_of_the_sprite(self):
        sprite = TURNING["white_block"]
        numbers = {OUTLINE: 1, WHITE: 2}
        expected = {
            tuple(tuple(numbers.get(pixel, 0) for pixel in row) for row in frame)
            for frame in [frame for walk in sprite.walk for frame in walk] + list(sprite.idle)
        }
        stored = {
            tuple(tuple(row) for row in grid)
            for name, grid in painted_frames(self.svg).items()
            if name.startswith("x-white-block-")
        }

        self.assertTrue(stored)
        self.assertLessEqual(stored, expected)

    # Equivalence Class: the first path of a stored frame with depth — the whole shape, so that the paths after it need fewer corners
    def test_stored_frame_with_depth_starts_with_its_whole_shape(self):
        for name, grid in painted_frames(self.svg).items():
            if name.startswith("x-white-block-"):
                with self.subTest(frame=name):
                    opaque = {(x, y) for y, row in enumerate(grid) for x, value in enumerate(row) if value}

                    self.assertEqual(first_path(self.svg, name), opaque)

    # Equivalence Class: the frame cycle of the walks — one set of keyframes for each place in the cycle, shared by every direction
    def test_directions_share_the_keyframes_of_the_walk_cycle(self):
        cycles = set(re.findall(r"@keyframes (k-x-white-block-[a-z0-9]+)\{", self.svg))
        walking = {name for name in cycles if not re.fullmatch(r"k-x-white-block-i\d+", name)}

        self.assertEqual(len(walking), 2)

    # Equivalence Class: a sprite without depth next to sprites with depth — one walk group and one rest group, as in the flat scene
    def test_flat_sprite_keeps_its_one_walk(self):
        self.assertEqual(len(self.groups(r"^s2-walk$")), 1)
        self.assertEqual(self.groups(r"^s2-d\d$"), [])
        self.assertEqual(self.groups(r"^s[01]-walk$"), [])

    # Equivalence Class: a sprite with depth and one view, as a copied animal — one walk group that the mirror turns, as for a flat sprite, and its frames in layers
    def test_sprite_with_one_view_turns_by_the_mirror(self):
        svg = render_scene(GROUP, CAST, SETTINGS, {**TURNING, "dot": ONE_VIEW})
        classes = [g.get("class", "") for g in ElementTree.fromstring(svg).iter(f"{SVG}g")]
        numbers = {OUTLINE: 1, YELLOW: 2}
        expected = {tuple(tuple(numbers.get(pixel, 0) for pixel in row) for row in frame) for frame in DOT_FRAMES}
        frames = {name: grid for name, grid in painted_frames(svg).items() if name.startswith("x-dot-")}

        self.assertIn("s2-walk", classes)
        self.assertEqual([name for name in classes if re.fullmatch(r"s2-d\d", name)], [])
        self.assertEqual({tuple(tuple(row) for row in grid) for grid in frames.values()}, expected)
        for name, grid in frames.items():
            with self.subTest(frame=name):
                opaque = {(x, y) for y, row in enumerate(grid) for x, value in enumerate(row) if value}

                self.assertEqual(first_path(svg, name), opaque)

    # Equivalence Class: a scene with depth — well-formed, vector only, and every id with a hyphen
    def test_scene_keeps_the_rules_of_a_flat_scene(self):
        self.assertEqual(set(re.findall(r'href="(.)', self.svg)), {"#"})
        self.assertTrue(all("-" in name for name in re.findall(r' id="([^"]+)"', self.svg)))
        for word in ("data:", "<image", "url(", "@import", "<script"):
            with self.subTest(word=word):
                self.assertNotIn(word, self.svg)


class OutlineTest(unittest.TestCase):
    # Equivalence Class: one pixel — a loop of four edges, the last one drawn by z
    def test_one_pixel_is_one_square(self):
        self.assertEqual(outline({(3, 4)}), "M3 4h1v1h-1z")

    # Equivalence Class: a part with a hole — the hole stays empty
    def test_hole_stays_empty(self):
        ring = {(x, y) for x in range(5) for y in range(5)} - {(2, 2), (2, 3)}

        self.assertEqual(filled(outline(ring)), ring)

    # Equivalence Class: pixels that touch at one corner, alone and inside a part — those pixels, and none of the two beside the corner
    def test_pixels_that_touch_at_a_corner_are_painted_alone(self):
        square = {(x, y) for x in range(4) for y in range(4)}
        for pixels in ({(0, 0), (1, 1)}, {(1, 0), (0, 1)}, square - {(1, 1), (2, 2)}, square - {(2, 1), (1, 2)}):
            with self.subTest(pixels=sorted(pixels)):
                self.assertEqual(filled(outline(pixels)), pixels)

    # Equivalence Class: random shapes with parts, holes and corners that touch — the path paints them pixel for pixel, with one move along each side of a loop
    def test_random_shapes_paint_their_pixels(self):
        dice = random.Random(7)
        for _ in range(200):
            pixels = {(x, y) for x in range(10) for y in range(10) if dice.random() < 0.5}
            path = outline(pixels)
            with self.subTest(pixels=sorted(pixels)):
                self.assertEqual(filled(path), pixels)
                self.assertNotRegex(path, r"h-?\d+h|v-?\d+v")


class LayersTest(unittest.TestCase):
    @staticmethod
    def random_frames(count: int) -> list[tuple[int, ...]]:
        dice = random.Random(11)
        return [
            tuple(dice.choice([0, 0, *range(1, colors + 1)]) for _ in range(64))
            for colors in (dice.randint(1, 4) for _ in range(count))
        ]

    # Equivalence Class: random frames of 1 to 4 colors — the layers, painted in their order, give the frame, and the first one covers all of it
    def test_layers_paint_the_frame(self):
        for frame in self.random_frames(100):
            drawn = layers(frame, 8)
            painted = [0] * 64
            for index, path in drawn:
                for x, y in filled(path):
                    painted[y * 8 + x] = index
            with self.subTest(frame=frame):
                self.assertEqual(tuple(painted), frame)
                self.assertEqual(filled(drawn[0][1]), {(place % 8, place // 8) for place, index in enumerate(frame) if index})

    # Equivalence Class: every other order of the colors of a frame — none gives shorter paths
    def test_no_order_of_the_colors_is_shorter(self):
        for frame in self.random_frames(30):
            shortest = sum(len(path) for _, path in layers(frame, 8))
            for order in itertools.permutations(sorted(set(frame) - {0})):
                length = sum(
                    len(outline((place % 8, place // 8) for place, index in enumerate(frame) if index in order[start:]))
                    for start in range(len(order))
                )
                with self.subTest(frame=frame, order=order):
                    self.assertLessEqual(shortest, length)

    # Equivalence Class: a frame without a pixel — no layer
    def test_empty_frame_has_no_layers(self):
        self.assertEqual(layers((0,) * 4, 2), ())


class DirectionTowardTest(unittest.TestCase):
    # Equivalence Class: a walk along an axis or a diagonal of the picture, to the right — the direction at that angle, not mirrored
    def test_walk_to_the_right_takes_the_direction_at_its_angle(self):
        self.assertEqual(direction_toward(0, 10), (0, False))
        self.assertEqual(direction_toward(10, 10), (2, False))
        self.assertEqual(direction_toward(10, 0), (4, False))
        self.assertEqual(direction_toward(10, -10), (6, False))
        self.assertEqual(direction_toward(0, -10), (8, False))

    # Equivalence Class: a walk to the left — the direction of the same walk to the right, mirrored
    def test_walk_to_the_left_is_mirrored(self):
        self.assertEqual(direction_toward(-10, 10), (2, True))
        self.assertEqual(direction_toward(-10, 0), (4, True))
        self.assertEqual(direction_toward(-0.5, -10), (8, True))

    # Equivalence Class: an angle next to the border between two directions — the nearer direction on each side of 11.25 degrees
    def test_border_between_two_directions_is_halfway(self):
        def at(degrees):
            return direction_toward(math.sin(math.radians(degrees)), math.cos(math.radians(degrees)))

        self.assertEqual([at(degrees)[0] for degrees in (11, 11.5, 33, 34, 168, 169)], [0, 1, 1, 2, 7, 8])

    # Equivalence Class: no walk at all — toward the viewer, not mirrored
    def test_no_walk_faces_the_viewer(self):
        self.assertEqual(direction_toward(0, 0), (0, False))


class ScenesModuleTest(unittest.TestCase):
    # Equivalence Class: flat scenes and scenes with depth — a module whose SCENES and SOLID_SCENES hold each scene under its group name
    def test_module_exports_every_scene(self):
        text = scenes_module({"alpha": "<svg/>", "beta": "<svg></svg>"}, {"alpha": "<svg>3</svg>"})
        flat, solid = text.split("export const SOLID_SCENES = ")
        prefix = "export const SCENES = "

        self.assertTrue(flat.startswith(prefix))
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(json.loads(flat[len(prefix):]), {"alpha": "<svg/>", "beta": "<svg></svg>"})
        self.assertEqual(json.loads(solid), {"alpha": "<svg>3</svg>"})


class ImportTest(unittest.TestCase):
    # Equivalence Class: a Python that cannot load the characters — scene.py and theme.py load all the same, so a test with fixture sprites draws no character
    def test_scene_and_theme_load_without_the_characters(self):
        code = "import sys; sys.modules['characters'] = None; import scene, theme"

        loaded = subprocess.run(
            [sys.executable, "-B", "-c", code], cwd=Path(__file__).parent, capture_output=True, text=True
        )

        self.assertEqual(loaded.returncode, 0, loaded.stderr)


if __name__ == "__main__":
    unittest.main()
