import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import theme
from scene import Group, Settings, render_scene, scenes_module
from test_scene import CAST, SHADED, TURNING

NAMES = frozenset(CAST)
VALID = '[alpha]\nwalk = ["white_block", "blue_block"]\nfly = ["dot"]\n\n[beta]\nwalk = ["dot"]\n'


class ThemeCase(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.directory / "scenes.js"

    def write(self, text: str) -> Path:
        path = self.directory / "theme.toml"
        path.write_text(text, encoding="utf-8")
        return path


class LoadThemeTest(ThemeCase):
    # Equivalence Class: settings and two groups — the settings as written and the groups in file order
    def test_loads_settings_and_groups_in_file_order(self):
        path = self.write(
            "scale = 2\nopacity = 0.5\ncontrast = 4\nspeed = 10\nsegment = 30\n\n"
            '[beta]\nwalk = ["blue_block"]\n\n[alpha]\nwalk = ["white_block"]\nfly = ["dot"]\n'
        )

        settings, groups = theme.load_theme(path, NAMES)

        self.assertEqual(settings, Settings(scale=2, opacity=0.5, speed=10, segment=30, contrast=4))
        self.assertEqual(groups, (
            Group("beta", walk=("blue_block",), fly=()),
            Group("alpha", walk=("white_block",), fly=("dot",)),
        ))

    # Equivalence Class: no settings — the values of the Ghostty background
    def test_missing_settings_take_the_ghostty_defaults(self):
        settings, _ = theme.load_theme(self.write('[alpha]\nwalk = ["dot"]\n'), NAMES)

        self.assertEqual(settings, Settings(scale=3, opacity=0.6, speed=24, segment=24, contrast=3))

    # Equivalence Class: a name the cast lacks — an error that names the group and the name
    def test_unknown_character_names_the_group(self):
        with self.assertRaisesRegex(theme.ThemeError, "alpha.*pink_block"):
            theme.load_theme(self.write('[alpha]\nwalk = ["white_block", "pink_block"]\n'), NAMES)

    # Equivalence Class: a group name with a space — refused
    def test_group_name_with_a_space_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write('["two words"]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a group name that ends as the name of a 3D scene does — refused, with the ending in the error
    def test_group_name_that_ends_like_a_3d_scene_is_refused(self):
        with self.assertRaisesRegex(theme.ThemeError, r"alpha-3d.*-3d"):
            theme.load_theme(self.write('[alpha-3d]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: the longest group name — 61 characters, so that the name of its 3D scene has the 64 that the app takes
    def test_group_name_leaves_room_for_the_3d_ending(self):
        _, groups = theme.load_theme(self.write(f'[{"a" * 61}]\nwalk = ["dot"]\n'), NAMES)

        self.assertEqual(groups[0].name, "a" * 61)
        with self.assertRaisesRegex(theme.ThemeError, "at most 61"):
            theme.load_theme(self.write(f'[{"a" * 62}]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a group named as a word that /zoo takes as a command, in any case — refused, with the word in the error
    def test_group_named_as_a_command_is_refused(self):
        for name in ("off", "random", "2d", "3d", "3D", "Off"):
            with self.subTest(name=name), self.assertRaisesRegex(theme.ThemeError, rf"\[{name}\].*/zoo"):
                theme.load_theme(self.write(f'[{name}]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a group with no characters — refused
    def test_group_without_characters_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write("[alpha]\n"), NAMES)

    # Equivalence Class: walk as a single string — refused
    def test_walk_that_is_not_a_list_of_names_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write('[alpha]\nwalk = "dot"\n'), NAMES)

    # Equivalence Class: a key other than walk and fly in a group — refused
    def test_unknown_key_in_a_group_is_refused(self):
        with self.assertRaisesRegex(theme.ThemeError, "alpha.*walks"):
            theme.load_theme(self.write('[alpha]\nwalks = ["dot"]\n'), NAMES)

    # Equivalence Class: no group at all — refused
    def test_theme_without_groups_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write("scale = 3\n"), NAMES)

    # Equivalence Class: a top-level key that is no setting — refused
    def test_unknown_setting_is_refused(self):
        with self.assertRaisesRegex(theme.ThemeError, "scales"):
            theme.load_theme(self.write('scales = 3\n[alpha]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a setting of 0 or a word — refused
    def test_setting_that_is_not_a_number_above_zero_is_refused(self):
        for line in ("speed = 0", 'speed = "fast"', "speed = true"):
            with self.subTest(line=line), self.assertRaises(theme.ThemeError):
                theme.load_theme(self.write(f'{line}\n[alpha]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: an opacity above 1 — refused
    def test_opacity_above_one_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write('opacity = 1.5\n[alpha]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a contrast below 1 — refused
    def test_contrast_below_one_is_refused(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write('contrast = 0.5\n[alpha]\nwalk = ["dot"]\n'), NAMES)

    # Equivalence Class: a file that is no TOML — a theme error, not a crash
    def test_broken_file_is_a_theme_error(self):
        with self.assertRaises(theme.ThemeError):
            theme.load_theme(self.write("[alpha\n"), NAMES)


class WriteScenesTest(ThemeCase):
    # Equivalence Class: a valid theme — scenes.js holds the flat scene and the scene with depth of every group, and the two sizes of each come back
    def test_write_scenes_writes_every_group_flat_and_with_depth(self):
        path = self.write(VALID)

        sizes = theme.write_scenes(self.out, CAST, path, TURNING)

        settings, groups = theme.load_theme(path, NAMES)
        flat = {group.name: render_scene(group, CAST, settings) for group in groups}
        solid = {group.name: render_scene(group, CAST, settings, TURNING) for group in groups}
        self.assertNotEqual(solid["alpha"], flat["alpha"])
        self.assertEqual(self.out.read_text(encoding="utf-8"), scenes_module(flat, solid))
        self.assertEqual(sizes, {name: (len(flat[name]), len(solid[name])) for name in flat})

    # Equivalence Class: a cast with depth and shadows — the scene with depth of every group has the shadows, and the flat scene is as before
    def test_scenes_with_depth_get_the_shadows(self):
        path = self.write(VALID)

        sizes = theme.write_scenes(self.out, CAST, path, TURNING, SHADED)

        settings, groups = theme.load_theme(path, NAMES)
        flat = {group.name: render_scene(group, CAST, settings) for group in groups}
        solid = {group.name: render_scene(group, CAST, settings, TURNING, SHADED) for group in groups}
        self.assertNotEqual(solid["alpha"], render_scene(groups[0], CAST, settings, TURNING))
        self.assertEqual(self.out.read_text(encoding="utf-8"), scenes_module(flat, solid))
        self.assertEqual(sizes, {name: (len(flat[name]), len(solid[name])) for name in flat})

    # Equivalence Class: a cast with no depth — the scenes with depth are the flat scenes
    def test_cast_without_depth_gets_flat_scenes_twice(self):
        path = self.write(VALID)

        sizes = theme.write_scenes(self.out, CAST, path)

        settings, groups = theme.load_theme(path, NAMES)
        flat = {group.name: render_scene(group, CAST, settings) for group in groups}
        self.assertEqual(self.out.read_text(encoding="utf-8"), scenes_module(flat, flat))
        self.assertEqual(sizes, {name: (len(svg), len(svg)) for name, svg in flat.items()})

    # Equivalence Class: a scene with depth over the limit, its flat scene under it — an error that names the 3D scene of the group, and the old file stays
    def test_too_long_scene_with_depth_is_refused(self):
        path = self.write(VALID)
        settings, groups = theme.load_theme(path, NAMES)
        flat = len(render_scene(groups[0], CAST, settings))
        solid = len(render_scene(groups[0], CAST, settings, TURNING))
        self.out.write_text("old", encoding="utf-8")
        self.assertLess(flat, solid)

        with mock.patch.object(theme, "MAX_SCENE_CHARACTERS", solid - 1):
            with self.assertRaisesRegex(theme.ThemeError, rf"3D alpha scene has {solid} characters"):
                theme.write_scenes(self.out, CAST, path, TURNING)

        self.assertEqual(self.out.read_text(encoding="utf-8"), "old")

    # Equivalence Class: a scene over the limit — an error with the group and its length, and the old file stays
    def test_too_long_scene_is_refused_and_nothing_is_written(self):
        self.out.write_text("old", encoding="utf-8")

        with mock.patch.object(theme, "MAX_SCENE_CHARACTERS", 1000):
            with self.assertRaisesRegex(theme.ThemeError, r"alpha.*\d{4,} characters"):
                theme.write_scenes(self.out, CAST, self.write(VALID))

        self.assertEqual(self.out.read_text(encoding="utf-8"), "old")
        self.assertEqual(sorted(path.name for path in self.directory.iterdir()), ["scenes.js", "theme.toml"])


class MainTest(ThemeCase):
    # Equivalence Class: a valid theme on the command line — scenes.js written, a size line for each group, exit 0
    def test_main_writes_the_scenes_and_reports_their_sizes(self):
        stdout = io.StringIO()

        with contextlib.redirect_stdout(stdout):
            code = theme.main(["--theme", str(self.write(VALID)), "--out", str(self.out)], cast=CAST)

        self.assertEqual(code, 0)
        self.assertTrue(self.out.exists())
        self.assertRegex(stdout.getvalue(), r"(?m)^alpha: \d+ characters, \d+ in 3D$")
        self.assertRegex(stdout.getvalue(), r"(?m)^beta: \d+ characters, \d+ in 3D$")

    # Equivalence Class: a cast with depth and shadows on the command line — the scenes that write_scenes writes for it
    def test_main_passes_the_depth_and_the_shadows_on(self):
        path = self.write(VALID)
        expected = self.directory / "expected.js"
        theme.write_scenes(expected, CAST, path, TURNING, SHADED)

        with contextlib.redirect_stdout(io.StringIO()):
            code = theme.main(["--theme", str(path), "--out", str(self.out)], cast=CAST, turning=TURNING, shaded=SHADED)

        self.assertEqual(code, 0)
        self.assertEqual(self.out.read_text(encoding="utf-8"), expected.read_text(encoding="utf-8"))

    # Equivalence Class: a theme with a typo — one line on stderr that starts with "theme: ", exit 1, no file
    def test_main_reports_a_bad_theme_and_fails(self):
        stderr = io.StringIO()
        path = self.write('[alpha]\nwalk = ["pink_block"]\n')

        with contextlib.redirect_stderr(stderr):
            code = theme.main(["--theme", str(path), "--out", str(self.out)], cast=CAST)

        self.assertEqual(code, 1)
        self.assertTrue(stderr.getvalue().startswith("theme: "))
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
