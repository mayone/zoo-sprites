import re
import unittest
from pathlib import Path

from characters import CAST

ROOT = Path(__file__).parent
TABLE_ROW = re.compile(r"^\| `([a-z_]+)` \|", re.MULTILINE)


class ReadmeTest(unittest.TestCase):
    # Equivalence Class: the table of animals in the README — one row for each animal of the cast, in the order of the cast
    def test_readme_table_lists_the_cast_in_order(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        table = text.split("## Animals\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(TABLE_ROW.findall(table), list(CAST))

    # Equivalence Class: the README — it names the list that an animal that hops goes into
    def test_readme_names_the_list_of_hoppers(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("`HOPPERS`", text)

    # Equivalence Class: the README — it gives the address of a sprite file at a commit, for a program that downloads it
    def test_readme_gives_the_address_of_a_sprite_file(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for kind in ("walk", "idle"):
            with self.subTest(kind=kind):
                self.assertIn(
                    f"https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites/<name>/{kind}.gif", text
                )

    # Equivalence Class: the README — it names the script of the dotfiles that pins a commit of this repository
    def test_readme_names_the_script_that_pins_a_commit(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("`ghostty/zoo_shader.py`", text)

    # Equivalence Class: the license files — MIT for the code and CC0 1.0 for the sprites, and the README points at both
    def test_license_files_are_mit_and_cc0(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertTrue((ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License\n"))
        self.assertIn("CC0 1.0 Universal", (ROOT / "LICENSE-SPRITES").read_text(encoding="utf-8"))
        self.assertIn("`LICENSE`", text)
        self.assertIn("`LICENSE-SPRITES`", text)

    # Equivalence Class: the README — it gives the address of a 3D sprite file at a commit, for a program that downloads it
    def test_readme_gives_the_address_of_a_3d_sprite_file(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for kind in ("walk", "idle"):
            with self.subTest(kind=kind):
                self.assertIn(
                    f"https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d/<name>/{kind}.gif", text
                )

    # Equivalence Class: the README — it shows the picture of the animals with depth
    def test_readme_shows_the_3d_preview(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(preview3d.png)", text)

    # Equivalence Class: the README — it names the three modules that make the 3D sprites
    def test_readme_names_the_modules_of_the_3d_sprites(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for module in ("`solid.py`", "`camera.py`", "`turning.py`"):
            with self.subTest(module=module):
                self.assertIn(module, text)

    # Equivalence Class: the license section of the README — the 3D sprites and their preview are in the public domain too
    def test_license_covers_the_3d_sprites(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        license_section = text.split("## License\n", 1)[1]
        self.assertIn("`sprites3d/`", license_section)
        self.assertIn("`preview3d.png`", license_section)

    # Equivalence Class: the README — it shows the picture of the animals with shadows, and gives the address of a file with shadows at a commit
    def test_readme_shows_the_sprites_with_shadows(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(preview3d-shaded.png)", text)
        for kind in ("walk", "idle"):
            with self.subTest(kind=kind):
                self.assertIn(
                    f"https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d-shaded/<name>/{kind}.gif",
                    text,
                )

    # Equivalence Class: the license section of the README — the sprites with shadows and their preview are in the public domain too
    def test_license_covers_the_sprites_with_shadows(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        license_section = text.split("## License\n", 1)[1]
        self.assertIn("`sprites3d-shaded/`", license_section)
        self.assertIn("`preview3d-shaded.png`", license_section)


if __name__ == "__main__":
    unittest.main()
