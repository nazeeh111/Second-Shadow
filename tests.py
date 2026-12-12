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
