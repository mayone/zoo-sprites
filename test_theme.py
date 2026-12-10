import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import theme
from scene import Group, Settings, render_scene, scenes_module
from test_scene import CAST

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
    # Equivalence Class: a valid theme — scenes.js holds the scene of every group, and the sizes come back
    def test_write_scenes_writes_every_group(self):
        path = self.write(VALID)

        sizes = theme.write_scenes(self.out, CAST, path)

        settings, groups = theme.load_theme(path, NAMES)
        expected = {group.name: render_scene(group, CAST, settings) for group in groups}
        self.assertEqual(self.out.read_text(encoding="utf-8"), scenes_module(expected))
        self.assertEqual(sizes, {name: len(svg) for name, svg in expected.items()})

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
        self.assertRegex(stdout.getvalue(), r"(?m)^alpha: \d+ characters$")
        self.assertRegex(stdout.getvalue(), r"(?m)^beta: \d+ characters$")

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
