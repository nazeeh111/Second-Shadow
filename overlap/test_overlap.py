"""Boundary, geometry and adverse input checks for the separate-interval proof."""

import json
import unittest
from math import sqrt

from overlap import check, contacts, limits, solve


class Bounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (check.HERE / "bounds.json").read_bytes()
        cls.doc = json.loads(cls.raw)

    def test_frozen(self):
        self.assertEqual(check.check(self.raw), 492)
        self.assertEqual(solve.estimate(), self.doc)
        rows = self.doc["models"]
        for i in (1, 2):
            for size in ("large", "small"):
                for typ in ("min", "central", "max"):
                    tail = f"-{size}-{typ}"
                    self.assertEqual(rows[f"G{i}" + tail], rows[f"G{i + 2}" + tail])
        self.assertEqual(
            rows["G2-small-72"]["coverage_ppm"]["whole"]["edge"],
            {"joined": 127752, "nested": 110037},
        )
        for case in ("area", "primary"):
            entry = rows["D2-large-stress-" + case]
            self.assertEqual(entry["density_floor_kg_m3"], 2785)
            span = entry["coverage_ppm"]
            self.assertLess(span["german"]["edge"]["nested"], 50000)
            self.assertGreater(span["german"]["near"]["joined"], 50000)
            self.assertLess(span["both"]["edge"]["joined"], 50000)
            self.assertLess(span["whole"]["edge"]["joined"], 50000)
            self.assertLess(
                rows["D2-large-central-" + case]["coverage_ppm"]["german"]["edge"][
                    "joined"
                ],
                50000,
            )

    def test_weakened_limits(self):
        docs = check.evidence()
        cases = {k: other for k, *other in check.models(docs)}
        for key in ("G2-small-72", "D2-large-stress-area"):
            for angle in ("edge", "near"):
                for test in ("joined", "nested"):
                    for delta in (-1, 1):
                        item = json.loads(self.raw)["models"][key]
                        item["coverage_ppm"]["german"][angle][test] += delta
                        with self.assertRaises(ValueError):
                            check.certify(item, *cases[key], check.intervals(docs))

    def test_missing_alternative(self):
        data = json.loads(self.raw)
        del data["models"]["D1-large-central-primary"]
        with self.assertRaises(ValueError):
            check.verify(data)

    def test_status(self):
        for key, val in (
            ("stations_credited", 1),
            ("stations_credited", False),
            ("closest_passage_pad_s", 2),
            ("control", "ACCEPT"),
            ("trials_sampled", 10),
        ):
            with self.assertRaises(ValueError):
                check.verify({**self.doc, key: val})
        data = json.loads(self.raw)
        data["intervals_ms_from_geocentre"]["both"][1] -= 1
        with self.assertRaises(ValueError):
            check.verify(data)
        with self.assertRaises(ValueError):
            check.check(b'{"control": "ABSTAIN",' + self.raw[1:])

    def test_geometry_failures(self):
        for v, a, r in ((3, 0, 19), (0, 7, 19), (0, 0, 21)):
            with self.assertRaises(ValueError):
                check.passage(v, a, r)
        with self.assertRaises(ValueError):
            check.sine(check.F("1.1"), False)

    def test_integer_precision(self):
        k, s, P, radii = next(
            t[1:]
            for t in check.models(check.evidence())
            if t[0] == "D2-large-stress-area"
        )
        params = k, s, P, radii, 241000, True, True
        self.assertGreater(check.margin(54316, *params, True), 0)
        self.assertLess(check.margin(54317, *params, False), 0)
        self.assertTrue(all(isinstance(v, check.F) for v in (k, s, P, *radii)))
        for key, val in (
            ("moon_mm", 1),
            ("period_milliseconds", 3600),
            ("density_floor_kg_m3", False),
        ):
            doc = {**self.doc["models"]["D2-large-stress-area"], key: val}
            with self.assertRaises(ValueError):
                check.scale(doc, k, s, P, radii)


class Geometry(unittest.TestCase):
    def test_two_signs(self):
        self.assertEqual(contacts.fixed(19)["gap_us"], -95669)
        self.assertEqual(contacts.fixed(21.5)["gap_us"], 76745)
        # A visibly protruding disk below the critical separation always joins.
        critical = sqrt(19.7**2 - 2.15**2)
        self.assertLess(contacts.fixed(critical - 0.01, 2.15 - 1e-7)["gap_us"], 0)
        self.assertGreater(contacts.fixed(critical + 0.01, 2.15 - 1e-7)["gap_us"], 0)

    def test_complete_passages(self):
        data = contacts.run()
        self.assertEqual(data["moving"], 7312)
        self.assertEqual(data["protruding_at_least"], data["moving"])
        self.assertIs(data["physical"], False)
        self.assertEqual(data["decision"], "ABSTAIN")

    def test_scope(self):
        self.assertEqual(
            limits.run(),
            {
                "D2-large-stress-area": ["839/2", "10499/25", "420"],
                "D2-large-central-area": ["199/2", "2499/25", "100"],
            },
        )

    def test_no_false_bracket(self):
        for location in (0, 99):
            with self.assertRaises(ValueError):
                contacts.interval(lambda t, x=location: (x, 0), 1)


if __name__ == "__main__":
    unittest.main()
