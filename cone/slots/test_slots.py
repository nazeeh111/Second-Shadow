"""Counterexamples for the universal choice proof and return criterion."""

import json
import unittest
from fractions import Fraction as Q
from itertools import product

from .. import model
from . import check, returns, uniform


class Universal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.event, cls.plan, cls.tables = check.inputs()
        cls.track = staticmethod(model.track(cls.event)[0])

    def test_products_not_one_axis(self):
        # Overlap in one meridian is allowed. Intersection in both is forbidden.
        boxes = [[[1, 7], [3, 10]], [[2, 9], [11, 14]], [[10, 20], [8, 12]]]
        self.assertEqual(check.packing(boxes)["incompatibilities"], 3)
        boxes[1][1][0] = 10
        with self.assertRaisesRegex(ValueError, "intersecting"):
            check.packing(boxes)

    def test_sense_and_assignments(self):
        for family in check.FAMILIES:
            meta = check.family(family)
            original = self.tables[family + "-rectangles.csv"]
            cases = [original[0], original[len(original) // 2], original[-1]]
            boxes, margin = check.rectangles(cases, meta, self.track)
            self.assertEqual(check.packing(boxes)["pairs_required"], 3)
            self.assertGreater(margin, 0)
            for change in (
                {"dx_km": "11"},
                {"sense": "0"},
                {"sine_sign": "2"},
                {"dy_mm": "-10000001"},
                {"q_mm": "100000000"},
                {"anchor_us": "0"},
            ):
                with self.assertRaisesRegex(ValueError, "witness"):
                    check.rectangles([{**cases[1], **change}], meta, self.track)
            bad = {**cases[1], "A_low_ndeg": cases[1]["A_high_ndeg"]}
            with self.assertRaisesRegex(ValueError, "cutoff"):
                check.rectangles([bad], meta, self.track)
            misplaced = {**cases[1], "B_high_us": "100"}
            with self.assertRaisesRegex(ValueError, "inverse"):
                check.rectangles([misplaced], meta, self.track)

    def test_scopes(self):
        self.assertEqual(returns.verified(), {"full": 116, "density": 112})
        self.assertGreater(check.family("full")["rho"].lo, 5500)
        self.assertLess(check.family("density")["rho"].hi, 5500)
        self.assertGreater(check.monotonicity(self.event)[0], Q(1, 2))
        with self.assertRaises(ValueError):
            check.family("other")
        report = json.loads((check.HERE / "proof.json").read_bytes())
        self.assertFalse(report["uniform_attempt"]["passes"])
        self.assertEqual(report["uniform_attempt"]["failed_steps"], 1)
        self.assertEqual(report["field"], "ABSTAIN")
        for title, item in report["domains"].items():
            self.assertEqual(item["gap_pairs"], 0)
            self.assertEqual(item["pairs_required"], returns.verified()[title])
            self.assertGreater(item["coverage"]["spacing_um"], 0)
            self.assertGreater(item["unique_pair_margin_mm"], 0)
            self.assertEqual(
                item["coverage"]["tested_steps"], 4 * (item["pairs_sufficient"] - 1)
            )
        self.assertEqual(
            uniform.station(8, 116, 1) - uniform.station(7, 116, 1),
            uniform.station(1, 116, 0) - uniform.station(0, 116, 0),
        )

    def test_unknown_and_unrecorded(self):
        for domain, n in returns.verified().items():
            slots = returns.options(domain, n)
            ids = [value for pair in slots for value in pair]
            for lost in ([ids[0], ids[0]], ["CA057"], ["NOT A CAMERA"]):
                with self.assertRaises(ValueError):
                    returns.inspect(lost, slots)
            selected = returns.inspect(ids, slots)
            self.assertEqual(selected["fewest_pre_event_repairs"], n)
            self.assertEqual(selected["conditional_upper"], "1")
            self.assertEqual(selected["field"], "ABSTAIN")
            self.assertEqual(selected["actual_observations"], 0)
            for k in (0, 1):
                lost = [row[(i + k) % 2] for i, row in enumerate(slots)]
                remaining = returns.inspect(lost, slots)
                self.assertEqual(
                    (remaining["conditional_upper"], remaining["field"]),
                    ("1/25", "ABSTAIN"),
                )
                loss = returns.inspect([*lost, slots[0][1 - k]], slots)
                self.assertEqual(loss["fewest_pre_event_repairs"], 1)
                self.assertEqual(loss["conditional_upper"], "1")

    def test_count_and_loss(self):
        for n in range(1, 5):
            pairs = returns.options("density", n)
            names = [v for pair in pairs for v in pair]
            complete = 0
            loss = Q(0)
            p = Q(1, 20)
            for state in product((False, True), repeat=2 * n):
                missing = [v for v, k in zip(names, state, strict=True) if k]
                ok = not returns.inspect(missing, pairs)["empty_pairs"]
                complete += int(ok)
                if not ok:
                    loss += p ** len(missing) * (1 - p) ** (2 * n - len(missing))
            self.assertEqual(complete, 3**n)
            self.assertEqual(loss, returns.any_hole(n, p))
        self.assertEqual(returns.fixed(Q(1, 400)), Q(53, 1250))
        self.assertEqual(returns.fixed(Q(1, 96)), Q(1, 20))
        self.assertGreater(returns.fixed(Q(1, 95)), Q(1, 20))
        self.assertEqual(returns.any_hole(116, Q(1)), 1)
        self.assertEqual(returns.any_hole(116, Q(0)), 0)
        for x in (Q(-1), Q(2), 0.05, True):
            with self.assertRaises(ValueError):
                returns.fixed(x)


if __name__ == "__main__":
    unittest.main()
