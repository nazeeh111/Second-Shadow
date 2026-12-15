"""Do not conflate the kinematic, density-limited or observed cases."""

import json
import unittest
from fractions import Fraction as Q
from unittest.mock import patch

from . import check as c


class Density(unittest.TestCase):
    def test_minima(self):
        report = c.verify(*c.get())
        self.assertEqual(report, json.loads((c.HERE / "proof.json").read_bytes()))
        self.assertEqual((report["minimum"], report["single_loss_minimum"]), (111, 222))
        self.assertEqual(report["mixed_substitution"], "not certified")
        self.assertEqual(report["field"], "ABSTAIN")
        self.assertEqual(report["observations"], 0)

    def test_branch_accounting(self):
        rows = c.support()
        self.assertEqual([q["branch"] for q in rows], [1, 1, 2, 2])
        for v in rows:
            self.assertEqual(
                v["support"], "empty" if v["hours"][0] == "7.058" else "nonempty"
            )
            if "example" in v:
                s, k, t = map(Q, v["example"])
                d = c.rho(s, k, t * 3600)
                self.assertTrue(800 <= d.lo <= d.hi <= 5500)

    def test_bad_parameters(self):
        y = [Q(j, 10**6) for j in c.get()[1]["witness_heights_mm"]]
        with (
            patch.object(c, "SEPARATION", Q("4.95")),
            self.assertRaisesRegex(ValueError, "density"),
        ):
            c.pack(y)
        with (
            patch.object(c, "AMPLITUDE", Q("94.72")),
            self.assertRaisesRegex(ValueError, "radius"),
        ):
            c.support()
        y[19] = y[18] + Q("1.9")
        with self.assertRaisesRegex(ValueError, "witnesses"):
            c.pack(y)

    def test_retained_scope(self):
        event, cert, table = c.get()
        for doc in (
            {**cert, "field": "EXCLUDE"},
            {**cert, "observations": 222},
            {**cert, "simulation": False},
        ):
            with self.assertRaisesRegex(ValueError, "scope"):
                c.verify(event, doc, table)
        with self.assertRaisesRegex(ValueError, "scope"):
            c.verify(event, cert, table.replace(b"DA001", b"DA000"))
