"""Synthetic controls and a separate high-precision ODE computation."""

import unittest

from . import causal as c
from . import filters as f
from . import response as r


class Optical(unittest.TestCase):
    def test_decay(self):
        for tau in (30000, 125000, 153500):
            lo, hi = f.decay(tau)
            self.assertLessEqual(hi - lo, 2)
        with self.assertRaises(ValueError):
            f.decay(0)

    def test_two_stages(self):
        self.assertEqual(f.decimal_check("linux", 125000), 200000)
        _, zero, tail = f.shape(125000, 0, 0)
        self.assertEqual(tail, (0, 0))
        self.assertTrue(min(v[0] for v in zero) > 0)
        for n in (1, 2):
            for delay in (0, 125000 * n):
                start, cells, end = f.shape(125000, n, delay)
                self.assertEqual(start, delay - 100000)
                self.assertEqual(len(cells), 800)
                self.assertLessEqual(end[0], end[1])
        self.assertRaises(ValueError, f.shape, 125000, 2, 10000)

    def test_union_and_boundary(self):
        a, b = c.LEFT, c.RIGHT
        for seq, out in (
            ([(a - 1, a), (b, b + 10)], [(a, a), (b, b)]),
            ([(a, a + 5), (a + 5, a + 20), (a + 7, a + 12)], [(a, a + 20)]),
            ([], []),
            ([(a - 10, b + 10)], [(a, b)]),
        ):
            self.assertEqual(c.combine(seq), out)
        self.assertEqual(
            r.summarize([(a, a), (b, b)]), [2, 0, 1, [b - a, a, b, False, False]]
        )

    def test_nonpositive_reference(self):
        ladder = c.Ladder(-100000, [f.P] * 800)
        self.assertEqual(c.criterion(0, 3, 0, 10, 100, 2, 0, ladder), ())
        self.assertTrue(c.criterion(0, 3, 0, 10, 100, 2, -1, ladder))
        self.assertFalse(c.criterion(300, 3, 0, 10, 100, 2, -1, ladder))
        at = c.Ladder(-100000, [0] * 800)
        self.assertTrue(c.criterion(246, 3, 1000, 10, 100, 2, 0, at))
        self.assertFalse(c.criterion(247, 3, 1000, 10, 100, 2, 0, at))

    def test_flat_zero_memory(self):
        t = list(range(0, 241000001, 25000))
        windows = c.windows(t, [100] * len(t))
        block = [(c.LEFT, c.RIGHT)]
        levels = c.sets(windows, 100, 30000, 0, 0)
        self.assertEqual(levels, [[block, block], [block, block], [[], []]])

    def test_source(self):
        self.assertEqual(len(r.scope()), 46)


if __name__ == "__main__":
    unittest.main()
