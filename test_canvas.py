import unittest

from canvas import SIDE, drawn

LEGEND = {".": None, "#": (20, 20, 20), "o": (255, 255, 255)}
BLANK = "." * SIDE


class DrawnTest(unittest.TestCase):
    # Equivalence Class: 32 rows of 32 letters from the legend — a frame with the color of each letter and None for a dot
    def test_letters_become_pixels(self):
        frame = drawn("\n".join(["#o" + "." * (SIDE - 2)] + [BLANK] * (SIDE - 1)), LEGEND)

        self.assertEqual(frame[0][:3], ((20, 20, 20), (255, 255, 255), None))
        self.assertEqual([len(row) for row in frame], [SIDE] * SIDE)

    # Equivalence Class: a row of 31 letters — ValueError that names the row
    def test_short_row_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "row 5"):
            drawn("\n".join([BLANK] * 5 + [BLANK[1:]] + [BLANK] * (SIDE - 6)), LEGEND)

    # Equivalence Class: 31 rows — ValueError that names the count
    def test_missing_row_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "31 rows"):
            drawn("\n".join([BLANK] * (SIDE - 1)), LEGEND)

    # Equivalence Class: a letter outside the legend — ValueError that names the letter and its pixel
    def test_unknown_letter_is_rejected(self):
        with self.assertRaisesRegex(ValueError, r"'x'.*\(2, 3\)"):
            drawn("\n".join([BLANK] * 3 + ["..x" + BLANK[3:]] + [BLANK] * (SIDE - 4)), LEGEND)
