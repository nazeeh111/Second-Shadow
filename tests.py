import csv
import json
import tempfile
import unittest

from checker import verify
from geometry import local
from planner import base, grid, minimum, replay, uncovered


class Tests(unittest.TestCase):
    def test_conservative_arcs(self):
        from checker import contained
        from planner import hidden

        row = hidden(19.7, 4.30, 104.78, 14.27)
        self.assertEqual(row["uniform_lower"], 0.06041677611141)
        self.assertTrue(contained(row))
        self.assertFalse(contained(row | {"uniform_lower": 0.06041677611142}))
        with self.assertRaises(ValueError):
            hidden(19.7, 4.30, 40, 14.27)

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(dir=base)
        self.addCleanup(self.tmp.close)
        self.path = base / self.tmp.name
        with (base / "sites.csv").open() as f:
            self.sites = {r["ID"]: r for r in csv.DictReader(f)}

    def trial(self, ys, extra=None, move=False):
        with self.path.open("w") as f:
            f.write((base / "coverage.csv").read_text().splitlines()[0] + "\n")
            for y in ys:
                s = self.sites[f"A{y:+d}"]
                lat = 49.14258 if move and y == -89 else s["lat_N"]
                f.write(
                    f"{s['ID']},null,{lat},8,0,-137,105,.025,.003,12,yes,yes,yes,yes\n"
                )
            if extra:
                f.write(extra + "\n")
        r = replay(self.path)
        self.assertEqual(r["field"], "ABSTAIN")
        return r

    def test_veto(self):
        verify(base / "certificate.json")
        for key in ("witness", "site", "outcome", "branch", "score"):
            c = json.loads((base / "certificate.json").read_text())
            if key == "witness":
                c["edge_on_bounds"]["GM2.1"]["uniform_lower"] = 0.05
            if key == "site":
                c["hypothetical"]["layout"][0] += 0.1
            if key == "outcome":
                c["field"] = "REJECT"
            if key == "branch":
                del c["edge_on_bounds"]["GM4.2"]
            if key == "score":
                c["hypothetical"]["budgets"]["6"]["minimax"]["mean_hit"] = 1
            self.path.write_text(json.dumps(c))
            with self.assertRaises(ValueError):
                verify(self.path)

    def test_real_gaps(self):
        plan = minimum(grid)
        self.assertFalse(uncovered(plan, 1))
        for y in plan:
            self.assertTrue(uncovered(set(plan) - {y}, 1))
        self.assertEqual(self.trial(plan, move=True)["conditional_bound"], 1)
        self.assertEqual(self.trial(plan)["conditional_bound"], 1)
        self.assertIsNone(minimum([]))

    def test_qc(self):
        self.assertEqual(self.trial([], "A-91,cloud")["usable_offsets"], [])
        self.assertEqual(self.trial([])["conditional_bound"], 1)
        self.assertEqual(self.trial(grid)["conditional_bound"], 0.04)
        for extra in [
            "B+73,candidate",
            "B-91,null,49.11,8.25,0,-137,105,.025,.003,12,yes,yes,no,yes",
        ]:
            self.assertEqual(self.trial(grid, extra)["conditional_bound"], 1)
        self.assertEqual(
            self.trial(
                [], "A-91,null,49.12179,8,0,-137,0,.025,.003,12,yes,yes,yes,yes"
            )["usable_offsets"],
            [],
        )

    def test_duplicates_and_unknown_fields(self):
        raw = (base / "certificate.json").read_text()
        for change in ['"field":"REJECT",', '"unvalidated_result":"REJECT",']:
            self.path.write_text("{" + change + raw[1:])
            with self.assertRaises(ValueError):
                verify(self.path)

    def test_private_detail_stays_paired_across_row_and_transect_order(self):
        station = self.sites["B-89"]
        backup = f"B-89,null,{station['lat_N']},{station['lon_E']},0,-136.2,104.8,.025,.005,10,yes,yes,yes,yes"
        first = self.trial(grid, backup)
        reverse = self.trial(reversed(grid), backup)
        self.assertEqual(first, reverse)
        checks = [
            item for item in reverse["station_checks"] if item["status"] == "credited"
        ]
        self.assertEqual(len(checks), len(grid) + 1)
        for detail, offset, actual in zip(
            checks, reverse["usable_offsets"], reverse["projected_km"], strict=True
        ):
            row = self.sites[detail["id"]]
            self.assertEqual(offset, int(row["offset_km"]))
            self.assertEqual(actual, local(float(row["lat_N"]), float(row["lon_E"]))[1])
            self.assertLessEqual(abs(actual - offset), 0.05)

    def test_decimal_cutoffs_do_not_round_a_shortfall_into_coverage(self):
        self.trial(grid)
        lines = self.path.read_text().splitlines()
        fields = lines[0].split(",")
        i = next(i for i, line in enumerate(lines) if line.startswith("A-89,"))
        for key, value in {
            "max_frame_s": "0.025000000000000001",
            "max_clock_s": "0.0050000000000000001",
            "snr": "9.9999999999999999",
            "start_s_CA": "-136.19999999999999999",
            "end_s_CA": "104.79999999999999999",
        }.items():
            with self.subTest(field=key):
                row = lines[i].split(",")
                row[fields.index(key)] = value
                changed = lines[:i] + [",".join(row)] + lines[i + 1 :]
                self.path.write_text("\ufeff" + "\n".join(changed) + "\n")
                result = replay(self.path)
                self.assertEqual(result["conditional_bound"], 1)
                self.assertEqual(result["field"], "ABSTAIN")
                affected = next(
                    r for r in result["station_checks"] if r["id"] == "A-89"
                )
                self.assertEqual(affected["status"], "discarded")
                self.assertEqual(len(affected["reasons"]), 1)

    def test_frozen_utc_bracket(self):
        from planner import START, END
        from decimal import Decimal

        self.assertEqual((START, END), (Decimal("-136.2"), Decimal("104.8")))
        self.trial(grid)
        text = self.path.read_text()
        for start, end, expected in [
            ("-136.2", "104.8", 0.04),
            ("-136", "104", 1),
            ("-136", "105", 1),
            ("-137", "104", 1),
        ]:
            self.path.write_text(text.replace(",-137,105,", f",{start},{end},"))
            result = replay(self.path)
            self.assertEqual(result["conditional_bound"], expected)
            self.assertEqual(result["field"], "ABSTAIN")

    def test_default_output_and_errors_protect_local_returns(self):
        import subprocess
        import sys

        def command():
            return subprocess.run(
                [sys.executable, base / "planner.py", self.path],
                capture_output=True,
                text=True,
            )

        self.trial([-89])
        original = self.path.read_text()
        result = command()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["usable_count"], 1)
        self.assertNotIn("A-89", result.stdout)
        self.assertNotIn("station_checks", result.stdout)
        invalid = original.replace(".025", "private-test-marker")
        self.path.write_text(invalid)
        result = command()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("max_frame_s", result.stderr)
        self.assertIn("line 2", result.stderr)
        for value in ("A-89", "private-test-marker", str(self.path), "Traceback"):
            self.assertNotIn(value, result.stderr)
        self.assertEqual(self.path.read_text(), invalid)

    def test_malformed_numeric_cell_cannot_complete_the_simulated_grid(self):
        import subprocess
        import sys
        from planner import NUMBERS, ReturnError

        self.trial(grid)
        lines = self.path.read_text().splitlines()
        header = lines[0].split(",")
        i = next(i for i, line in enumerate(lines) if line.startswith("A-89,"))
        row = lines[i].split(",")

        def replace(key, value):
            edit = row.copy()
            edit[header.index(key)] = value
            changed = lines[:i] + [",".join(edit)] + lines[i + 1 :]
            self.path.write_text("\n".join(changed) + "\n")

        for value in ("10", "+1.0e+1"):
            replace("snr", value)
            result = replay(self.path)
            self.assertEqual(result["conditional_bound"], 0.04)
            self.assertEqual(result["field"], "ABSTAIN")
        for key in NUMBERS:
            replace(key, row[header.index(key)] + "_")
            with self.subTest(field=key), self.assertRaisesRegex(ReturnError, key):
                replay(self.path)
        for token in ("1__0", "__10__", "1_0_", "1_0", "1_.0e+1", "1e_1"):
            replace("snr", token)
            with self.subTest(token=token), self.assertRaisesRegex(ReturnError, "snr"):
                replay(self.path)
        replace("snr", "1__0")
        before = self.path.read_bytes()
        for args in (["planner.py"], ["-m", "comparison.selective", "--coverage"]):
            result = subprocess.run(
                [sys.executable, "-B", *args, self.path],
                cwd=base, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("snr", result.stderr)
            self.assertIn(f"line {i + 1}", result.stderr)
            for value in ("A-89", "1__0", str(self.path), "Traceback"):
                self.assertNotIn(value, result.stderr)
            self.assertEqual(self.path.read_bytes(), before)

    def test_report_schema(self):
        header = (base / "coverage.csv").read_text().strip()
        for text in [
            header + ",outcome",
            header + ",ambiguous",
            header.replace("outcome", "bad"),
            header + "\nA-89,null",
            header + "\nA-89,cloud" + "," * 16,
            header + "\nA-89,fault",
        ]:
            self.path.write_text(text + "\n")
            with self.assertRaises(ValueError):
                replay(self.path)
        self.assertEqual(
            self.trial([], "A-89,candidate")["action"],
            "REFER FOR INDEPENDENT REDUCTION",
        )

    def test_nested_schema_and_suboptimal_substitution(self):
        for case in ("field", "method", "bool"):
            c = json.loads((base / "certificate.json").read_text())
            h = c["hypothetical"]
            if case == "field":
                h["field"] = "REJECT"
            if case == "bool":
                c["density_check"]["worst_lower"] = True
            if case == "method":
                h["budgets"]["6"]["detection_first"] = h["budgets"]["6"]["uniform"]
            self.path.write_text(json.dumps(c))
            with self.assertRaises(ValueError):
                verify(self.path)

    def test_attrition(self):
        from attrition import run

        self.assertEqual(
            json.loads(json.dumps(run())),
            json.loads((base / "attrition.json").read_text()),
        )

    def test_known_event(self):
        import replay_event

        self.assertAlmostEqual(replay_event.replay(), 32.62, places=2)

    def test_continuous_edges(self):
        ideal = minimum(grid)
        for shift in [-0.0001, 0.0001]:
            for i in range(len(ideal)):
                moved = ideal.copy()
                moved[i] += shift
                self.assertTrue(uncovered(moved, 1))

    def test_round_trip(self):
        for row in self.sites.values():
            t, z, a = local(float(row["lat_N"]), float(row["lon_E"]))
            self.assertLess(abs(z - int(row["offset_km"])), 0.001)
            self.assertLess(abs(t - float(row["seconds_CA"])), 0.01)
            self.assertGreater(a, 59)


if __name__ == "__main__":
    unittest.main()
