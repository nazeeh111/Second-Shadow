import itertools
import unittest
from fractions import Fraction as F

from . import weights as w


class Mixture(unittest.TestCase):
    def test_total_variation(self):
        cost = (F(1, 16), F(1, 5), F(2, 3), F(3, 4))
        for units in range(9):
            t = F(units, 8)
            values = []
            for a, b, c in itertools.product(range(9), repeat=3):
                if a + b + c > 8:
                    continue
                q = [F(v, 8) for v in (a, b, c, 8 - a - b - c)]
                if sum(abs(v - F(1, 4)) for v in q) <= 2 * t:
                    values.append(sum(x * y for x, y in zip(q, cost, strict=True)))
            self.assertEqual(max(values), w.worst(cost, t))
        self.assertEqual(w.worst([F(1, 7)], F(1)), F(1, 7))

    def test_general_band(self):
        cells = [{"lower_ppm": x, "upper_ppm": x + 200000} for x in (0, 400000, 800000)]
        pool = {"lower_ppm": 480000, "upper_ppm": 520000}
        candidates = list(
            itertools.product(
                *[[F(c["lower_ppm"], w.D) + F(i, 10) for i in range(3)] for c in cells]
            )
        )
        for tv in (F(0), F(1, 10), F(1, 3), F(1, 2), F(1)):
            low, hi = w.band(cells, pool, tv)
            values = [
                w.worst(v, tv)
                for v in candidates
                if F(48, 100) <= sum(v) / 3 <= F(52, 100)
            ]
            self.assertTrue(values and low <= min(values) <= max(values) <= hi)

    def test_infeasible(self):
        self.assertRaises(ValueError, w.worst, [F(1, 3)], F(-1, 3))
        self.assertRaises(
            ValueError,
            w.band,
            [{"lower_ppm": 0, "upper_ppm": 50000}],
            {"lower_ppm": 500000, "upper_ppm": 600000},
            F(0),
        )

    def test_allocations(self):
        self.assertEqual(w.TESTS, 372)
        self.assertEqual(w.verified(0, 7), 0)
        self.assertGreater(w.verified(87, 87), 900000)
