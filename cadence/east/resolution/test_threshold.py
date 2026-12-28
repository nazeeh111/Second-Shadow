"""Tests for continuous leads and hypothetical lower bounds."""

import copy
import json
import unittest
from fractions import Fraction as F

from . import certify, check, solve, threshold


class Thresholds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(threshold.FILE.read_bytes())

    def test_global_bounds(self):
        certify.verify(threshold.FILE.read_bytes())
        self.assertEqual(threshold.report(), self.base)
        limits = self.base["limits_by_extra_gap_m"]
        self.assertEqual(
            limits["expanded"]["1600"]["infimum_mm"], [270611706, 270611707]
        )
        self.assertEqual(limits["central"]["0"]["infimum_mm"], [79659099, 79659100])
        for tag, value in limits.items():
            self.assertLess(value["0"]["infimum_mm"][1], value["1600"]["infimum_mm"][0])
            for record in value.values():
                self.assertEqual(
                    len(record["compatible_at_threshold"]),
                    4 if tag == "expanded" else 14,
                )

    def test_strict_and_empty(self):
        # Pairs outside the family cannot supply a vacuous guarantee.
        for wide in (False, True):
            table = solve.cases(solve.fixed(), wide)
            upper = int(max(x[0][1] * x[2] for x in table.values())) + 1
            test = solve.experiment(table, upper, F(0))["groups"]["all"]
            self.assertIsNone(test["windows"])
            self.assertFalse(test["compatible"])
            self.assertFalse(test["all_retained"])

    def test_bad_claims(self):
        for what in ("lost", "numerical", "time", "model", "approval", "boolean"):
            case = copy.deepcopy(self.base)
            row = case["limits_by_extra_gap_m"]["expanded"]["1600"]
            if what == "lost":
                del case["limits_by_extra_gap_m"]["central"]["0"]
            elif what == "numerical":
                row["infimum_mm"] = [x - 1 for x in row["infimum_mm"]]
            elif what == "time":
                row["witness_lead_s"] += 1
            elif what == "model":
                row["compatible_at_threshold"].remove("GM3.2")
            elif what == "approval":
                case["decision"] = "EXCLUDE"
            else:
                row["strict_lower"] = 1
            with self.assertRaises(ValueError):
                certify.verify(certify.canonical(case))

    def test_everywhere_obstruction_despite_exact_epoch(self):
        # Stronger than the plan for this auxiliary no-filter argument.
        # A central large branch can overlap even with exact epoch,
        # for every measurement lead with all branches still compatible.
        for wide in (False, True):
            family = check.models(check.sources(), wide)
            self.assertLess(min(v[0] for v in family.values()), 76**2)
        A2, H2, p, q = check.models(check.sources(), False)["GM1.2"]
        self.assertEqual(p, q)
        self.assertFalse(check.supports(A2, H2, 76, F(0), F(1200) / p))
