"""Independently challenge the motion and epoch assumptions."""

import unittest
from copy import deepcopy

from . import check_instant as other
from . import instant as solve


class Instants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = other.read()

    def reject(self, change):
        doc, *rest = deepcopy(self.snapshot)
        change(doc)
        with self.assertRaises(ValueError):
            other.verify(doc, *rest)

    def test_two_algorithms(self):
        self.assertEqual(solve.c.encode(solve.solve()), solve.RESULT.read_bytes())
        other.verify(*self.snapshot)
        a, b = self.snapshot[0]["stars"].values()
        self.assertTrue(
            set(a["possible_integer_ms"]).isdisjoint(b["possible_integer_ms"])
        )

    def test_reported_roots_and_shift(self):
        for key in ("enter_ns", "leave_ns", "closest_ns"):
            self.reject(
                lambda d, k=key: d["stars"]["dr3"][k].__setitem__(
                    0, d["stars"]["dr3"][k][0] + 1
                )
            )
        self.reject(
            lambda d: d["stars"]["dr4_association"]["possible_integer_ms"].append(-46)
        )
        self.reject(lambda d: d["stars"].pop("dr3"))
        self.reject(lambda d: d.update(time_correction=True))
        self.reject(lambda d: d.update(action="EXCLUDE"))
        self.reject(lambda d: d.update(stress_units_per_axis=0))

    def test_stress_and_coordinate_slack(self):
        self.reject(lambda d: d["stars"]["dr3"]["stress"].update(crossing_error_ns=10))
        self.reject(
            lambda d: d["stars"]["dr3"]["stress"][
                "derivative_upper_units_s"
            ].__setitem__(1, -999999)
        )
        self.reject(
            lambda d: d["stars"]["dr4_association"].update(
                coordinate_half_bin_fraction_left=1
            )
        )
        self.reject(lambda d: d["stars"]["dr3"]["witness"].update(angle_inside=False))
        self.reject(lambda d: d["stars"]["dr3"]["witness"]["spherical"].reverse())

    def test_require_both_derivatives_and_precision_limit(self):
        for n in (0, 1, 3):

            def short(d, n=n):
                item = d["stars"]["dr3"]["stress"]
                item["derivative_upper_units_s"] = (
                    2 * item["derivative_upper_units_s"]
                )[:n]

            self.reject(short)
        self.reject(
            lambda d: d["stars"]["dr3"]["stress"].update(crossing_error_ns=433001)
        )

    def test_fifty_ms_is_different_from_a_grid(self):
        for name, example in (("dr3", 49.34248), ("dr4_association", 49.36042)):
            knots = self.snapshot[0]["stars"][name]["relative_units"]
            changed = [
                (x, y + k)
                for (x, y), k in zip(knots, (-1000, -1000, 1000), strict=True)
            ]
            latest = solve.endpoint(changed, solve.LO)[1]
            first = solve.endpoint(changed, solve.HI)[0]
            delta = 1000 * solve.minimum(changed) - solve.F(latest, 10**6)
            self.assertAlmostEqual(float(delta), example, places=5)
            self.assertTrue(-100_000_000 < first < latest < 0)

    def test_minimum_may_be_the_join_or_endpoint(self):
        self.assertEqual(solve.minimum([(2, 2), (0, 1), (1, 2)]), 0)
        self.assertEqual(solve.minimum([(1, 1), (2, 1), (3, 1)]), solve.F(-1, 2))
        self.assertEqual(solve.minimum([(3, 1), (2, 1), (1, 1)]), solve.F(1, 2))

    def test_scope(self):
        with self.assertRaisesRegex(ValueError, "stationarity"):
            solve.audit_range(
                [(11800000, 151000000), (2200000, 151500000), (-7100000, 152000000)]
            )
        with self.assertRaisesRegex(ValueError, "crossing absent"):
            solve.endpoint(
                [(2500000, 151500000), (2200000, 151600000), (2000000, 151700000)],
                solve.LO,
            )


if __name__ == "__main__":
    unittest.main()
