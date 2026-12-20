"""Spot and adversarial checks independent of the archived observation."""

import copy
import itertools
import json
import random
import unittest
from types import SimpleNamespace

from . import sharp
from . import shutter as s


class Shutter(unittest.TestCase):
    def test_coverage_holes(self):
        a = [(0, 7), (10, 15), (20, 25)]
        b = [(1, 6), (7, 20), (21, 22)]
        self.assertEqual(
            s.intersection(a, b), [(1, 6), (7, 7), (10, 15), (20, 20), (21, 22)]
        )

    def test_integer_threshold(self):
        rng = random.Random(1125)

        def draw():
            return rng.randrange(-2 * s.P, 2 * s.P)

        candidate = [(draw() * 5, draw() * 46, draw() * 46) for _ in range(800)]
        table = s.selectors(candidate)
        for _ in range(30):
            args = [
                rng.randrange(-400, 800),
                rng.randrange(-400, 1600),
                rng.randrange(-400, 1600),
                s.P * rng.choice([1, 2, 4]),
                13,
            ]
            fast = s.trigger(*args, table)
            self.assertEqual(fast, s.direct(*args, candidate))
            self.assertEqual(fast, sum(2**b - 2**a for a, b in s.runs(fast)))
        self.assertEqual(s.runs((1 << 800) - 1), ((0, 800),))

    def test_subset_shutter(self):
        # For each possible sample location the common, complete cells used
        # in the witness fit strictly inside its accessible phase interval.
        rng = random.Random(112)
        unit = [rng.randint(-100, 80) for _ in range(550)]
        fields = [(u - 1, u + 1) for u in unit]
        lookup = s.accessible(fields)
        for i in range(80, 470):
            a, b, c, d = lookup[i]
            for offset in range(2):
                part = unit[i - 70 + offset : i + 70 + offset]
                self.assertLessEqual(a, min(part))
                self.assertGreaterEqual(b, min(part))
                self.assertGreaterEqual(max(part), -c)
                self.assertGreaterEqual(-d, max(part))

    def test_all_candidates_share_roles(self):
        # Central is disjoint from both flanks across every candidate.
        center = set()
        others = set()
        for k in range(-10, 11):
            center.update(k + j for j in s.CENTER)
            others.update(k + j for j in itertools.chain(s.LEFT, s.RIGHT))
        self.assertTrue(center.isdisjoint(others))
        t = range(0, 241000001, 10000)
        rows = s.observations(SimpleNamespace(t=t, values=[10] * len(t), median=10))
        self.assertEqual(rows[0], (2750000, 50, 460, 460))
        self.assertEqual(rows[-1], (238250000, 50, 460, 460))

    def test_partition(self):
        a = s.LEFT
        self.assertEqual(len(a), 46)
        q = s.veto.LEFT
        base = [[(q, q + 5)], [(q, q + 12)], [(q, q + 22)], [(q, q + 27)]]
        second = [[(q, q + 8)], [(q, q + 16)], [(q, q + 23)], [(q, q + 26)]]
        _, m = s.collect(base, second)
        self.assertEqual(m, (6, 11, 11))
        sharp.check_row([[5, 12, 23, 27], [1, 1, 1, 1], 6, 11, 11], [[0, 0], [1, 27]])
        self.assertRaises(
            ValueError,
            sharp.check_row,
            [[5, 12, 23, 27], [1, 1, 1, 1], 6, 11, 12],
            [[0, 0], [1, 27]],
        )

    def test_changed_report(self):
        result = json.loads((sharp.HERE / "sharp.json").read_bytes())
        sharp.verify(result)
        original = sharp.source_record()
        changed = copy.deepcopy(result)
        grid = changed["blocks"]["22"]["coverage"][3][1]
        prior = original["22"]["coverage"][3][1]
        self.assertEqual(grid[3], 112088500)
        grid[4] += grid[3]
        grid[2] = grid[3] = 0
        changed["predictions"] = sharp.totals(changed["blocks"])
        self.assertFalse(changed["predictions"]["over_half"])
        with self.assertRaisesRegex(ValueError, "arrival partition"):
            sharp.verify(changed)
        grid = result["blocks"]["22"]["coverage"][3][1]
        grid[2] -= 1
        sharp.check_row(grid, prior)
        result["predictions"] = sharp.totals(result["blocks"])
        with self.assertRaisesRegex(ValueError, "cross-profile"):
            sharp.verify(result)

    def test_previous_records(self):
        self.assertEqual(set(sharp.source_record()), {"22", "23", "24"})


if __name__ == "__main__":
    unittest.main()
