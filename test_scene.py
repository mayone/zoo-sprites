import json
import re
import unittest
from dataclasses import dataclass
from xml.etree import ElementTree

from canvas import Color, Frame, blank_frame, frozen, moved, paint, put, spans
from scene import DARK_PAGE, DARK_TEXT, Group, Settings, blend, contrast, render_scene, scenes_module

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


class ScenesModuleTest(unittest.TestCase):
    # Equivalence Class: several scenes — a module whose SCENES holds each scene under its group name
    def test_module_exports_every_scene(self):
        text = scenes_module({"alpha": "<svg/>", "beta": "<svg></svg>"})
        prefix = "export const SCENES = "

        self.assertTrue(text.startswith(prefix))
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(json.loads(text[len(prefix):]), {"alpha": "<svg/>", "beta": "<svg></svg>"})


if __name__ == "__main__":
    unittest.main()
