"""Frozen artificial controls for primary clipping, phase and multi-peak search."""

import random
import unittest
from itertools import product

from . import measure, peaks
from . import motion as m


class Geometry(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(m.TOTAL, 92162)
        self.assertEqual(len(m.CELLS), 88)
        self.assertEqual(tuple(sorted(set(m.GAPS))), m.GAPS)
        self.assertEqual(sum(g > 0 for g in m.GAPS), 8)
        self.assertEqual(round(39.4 / 29 * 1e6), m.PRIMARY)
        self.assertEqual(round((2.15**2 - 1) ** 0.5 / 14.5 * 1e6), m.MOON)
        draws, order = m.schedule()
        self.assertEqual(len(order), m.TOTAL)
        self.assertEqual(sorted(order), list(range(m.TOTAL)))
        self.assertEqual(len(draws), 1024)
        self.assertTrue(
            all(t in m.BLOCKS and 10_000_000 <= p < 231_000_000 for t, p in draws)
        )

    def test_geometrical_union(self):
        for direction, g in product((-1, 1), m.GAPS):
            p = 55000777
            moon, l, r = m.layout(p, direction, g)
            self.assertEqual(r - l, g)
            a, b = p - m.PRIMARY, p + m.PRIMARY
            c, d = moon - m.MOON, moon + m.MOON
            intersections = m.overlap(a, b, c, d)
            all_losses = [
                m.loss(t, p, moon) for t in range(48_000_000, 62_000_000, m.STEP)
            ]
            self.assertTrue(all(0 <= v <= 1 for v in all_losses))
            self.assertAlmostEqual(
                sum(all_losses) * m.STEP, b - a + d - c - intersections, places=6
            )
            if g == -300000:
                self.assertEqual(intersections, 2 * m.MOON)

    def test_hybrid_removes_occulted_light_once(self):
        class Flat:
            @staticmethod
            def primitive(t):
                return 0.4 * t

        self.assertEqual(m.loss(0, 0, 5000, Flat()), 1)
        self.assertAlmostEqual(m.loss(m.PRIMARY, 0, m.PRIMARY + 10000, Flat()), 0.7)
        self.assertAlmostEqual(
            m.loss(m.PRIMARY + 20000, 0, m.PRIMARY + 10000, Flat()), 0.4
        )

    def test_one_tick(self):
        self.assertEqual(list(m.full_frames(12500, 37500)), [1])
        self.assertFalse(m.full_frames(12501, 37500))
        self.assertFalse(m.full_frames(1, -1))
        self.assertTrue(m.full_frames(3541, 53541))
        flux = [1.0] * 9
        hit = (0, 2, 7, 9, 2)
        self.assertEqual(measure.score_witness(flux, hit, (62500, 87500)), 3)
        flux[3] = 0.89
        self.assertEqual(measure.score_witness(flux, hit, (62500, 87500)), -1)
        self.assertEqual(measure.score_witness(flux, hit, None), -1)

    def test_published_protocol(self):
        self.assertTrue(m.roots())


class Detector(unittest.TestCase):
    def test_unmodified_criterion(self):
        r = random.Random(78)
        with peaks.scanner() as predict:
            for step in (25000, 10000, 50000, 100000):
                for case in range(16):
                    times = [j * step for j in range(460)]
                    if case % 2:
                        times[23] += 100
                    flux = [1 + r.uniform(-0.02, 0.02) for _ in times]
                    if case % 4:
                        flux[30:48] = [0.21] * 18
                    if case % 4 > 1:
                        flux[280:294] = [0.54] * 14
                    if case % 4 == 3:
                        flux[65:90] = [0.32] * 25
                    answer = predict(times, flux)
                    self.assertEqual(answer, peaks.oracle(times, flux))
                    self.assertEqual(answer[0] < 0, case % 4 == 0)
                    if case % 4 == 2:
                        self.assertGreaterEqual(answer[-1], 0)

    def test_reject(self):
        times = tuple(range(0, 2000000, 25000))
        with self.assertRaises(ValueError):
            peaks.header([0, 25000, 25000])
        for response in [
            (0, 3, 2, 5, -1),
            (0, 3, 4, 6, -1),
            (0, 5, 35, 40, 40),
            (-1, -1, 0, 3, -1),
            (-1, 5, -1, -1, -1),
        ]:
            with self.assertRaises(ValueError):
                peaks.check(times, response)
        with self.assertRaises(ValueError):
            measure.decode(b"bad")


if __name__ == "__main__":
    unittest.main()
