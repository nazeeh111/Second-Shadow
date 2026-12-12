import csv
import json
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from attrition import simulated

from .selective import FILE, exact, prove, returns

ROOT = Path(__file__).resolve().parents[1]


class Robustness(unittest.TestCase):
    def test_fixed_and_adaptive(self):
        self.assertEqual(exact(3, 2, False), F(494, 10000))
        self.assertEqual(exact(3, 2, True), F(591, 10000))
        self.assertEqual(exact(4, 2, True), F(494, 10000))
        self.assertEqual(exact(2, 1, False), F(397, 10000))
        self.assertEqual(exact(2, 1, True), F(494, 10000))
        self.assertEqual(exact(2, 2, True), F(1))

    def test_frozen_and_stricter_costs(self):
        d = prove()
        self.assertEqual(json.loads(FILE.read_bytes()), d)
        self.assertEqual(
            [v["stations"] for v in d["minima_with_reserves"]],
            [18, 40, 18, 40, 29, None, 40, None],
        )

    def test_anonymous_mask_and_missing_data(self):
        original = ROOT / "coverage.csv"
        self.assertEqual(returns(original, True)["minimum_simultaneous_coverage"], 0)
        with (ROOT / "sites.csv").open() as s:
            sites = {r["ID"]: r for r in csv.DictReader(s)}
        team = {f"{j}{x:+d}" for j in "AB" for x in [*range(-92, -83), *range(64, 75)]}
        (ROOT / ".work").mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=ROOT / ".work", suffix=".csv") as dest:
            path = Path(dest.name)
            simulated(sites, team, path)
            self.assertEqual(
                returns(path)["hypothetical_upper_percent"], {"1": 100, "2": 100}
            )
            self.assertEqual(
                returns(path, True)["hypothetical_upper_percent"], {"1": 4, "2": 5}
            )
            with path.open() as stream:
                table = list(csv.reader(stream))
            for change in ("lost", "cloud", "missing", "candidate", "ambiguous"):
                table[1][1] = change
                with path.open("w") as stream:
                    csv.writer(stream).writerows(table)
                out = returns(path, True)
                self.assertIs(out["field_credit"], False)
                self.assertEqual(out["field"], "ABSTAIN")
                self.assertEqual(out["usable_count"], 39)
                self.assertEqual(out["minimum_simultaneous_coverage"], 1)
                self.assertEqual(out["hypothetical_upper_percent"]["2"], 100)
                self.assertEqual(
                    out["hypothetical_upper_percent"]["1"],
                    100 if change in ("candidate", "ambiguous") else 4,
                )
                self.assertNotIn(table[1][0], json.dumps(out))
                self.assertNotIn(table[1][2], json.dumps(out))


if __name__ == "__main__":
    unittest.main()
