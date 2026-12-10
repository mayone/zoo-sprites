import unittest
from pathlib import Path

from characters import CAST

ROOT = Path(__file__).parent


class ReadmeTest(unittest.TestCase):
    # Equivalence Class: the README — it names every animal of the cast as code
    def test_readme_names_every_animal(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for name in CAST:
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", text)

    # Equivalence Class: the license files — MIT for the code and CC0 1.0 for the sprites, and the README points at both
    def test_license_files_are_mit_and_cc0(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertTrue((ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License\n"))
        self.assertIn("CC0 1.0 Universal", (ROOT / "LICENSE-SPRITES").read_text(encoding="utf-8"))
        self.assertIn("`LICENSE`", text)
        self.assertIn("`LICENSE-SPRITES`", text)


if __name__ == "__main__":
    unittest.main()
