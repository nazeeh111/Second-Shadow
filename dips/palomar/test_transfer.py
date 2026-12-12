"""Check the selection and paired exposure rule without downloading a light curve."""

import math
import unittest

from transfer import DEPTH, GROUPS, average, clean, plan, qualify, stream


class Transfer(unittest.TestCase):
    def test_timestamps_are_observations(self):
        for interval in [5000, 5100]:
            self.assertEqual(qualify(interval, 1, 1, 31000, 55001, 0), set())
        for interval in [0, -5000, 4900, 5001, 5200, 10000]:
            self.assertIn("clock", qualify(interval, 0, 1, 33000, 60000, 0))
        self.assertEqual(
            qualify(5000, 64, 0, 30000, 55000, 0), {"flag", "samples", "sky", "ring"}
        )
        self.assertIn("ring", qualify(5000, 0, 1, 33000, math.nan, 0))

    def test_no_rejection_of_a_dark_point(self):
        self.assertEqual(clean([4, 4, -2], []), [1, 1, -0.5])
        for bad in ([], [2, 3, -999], [1, math.nan, 3], [-2, -1, 0]):
            self.assertIsNone(clean(bad, [-999]))

    def test_schedules(self):
        trials, h = plan([4, 9])
        self.assertEqual(len(trials), 6146)
        self.assertEqual(
            h, "938b438bab1335effcade8a3090319941b3b772bb4fa9f29851b01c9431cea6b"
        )
        self.assertEqual(plan([])[0], [])
        with self.assertRaises(ValueError):
            average([0, 1, 2], 5)

    def test_average_after_injection(self):
        t = [(j + 0.5) * 0.005 + (j // 50) * 0.0001 for j in range(2000)]
        flux = [0.9 + 0.001 * (j % 8) for j in range(len(t))]
        center = 5.003
        model = {1.0: lambda u, e: float(abs(u) < 0.304)}
        schedule = [(2, None, None, None, None), (2, center, 1.0, 1, 0)]
        raw = {2: (t, flux)}
        expected = [
            v - DEPTH * float(abs(a - center) < 0.304)
            for a, v in zip(t, flux, strict=True)
        ]
        for group in GROUPS:
            a, b = stream(schedule, raw, model, group)
            self.assertEqual(b[2], average(expected, group))
            self.assertEqual(a[2], average(flux, group))
            self.assertEqual(b[1], average(t, group))
            self.assertEqual(a[1], b[1])


if __name__ == "__main__":
    unittest.main()
