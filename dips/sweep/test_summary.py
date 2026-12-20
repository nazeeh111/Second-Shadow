"""Cross-check instrument summaries and the three response predictions."""

import copy
import json
import unittest

from . import response as r


class Summary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        buf = (r.HERE / "response.json").read_bytes()
        if (
            r.seal(buf)
            != "796a669dad4c969b89b8ca41f174647a8f792e86f2d3039cd34c9c8e15b7f3de"
        ):
            raise ValueError("changed public result")
        cls.row = json.loads(buf)
        r.validate(cls.row)

    def test_sums(self):
        three = self.row["blocks"][r.U102]
        for n, expected in enumerate(
            (705000000, 703468750, 704161000, 41455000, 581783250)
        ):
            a, b = zip(
                *(block["coverage"][n][1] for block in three.values()), strict=True
            )
            self.assertEqual(sum(v[1] for v in a), expected)
            if n == 3:
                self.assertEqual(sum(235000000 - v[1] for v in b), 91547750)

    def test_faults(self):
        for field, bad in [
            ("decision", "EXCLUDE"),
            ("field_credit", True),
            ("profiles_checked", 1199999),
        ]:
            self.assertRaises(ValueError, r.validate, {**self.row, field: bad})
        y = copy.deepcopy(self.row)
        y["predictions"]["two_pole_corrected_gain"] = False
        self.assertRaises(ValueError, r.validate, y)
        y = copy.deepcopy(self.row)
        y["blocks"][r.U102]["22"]["coverage"][1][2][1][1] = 235000001
        self.assertRaises(ValueError, r.validate, y)


if __name__ == "__main__":
    unittest.main()
