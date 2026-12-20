"""Exact invariants, false-alarm controls and cross-language trial checks."""

import random
import unittest
from bisect import bisect_left, bisect_right
from fractions import Fraction as Q

from . import independent, inject, scan
from . import veto as v


def examples(step=25000):
    t = list(range(0, v.RIGHT + 3_000_000 + step, step))
    return t, [10**13] * len(t)


class Algebra(unittest.TestCase):
    def test_limits(self):
        a, b = v.depth()
        self.assertGreater((1 - a) ** 25, Q(1, 10**13))
        self.assertLess((1 - b) ** 25, Q(1, 10**13))
        lows, upper = v.envelope()
        self.assertEqual(
            (lows[0], lows[-1], upper),
            (690268042477559, 266949619303316, 691453731235968),
        )
        self.assertLess(upper * 100, 4 * 18 * v.SCALE)
        self.assertGreater(lows[100] * 100, 2 * 18 * v.SCALE)

    def test_touching_and_singletons(self):
        a, b = v.LEFT, v.RIGHT
        self.assertEqual(v.merge([(b, b + 1), (a - 5, a), (0, 0)]), [(a, a), (b, b)])
        self.assertEqual(v.merge([(a, b - 5), (b - 5, b)]), [(a, b)])
        sample = v.merge([(a + 3, b), (a, a + 2)])
        self.assertEqual(v.measure(sample), b - a - 1)
        self.assertTrue(v.inside(sample, a + 2))
        self.assertFalse(v.inside(sample, a - 1))
        self.assertTrue(v.inside(sample, b))
        self.assertFalse(v.inside([], a))
        self.assertRaises(ValueError, v.merge, [(a + 5, a)])

    def test_linear_boundaries(self):
        data = ((3, -1), (0, 3, 2))
        self.assertEqual(inject.primitive(data, 500), 1500)
        self.assertEqual(inject.primitive(data, 501), 1499)
        self.assertEqual(inject.primitive(data, -999), -1001)
        self.assertEqual(inject.primitive(data, 1001), 1000)
        self.assertEqual(inject.amount(data, 250, 10, v.SCALE, 1), 1)
        self.assertEqual(inject.amount(data, 400, 6, v.SCALE, 1), -1)
        self.assertEqual(inject.amount(data, 250, 10, v.SCALE, 2), 0)

    def test_joint_exposure_extremes(self):
        g, h = v.envelope()
        m = 10**14
        for port in v.PORTS:
            p = inject.integral(port)
            for width in (1, 7143, 25000):
                for k in range(401):
                    t = 250 * k + 30000
                    for d in (1, 2, 4):
                        measured = inject.amount(p, t, width, m, d)
                        self.assertLessEqual(g[k] * m // (d * v.SCALE), measured)
                        self.assertLessEqual(measured, v.ceil(h * m, d * v.SCALE))

    def test_flat_and_boundary(self):
        t, x = examples()
        a, b, bounds = v.outcomes(t, x, x[0])
        self.assertFalse(a or b)
        for j in (1, 2):
            self.assertEqual(bounds[j], ([(v.LEFT, v.RIGHT)], [(v.LEFT, v.RIGHT)]))
        self.assertEqual(bounds[4], ([], []))
        x[480:483] = [82 * x[0] // 100] * 3
        self.assertIn(t[481], v.outcomes(t, x, x[0])[0])
        x[481] += 1
        self.assertNotIn(t[481], v.outcomes(t, x, x[0])[0])

    def test_mask(self):
        rng = random.Random(2941)
        for n in (5, 8, 13, 26):
            a = [rng.randrange(2) for i in range(n)]
            row = sum(q << i for i, q in enumerate(a)).to_bytes((n + 7) // 8, "little")
            self.assertEqual(
                list(scan.unpack(row, n)), [j for j, q in enumerate(a) if q]
            )
            for x in range(n):
                for y in range(x, n + 1):
                    self.assertEqual(scan.within(row, x, y), any(a[x:y]))
        self.assertRaises(ValueError, list, scan.unpack(b"\xff", 2))

    def test_reader_backtracking(self):
        spans = []
        # A late broad interval can cover several disjoint short ones.
        for center, radius in (
            (3000000, 10),
            (3000025, 0),
            (3000070, 10),
            (3000080, 110),
        ):
            independent.append(spans, center, radius)
        self.assertEqual(spans, [(3000000, 3000190)])
        self.assertEqual(independent.optical(), v.envelope())

    def test_disjoint_trigger_islands(self):
        t, x = examples(16800)
        for k in range(1400, 5902, 101):
            for i in range(k, k + 17):
                x[i] = x[i] * (i % 97 + 35) // 100
        got = v.outcomes(t, x, 10**13)
        self.assertEqual(independent.audit(t, x), got)
        self.assertTrue(got[0] and got[1])
        self.assertLess(v.measure(got[2][4][1]), v.RIGHT - v.LEFT)
        self.assertGreater(v.measure(got[2][4][0]), 0)

    def test_blind_response(self):
        # Variable cadence and a pre-existing trough opposite a long baseline slope.
        rng = random.Random(730)
        t = [0]
        while t[-1] < 241000000:
            t.append(t[-1] + rng.randrange(16000, 25001))
        x = [10**13 + rng.randrange(-5 * 10**11, 5 * 10**11) for _ in t]
        x[1610:1626] = [6 * 10**12] * 16
        m = sorted(x)[(len(x) - 1) // 2]
        a, blank, e = v.outcomes(t, x, m)
        self.assertEqual(independent.audit(t, x), (a, blank, e))
        self.assertTrue(a)
        with scan.scanner() as observe:
            for center in (None, v.LEFT, 74001649, v.RIGHT):
                for d in v.FRACTIONS:
                    y = (
                        x
                        if center is None
                        else inject.inject(t, x, m, "macos", d, center, -5000, 15999)
                    )
                    mask = observe(t, y)
                    other = [z for z, q in v.candidates(t, y) if q <= 0]
                    self.assertEqual([t[i] for i in scan.unpack(mask, len(t))], other)
                    if center is None:
                        self.assertEqual(other, a)
                        continue
                    matched = scan.within(
                        mask,
                        bisect_left(t, center - v.BAND),
                        bisect_right(t, center + v.BAND),
                    )
                    self.assertLessEqual(v.inside(e[d][0], center), matched)
                    self.assertLessEqual(matched, v.inside(e[d][1], center))


if __name__ == "__main__":
    unittest.main()
