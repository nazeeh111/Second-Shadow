"""The scorer is independent of the generator. Test with adversarial responses."""

import base64
import math
import unittest
import zlib

from . import audit as a

EMPTY = (-1,) * 6


class Bounds(unittest.TestCase):
    def test_two_adjacent_rationals(self):
        for n, c in ((1, 1), (9, 4), (16, 90), (23, 90)):
            for k in range(1, n + 1):

                def direct(u, k=k, n=n):
                    return sum(
                        math.comb(n, i) * u**i * (a.PPM - u) ** (n - i)
                        for i in range(k, n + 1)
                    )

                x = a.lower(k, n, c)
                self.assertLessEqual(20 * c * direct(x), a.PPM**n)
                self.assertGreater(20 * c * direct(x + 1), a.PPM**n)
        self.assertEqual(a.lower(0), 0)
        self.assertEqual(a.lower(1024), 992706)
        self.assertEqual(a.lower(1, 1, 1), 50000)
        for k, n, c in ((-1, 2, 1), (2, 1, 1), (1, 0, 2), (2, 4, 0)):
            self.assertRaises(ValueError, a.lower, k, n, c)

    def test_discrete(self):
        for t in (0, 1, 12500, 24999, 25000, 99999):
            i = (t + 12500 + 24999) // 25000
            stop = i * 25000 + 12500
            self.assertTrue(a.has_shutter(t, stop))
            self.assertFalse(a.has_shutter(t, stop - 1))
        for g, dis, continuous in (
            (-300000, 0, 0),
            (12500, 0, 0),
            (25000, 40, 0),
            (37500, 500040, 500000),
            (50000, 1000000, 1000000),
        ):
            self.assertEqual(
                a.limits(g),
                {"gap_us": g, "integer_ppm": dis, "continuous_ppm": continuous},
            )

    def test_draws(self):
        samples = a.draws()
        self.assertEqual(samples[:2], [(2, 37922790), (2, 43714661)])
        self.assertEqual(samples[-2:], [(6, 169903505), (2, 115530098)])
        self.assertEqual(sum(block == 2 for block, _ in samples), 520)


class Positions(unittest.TestCase):
    def test_mutations(self):
        self.assertEqual(a.inspect(EMPTY), [])
        self.assertEqual(a.inspect((0, 3, -1, -1, -1, -1)), [50000])
        self.assertEqual(
            a.inspect((0, 3, 12, 15, 3, 4), (87500, 112500)), [50000, 650000]
        )
        self.assertEqual(
            a.inspect((12, 15, 0, 3, 3, 3), (62500, 87500)), [650000, 50000]
        )
        for row in (
            (-1, -1, 0, 3, -1, -1),
            (0, 3, 3, 6, 3, -1),
            (3, 12, -1, 0, -1, -1),
            (0, 3, 12, 15, 2, -1),
            (0, 4, -1, -1, -1, -1),
            (0, 3, 12, 15, 3, 5),
            (0, 3, 12, 15, 3, 2),
            (0, 3, 12, 15, -1, 4),
            (0, 3, 12, 15, 4, -1),
            (0, 3, 12, 15, 3, 12),
            (0, 3, 12, 15, 12, -1),
            (0, 24, 17, 41, -1, -1),
            (0, 3, 9638, 9641, -1, -1),
            (2, 5, -1, -1, -1, 3),
            (0, 3, 11, 14, -1, -1),
        ):
            with self.subTest(row=row):
                self.assertRaises(ValueError, a.inspect, row, (87500, 112500))
        self.assertRaises(ValueError, a.inspect, (0, 3, 12, 15, 3, 4))

    def test_match_edges(self):
        self.assertTrue(a.paired((0, 1600000), 100000, 700000))
        self.assertTrue(a.paired((1600000, 0), 100000, 700000))
        self.assertFalse(a.paired((0, 1600000), 100001, 700000))
        self.assertFalse(a.paired([100000], 100000, 700000))
        self.assertFalse(a.paired((0, 400000), 100000, 700000))

    def test_review_control_veto(self):
        # Primary at 2 s, moon after a 1 s gap. Both fitted centers are close.
        row = (28, 132, 177, 183, 133, 136)
        single = (28, 132, -1, -1, -1, -1)
        paired = row[:4] + (-1, -1)
        samples = [(2, 2_000_000)] * 4
        replies = [row, row, row[:4] + (-1, -1), single]
        refs = [(v, a.inspect(v)) for v in (single, paired, single, single)]
        counted = a.cell(replies, refs, samples, "geometric", 1, 1, 1000000)
        self.assertEqual(
            [
                counted[k]
                for k in ("joint", "joint_quiet", "joint_clear", "vetoed", "scored")
            ],
            [3, 2, 2, 1, 1],
        )
        self.assertRaises(
            ValueError,
            a.cell,
            [single],
            [(EMPTY, [])],
            samples[:1],
            "geometric",
            1,
            1,
            -300000,
        )

    def test_bad_bytes(self):
        good_size = zlib.compress(bytes(12 * a.COUNT))
        for payload in [
            b"",
            b"ABC\n",
            base64.b64encode(good_size),
            base64.b64encode(good_size + b"more") + b"\n",
            base64.b64encode(good_size) + b"\n",
            base64.b64encode(zlib.compress(b"small")) + b"\n",
        ]:
            self.assertRaises((ValueError, zlib.error), a.decode, payload)


if __name__ == "__main__":
    unittest.main()
