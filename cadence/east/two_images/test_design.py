"""Adversarial certificate, component and matched-resource checks."""

import copy
import csv
import hashlib
import json
import math
import subprocess
import sys
import unittest
from fractions import Fraction as Q
from itertools import product

from . import array, audit, check, search, signed


class Precision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = check.read()
        cls.first = cls.proof["profiles"]["restricted3"][0]
        cls.edges = check.edges(check.BANDS, 1800)

    def test_two_enclosures_and_altered_inputs(self):
        check.constants()
        check.verify_row(self.edges, 3, 1800, self.first)
        for i, new in (
            (0, 1860),
            (1, self.first[1] + 20),
            (1, self.first[1] - 20),
            (2, self.first[2] // 2),
            (3, 0),
            (3, True),
            (4, []),
            (4, [[0, 1, 2]]),
            (4, [[5, 3, 2]]),
            (4, [[0, 200 * check.Z, 1]]),
        ):
            row = self.first.copy()
            row[i] = new
            with self.assertRaises(ValueError):
                check.verify_row(self.edges, 3, 1800, row)
        for key in ("restricted4", "expanded3"):
            changed = copy.deepcopy(self.proof)
            del changed["profiles"][key]
            with self.assertRaisesRegex(ValueError, "panels"):
                check.verify(changed)

    def test_published_direction_convention(self):
        doc = copy.deepcopy(self.proof)
        record = doc["profiles"]["restricted3"][(8460 - 1800) // 60]
        for vector in record[-1]:
            vector[-1] = -vector[-1]
        with self.assertRaisesRegex(ValueError, "signed support intersects at 8460"):
            audit.verify_planes(audit.sealed(), doc)
        with self.assertRaisesRegex(ValueError, "upper bound"):
            check.verify_row(check.edges(check.BANDS, 8460), 3, 8460, record)
        self.assertTrue(audit.intersects([(1, -1, 0), (-1, 1, 0)]))
        self.assertFalse(audit.intersects([(1, -1, 0), (-1, 1, -1)]))

    def test_elimination_boundary(self):
        self.assertFalse(check.empty([(1, 0, -2), (0, 1, -1)]))
        self.assertTrue(check.empty([(1, 1, -4)]))
        self.assertFalse(check.empty([(1, -1, 0), (-1, 1, 0)]))
        self.assertTrue(check.empty([(3, -1, -1), (-3, 1, 0)]))
        self.assertTrue(check.empty([(0, 0, -1)]))

    def test_all_coefficients_with_physical_orbits(self):
        # Construct an extremizing circle and box error directly, without
        # normalizing by the coefficient sum. Midpoints are additional checks.
        for panel, models in search.model_data().items():
            for width in (3, 4):
                for lead, lo, lval, dval, _ in self.proof["profiles"][
                    panel + str(width)
                ]:
                    u = (check.PARAM + dval) / (2 * lval)
                    v = (check.PARAM - dval) / (2 * lval)
                    budget = lo / check.TICKS
                    costs = []
                    for _, r, p0, p1 in models:
                        for p in (p0, p1, (p0 + p1) / 2):
                            w = math.tau / p
                            x = 1 - u * math.cos(900 * w) + v * math.cos(lead * w)
                            y = -u * math.sin(900 * w) + v * math.sin(lead * w)
                            n = math.hypot(x, y)
                            a, b = r * x / n, r * y / n
                            one = a * math.cos(900 * w) + b * math.sin(900 * w)
                            two = a * math.cos(lead * w) + b * math.sin(lead * w)
                            costs.append(a - u * (one - 0.25) + v * (two - 0.25))
                    self.assertAlmostEqual(
                        max(costs), (width - (u + v) * budget), delta=1.0e-7
                    )
                    if budget >= 0:
                        self.assertLessEqual(
                            max(costs) + (u + v) * budget, width + 1e-11
                        )

    def test_menu(self):
        with (check.HERE / "menu.csv").open(newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 604)
        self.assertTrue(
            all(int(x["affine_hi"]) < 0 for x in rows if x["panel"] == "expanded")
        )
        for width, q in ((3, 8460), (4, 9840)):
            group = [
                x
                for x in rows
                if x["panel"] == "restricted" and int(x["width_km"]) == width
            ]
            winner = next(x for x in group if int(x["earlier_lead_s"]) == q)
            self.assertGreater(
                int(winner["affine_lo"]),
                max(int(x["affine_hi"]) for x in group if x != winner),
            )
            for key in ("velocity_hi", "fixed_hi"):
                self.assertGreater(
                    int(winner["affine_lo"]), max(int(x[key]) for x in group)
                )


class Followup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = audit.sealed()
        raw = (check.HERE / "signed.json").read_bytes()
        cls.digest = hashlib.sha256(raw).hexdigest()
        cls.pair = audit.canonical(raw)
        cls.layout = audit.canonical((check.HERE / "array.json").read_bytes())

    def test_distinct_trajectories_have_the_same_readings(self):
        for row in self.pair["ambiguity_GM1.2"]:
            first, last = row["earlier_lead_s"]
            m = row["equal_readings_km"]
            for q in (first, last, first + 0.37283 * (last - first)):
                answers = []
                for p in (44100, 60588):
                    rate = math.tau / p
                    radius = m / math.cos(rate * (q - 900) / 2)
                    self.assertLess(radius, 1090.27)
                    for t in (900, q):
                        self.assertAlmostEqual(
                            radius * math.cos(rate * (t - (900 + q) / 2)), m
                        )
                    answers.append(radius * math.cos(rate * (900 + q) / 2))
                self.assertGreater(answers[1] - answers[0], 8)
        modified = copy.deepcopy(self.pair)
        modified["ambiguity_GM1.2"][1]["earlier_lead_s"][0] += 1
        with self.assertRaisesRegex(ValueError, "lead partition"):
            audit.verify_signed(self.inputs, modified)

    def test_at_either_side_of_precision_cut(self):
        models = audit.parameters(self.inputs)
        self.assertEqual(len(models), 16)
        for cost, ok in ((443781, True), (443782, False), (500000, False)):
            bounds = [
                signed.support(model, 1800, 70, 70, separate=Q(cost, 10**6))
                for model in models.values()
            ]
            self.assertEqual(all(a.lo >= 65 and b.hi <= 73 for a, b, _ in bounds), ok)
        data = copy.deepcopy(self.pair)
        data["equal"]["max_separate_mm"] = [500000, 500001]
        with self.assertRaises(ValueError):
            audit.verify_signed(self.inputs, data)

    def test_private_reduction_is_input_only(self):
        doc = {
            "frame": "111934_signed_normal_at_900s_and_1800s",
            "recent_mm": 70000000,
            "earlier_mm": 70000000,
            "common_mm": 250000,
            "separate_mm": 500000,
        }

        def call(raw):
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "cadence.east.two_images.signed",
                    "--stdin",
                ],
                input=raw,
                capture_output=True,
                check=False,
                cwd=check.ROOT,
                timeout=90,
            )

        good = call(json.dumps(doc).encode())
        self.assertEqual(good.returncode, 0, good.stderr)
        parsed = json.loads(good.stdout)
        self.assertEqual(parsed["field"], "ABSTAIN")
        self.assertEqual(len(parsed["by_label"]), 16)
        for label, value in parsed["by_label"].items():
            self.assertEqual(
                value["outer_mm"], self.pair["equal"]["by_label"][label]["outer_mm"]
            )
        bad = call(json.dumps({**doc, "place": "PRIVATE TEST FIELD"}).encode())
        self.assertEqual(bad.returncode, 2)
        self.assertIn(b"ABSTAIN", bad.stderr)
        self.assertNotIn(b"PRIVATE TEST FIELD", bad.stderr + bad.stdout)
        for edit in (
            {"common_mm": -1},
            {"earlier_mm": True},
            {"frame": "magnitude"},
            {"recent_mm": -70000000},
        ):
            with self.assertRaises(ValueError):
                signed.local(json.dumps({**doc, **edit}).encode())
        values = signed.local(json.dumps({**doc, "earlier_mm": 700000000}).encode())
        self.assertTrue(
            all(
                v == {"status": "compatibility unresolved"}
                for v in values["by_label"].values()
            )
        )

    def test_restricted_period_and_error_corners(self):
        for row in self.pair["restricted"]["alternatives"]:
            x, y = (Q(n, 10**6) for n in row["readings_mm"])
            lo, hi = row["outer_mm"]
            values = []
            for p, b, s, t in product(
                (50400, 52200, 54000), (-0.25, 0.25), (-0.5, 0.5), (-0.5, 0.5)
            ):
                rate = math.tau / p
                a = x + b + s
                v = (y + b + t - a * math.cos(7560 * rate)) / math.sin(7560 * rate)
                self.assertLess(a * a + v * v, 100**2)
                values.append(
                    (a * math.cos(900 * rate) - v * math.sin(900 * rate)) * 10**6
                )
            self.assertEqual(
                [math.floor(min(values)), math.ceil(max(values))], [lo, hi]
            )

    def test_loss_and_repair(self):
        d = self.layout
        model = array.Coverage(audit.GRID, d["design_outer_mm"])
        minimum = d["budgets"]["6"]["minimax"]["positions_km"]
        self.assertTrue(model.stats(minimum)[2])
        self.assertEqual(
            [(v["lost_km"], v["distinct_replacements_km"]) for v in d["losses"]],
            [(-90, []), (-88, []), (-86, []), (68, [67]), (69, [70]), (71, [])],
        )
        for i in minimum:
            self.assertFalse(model.stats([k for k in minimum if k != i])[2])
        for i in d["minimum_every_single_loss_km"]:
            self.assertTrue(
                model.stats([k for k in d["minimum_every_single_loss_km"] if k != i])[2]
            )
        self.assertFalse(model.stats(d["budgets"]["5"]["minimax"]["positions_km"])[2])

    def test_claims_and_domain(self):
        for key, value in (
            ("field", "GO"),
            ("confirmed_sites", 1),
            ("credited_core_mm", 2 * 10**6),
            ("continuous_lower", 7),
            ("unresolved_gap", True),
            ("measured", True),
        ):
            with self.assertRaises(ValueError):
                audit.verify_layout(
                    self.inputs, self.pair, {**self.layout, key: value}, self.digest
                )
        with self.assertRaises(ValueError):
            audit.verify_signed(self.inputs, {**self.pair, "measured_images": 1})
        edited = copy.deepcopy(self.layout)
        edited["losses"][0]["distinct_replacements_km"] = [-91]
        with self.assertRaisesRegex(ValueError, "substitute"):
            audit.verify_layout(self.inputs, self.pair, edited, self.digest)


if __name__ == "__main__":
    unittest.main()
