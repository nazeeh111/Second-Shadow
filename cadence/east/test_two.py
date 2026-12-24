"""Boundary, drift and shared-date controls for the two-star certificate."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction as Q

from . import check_two as second
from . import two as primary


class Pair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = primary.FILE.read_bytes()
        cls.doc = json.loads(cls.raw, object_pairs_hook=second.unique)
        cls.d = second.sky(cls.doc)
        cls.specs = dict(second.alternatives())

    def test_complete(self):
        self.assertEqual(primary.encode(primary.compute()), self.raw)
        self.assertEqual(second.verify(self.doc), 300)
        for label, expected in (("nominal", 1221), ("expanded", 442)):
            result = self.doc["groups"][label]["full_family"]
            self.assertEqual(result["protrude"]["last_integer_s"], expected)
            self.assertIsNone(result["disjoint"]["last_integer_s"])
        self.assertEqual(
            self.doc["groups"]["expanded"]["full_family"]["protrude"]["windows"]["600"][
                "nonpositive_models"
            ],
            ["GM1.1", "GM3.1"],
        )

    def test_intervals(self):
        with self.assertRaisesRegex(ValueError, "split"):
            primary.sense(Q(16817), (Q(25517), Q(52000)), self.d)
        with self.assertRaisesRegex(ValueError, "split"):
            primary.sense(Q(16817), (Q(22422), Q(22500)), self.d)
        for period, err, _, _ in self.specs.values():
            bounds = [Q(period - err, 1000), Q(period + err, 1000)]
            for h in (0, 442, 600, 780):
                widths = [second.interval(p, h, self.d) for p in bounds]
                middle = second.interval(Q(period, 1000), h, self.d)
                self.assertLess(min(x[1] for x in widths), middle[0])
                self.assertGreater(max(x[0] for x in widths), middle[1])

    def test_no_tampering(self):
        for key, bad in (
            ("ray_angle_trillionths_deg", [43949906603, 43949906604]),
            ("gap_s", 16816),
            ("reference_utc", self.doc["reference_utc"][::-1]),
            ("stars", self.doc["stars"] * 2),
            ("field_validation", "COMPLETE"),
            ("exclusions", ["GM2.1"]),
            ("decision", "REJECT"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                second.verify({**self.doc, key: bad})
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}', object_pairs_hook=second.unique)
        altered = deepcopy(self.doc)
        del altered["groups"]["expanded"]["models"]["GM3.1"]
        with self.assertRaisesRegex(ValueError, "field"):
            second.verify(altered)

    def test_contact_limits(self):
        name = "GM1.1"
        band = "expanded"
        row = self.doc["groups"][band]["models"][name]

        def outcome(data):
            return second.inspect(data, "protrude", self.specs[name], band, self.d)

        self.assertEqual(outcome(row), 5)
        for key, invalid in [
            ("coplanar_witness_sense", 1),
            ("period_ms", [44100001, 60588000]),
            ("poles_included", "some"),
            ("axis_trillionths_km", [56820000000001] * 2),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                outcome({**row, key: invalid})
        for key, invalid in [
            ("radius_fraction", row["disjoint"]["radius_fraction"]),
            ("last_integer_s", 443),
            ("zero_us", [442336791, 442336792]),
        ]:
            trial = deepcopy(row)
            trial["protrude"][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                outcome(trial)

    def test_attainment(self):
        # The two instants must come from one signed orbit at one common period.
        for name in ("DR4.1.area_equivalent.1", "GM1.1"):
            base = self.doc["groups"]["expanded"]["models"][name]
            w = base["protrude"]["windows"]["780"]
            a, b = w["margin_mm"]
            for key, bad in [
                ("at_s", w["at_s"][::-1]),
                ("at_s", [0, 0]),
                ("period_ms", self.specs[name][0]),
                ("phase_trillionths", [0, 0]),
                ("margin_mm", [a + 1, b + 1]),
                ("margin_mm", [a - 1, b - 1]),
                ("margin_mm", [a - 1, b + 2]),
            ]:
                v = deepcopy(base)
                v["protrude"]["windows"]["780"][key] = bad
                with self.subTest(case=name, key=key), self.assertRaises(ValueError):
                    second.inspect(v, "protrude", self.specs[name], "expanded", self.d)

    def test_sensitivity(self):
        for drift in (1, -1):
            doc = deepcopy(self.doc)
            thresholds = doc["post_plan_GM1.1_GM3.1_protrusion_period_floor_us"]
            thresholds["780"] = [x + drift for x in thresholds["780"]]
            with self.assertRaisesRegex(ValueError, "sensitivity"):
                second.verify(doc)


if __name__ == "__main__":
    unittest.main()
