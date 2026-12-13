import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scene import Group, render_scene, scenes_module
from test_scene import CAST, SETTINGS, SHADED, TURNING

PLUGIN = Path(__file__).parent / "plugin" / "zoo-theme"
FIXTURE_GROUPS = (
    Group("alpha", walk=("white_block", "blue_block"), fly=("dot",)),
    Group("beta", walk=("blue_block",), fly=()),
)


def copy_with_fixture_scenes(directory: Path) -> Path:
    copy = directory / "zoo-theme"
    shutil.copytree(PLUGIN, copy, ignore=shutil.ignore_patterns("scenes.js"))
    scenes = {group.name: render_scene(group, CAST, SETTINGS) for group in FIXTURE_GROUPS}
    solid = {group.name: render_scene(group, CAST, SETTINGS, TURNING, SHADED) for group in FIXTURE_GROUPS}
    (copy / "hooks" / "scenes.js").write_text(scenes_module(scenes, solid), encoding="utf-8")
    return copy


@unittest.skipUnless(shutil.which("claude"), "the claude CLI is not on PATH")
class PluginTest(unittest.TestCase):
    # Equivalence Class: the mod with scenes drawn from the fixture cast — validate and the mod's own tests pass
    def test_mod_passes_validate_and_its_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            copy = copy_with_fixture_scenes(Path(directory))

            validated = subprocess.run(["claude", "plugin", "validate", str(copy)], capture_output=True, text=True)
            tested = subprocess.run(["claude", "plugin", "test", str(copy)], capture_output=True, text=True)

        report = validated.stdout + validated.stderr
        self.assertEqual(validated.returncode, 0, report)
        self.assertNotIn("error TS", report)
        self.assertEqual(tested.returncode, 0, tested.stdout + tested.stderr)
        self.assertIn(" 0 fail", tested.stdout)


if __name__ == "__main__":
    unittest.main()
