import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from theme import main, write_scenes

ROOT = Path(__file__).parent
PLUGIN = ROOT / "plugin" / "zoo-theme"
SCENES = PLUGIN / "hooks" / "scenes.js"


class CommittedThemeTest(unittest.TestCase):
    # Equivalence Class: the file in the repository — scenes.js has the text theme.py writes for the cast and theme.toml
    def test_committed_scenes_are_current(self):
        from characters import CAST
        from turning import SHADED_CAST, TURNING_CAST

        with tempfile.TemporaryDirectory() as directory:
            fresh = Path(directory) / "scenes.js"
            write_scenes(fresh, CAST, ROOT / "theme.toml", TURNING_CAST, SHADED_CAST)

            self.assertEqual(SCENES.read_text(encoding="utf-8"), fresh.read_text(encoding="utf-8"))

    # Equivalence Class: theme.py with an output path and nothing else — the scenes.js of the repository, so the script itself takes the cast with its depth and its shadows
    def test_script_writes_the_committed_scenes(self):
        with tempfile.TemporaryDirectory() as directory:
            fresh = Path(directory) / "scenes.js"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["--out", str(fresh)])

            self.assertEqual(code, 0)
            self.assertEqual(fresh.read_text(encoding="utf-8"), SCENES.read_text(encoding="utf-8"))

    # Equivalence Class: the committed scenes — the mod's own tests pass with them, so the engine accepts every scene
    @unittest.skipUnless(shutil.which("claude"), "the claude CLI is not on PATH")
    def test_committed_scenes_pass_the_mod_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "zoo-theme"
            shutil.copytree(PLUGIN, copy)
            tested = subprocess.run(["claude", "plugin", "test", str(copy)], capture_output=True, text=True)

        self.assertEqual(tested.returncode, 0, tested.stdout + tested.stderr)
        self.assertIn(" 0 fail", tested.stdout)


if __name__ == "__main__":
    unittest.main()
