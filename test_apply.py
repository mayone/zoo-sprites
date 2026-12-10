import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_plugin import copy_with_fixture_scenes

ROOT = Path(__file__).parent


def files_under(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = self.directory / "repo"
        (self.repo / "plugin").mkdir(parents=True)
        shutil.copy2(ROOT / "apply.sh", self.repo / "apply.sh")
        self.source = copy_with_fixture_scenes(self.repo / "plugin")
        self.home = self.directory / "my home"
        self.home.mkdir()
        self.skills = self.home / ".claude" / "skills"
        self.target = self.skills / "zoo-theme"

    def apply(self, **variables: str) -> subprocess.CompletedProcess:
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CONFIG_DIR"}
        environment.update(HOME=str(self.home), **variables)
        return subprocess.run(
            ["bash", str(self.repo / "apply.sh")], capture_output=True, text=True, env=environment
        )

    # Equivalence Class: a first install — the whole mod in ~/.claude/skills/zoo-theme and a line on what to do next
    def test_installs_into_the_claude_config_of_home(self):
        result = self.apply()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(files_under(self.target), files_under(self.source))
        self.assertIn("Start a new session", result.stdout)

    # Equivalence Class: CLAUDE_CONFIG_DIR set — the mod goes under it and nothing under ~/.claude
    def test_claude_config_dir_wins_over_home(self):
        config = self.directory / "other config"

        result = self.apply(CLAUDE_CONFIG_DIR=str(config))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(files_under(config / "skills" / "zoo-theme"), files_under(self.source))
        self.assertFalse((self.home / ".claude").exists())

    # Equivalence Class: an update over an older copy — a file the new version lacks is gone
    def test_update_drops_files_the_new_version_lacks(self):
        old = self.target / "hooks" / "old.js"
        old.parent.mkdir(parents=True)
        old.write_text("old", encoding="utf-8")

        result = self.apply()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(old.exists())
        self.assertEqual(files_under(self.target), files_under(self.source))

    # Equivalence Class: other plugins in the skills folder — left as they were
    def test_leaves_other_skills_alone(self):
        keep = self.skills / "other" / "keep.txt"
        keep.parent.mkdir(parents=True)
        keep.write_text("keep", encoding="utf-8")

        result = self.apply()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(keep.read_text(encoding="utf-8"), "keep")

    # Equivalence Class: no scenes.js yet — exit 1, a line on running theme.py, and the installed copy untouched
    def test_refuses_without_scenes_and_keeps_the_installed_copy(self):
        (self.source / "hooks" / "scenes.js").unlink()
        marker = self.target / "marker.txt"
        marker.parent.mkdir(parents=True)
        marker.write_text("installed", encoding="utf-8")

        result = self.apply()

        self.assertEqual(result.returncode, 1)
        self.assertIn("python3 -B theme.py", result.stderr)
        self.assertEqual(marker.read_text(encoding="utf-8"), "installed")
        self.assertNotIn("Installed", result.stdout)


class ApplyCmdTest(unittest.TestCase):
    # Equivalence Class: a target file another program holds open — robocopy gives up after two short retries instead of waiting for days
    def test_robocopy_gives_up_on_a_locked_file_after_two_retries(self):
        lines = (ROOT / "apply.cmd").read_text(encoding="utf-8").splitlines()
        robocopy = next(line for line in lines if line.startswith("robocopy "))

        self.assertIn(" /R:2 ", f"{robocopy} ")
        self.assertIn(" /W:2 ", f"{robocopy} ")


if __name__ == "__main__":
    unittest.main()
