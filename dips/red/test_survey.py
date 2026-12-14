"""Boundary and rejection tests independent of any astronomical flux."""

import unittest
import survey


class Sample(unittest.TestCase):
    def setUp(self):
        self.block = [(i * 25_000, 1, 0, 40000, 65000) for i in range(9641)]

    def test_exact(self):
        result = survey.screen(self.block)
        self.assertEqual((result["eligible"], result["tail"]), ([0], 0))
        self.assertEqual(survey.screen(self.block[:-1])["full"], 0)

    def test_interruptions(self):
        for key, item, loose in (
            ("flag1", (0, 1, 1, 40000, 65000), True),
            ("flag_other", (0, 1, 2, 40000, 65000), False),
            ("bin", (0, 0, 0, 40000, 65000), False),
            ("interval", (-1, 1, 0, 40000, 65000), False),
            ("short", (1, 1, 0, 40000, 65000), False),
            ("sky", (0, 1, 0, 30000, 65000), False),
            ("ring", (0, 1, 0, 40000, 55000), False),
        ):
            row = survey.screen([item] + self.block[1:])
            with self.subTest(key=key):
                self.assertFalse(row["eligible"])
                self.assertEqual(row["failed"], {key: 1})
                self.assertEqual(bool(row["allow_flag1"]), loose)

    def test_separate_records(self):
        pair = self.block + [
            (t + 282000000, n, f, s, r) for t, n, f, s, r in self.block
        ]
        result = survey.screen(pair)
        self.assertEqual(result["gaps"], 1)
        self.assertEqual(result["eligible"], [0, 1])

    def test_no_flux(self):
        data = b" 0.025000   BAD     40000    65000   1   0\n" * 2
        cols = {
            1: slice(0, 9),
            7: slice(19, 25),
            8: slice(28, 34),
            14: slice(36, 38),
            15: slice(40, 42),
        }
        meta = dict(size=len(data) // 2, rows=2, offset=0)
        self.assertEqual(
            next(survey.rows(data, meta, cols)), (25000, 1, 0, 40000, 65000)
        )


if __name__ == "__main__":
    unittest.main()
