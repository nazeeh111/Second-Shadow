"""Physics, statistical inversion, recording gates and end-to-end sensitivity tests."""

import json
from math import comb
from unittest import TestCase, main

from optics import HERE, IMPACTS, Profile, read
from recovery import lower
from rehearse import COLUMNS, GATES, Ineligible, prepare, study


def rows(d=22500, step=25000, edits=None, end=241_000_000):
    yield COLUMNS
    for i, t in enumerate(range(0, end + step, step)):
        row = [str(t), str(d), "5000", "1000", "90", "ok"]
        for index, value in (edits or {}).get(i, {}).items():
            row[index] = value
        yield row


class Gate(TestCase):
    def test_endpoints(self):
        for d, step in [(22500, 25000), (25000, 25000), (20000, 20000)]:
            summary, t, e, y = prepare(rows(d, step))
            self.assertEqual((t[0], t[-1]), (0, 241))
            self.assertEqual(set(e), {d / 1e6})
            self.assertGreaterEqual(summary["min_duty_ppm"], 900000)
            self.assertEqual(len(y), summary["frames"])

    def test_insufficient_duty(self):
        with self.assertRaisesRegex(Ineligible, "90 percent"):
            prepare(rows(20000))
        with self.assertRaisesRegex(Ineligible, "90 percent"):
            prepare(rows(edits={120: {1: "22499"}}))

    def test_missing_or_bad(self):
        faults = [
            {0: "25000"},
            {0: "50001"},
            {1: "25001"},
            {2: "5001"},
            {2: "-1"},
            {3: "NaN"},
            {3: "-1"},
            {3: "inf"},
            {4: "0"},
            {4: "101"},
            {5: "cloud"},
            {5: "missing"},
            {5: "unresolved"},
            {5: ""},
        ]
        for edit in faults:
            with self.subTest(edit=edit), self.assertRaises(Ineligible):
                prepare(rows(edits={2: edit}))

    def test_short_or_foreign(self):
        with self.assertRaises(Ineligible):
            prepare(rows(end=240_975_000))
        with self.assertRaises(Ineligible):
            prepare(iter([COLUMNS + ["observer"]]))
        with self.assertRaises(Ineligible):
            prepare(iter([]))

    def test_conditional_does_not_promote(self):
        self.assertEqual(
            GATES,
            {"field": "ABSTAIN", "field_credit": False, "injection_attestation": False},
        )
        _, t, e, y = prepare(rows())
        result = study(t, e, y, read(2)[1], 1, 55, 20)
        self.assertFalse(result["blank_alarm"])
        self.assertEqual(len(result["rates"]), 12)
        self.assertEqual(result["bonferroni_cells"], 240)
        self.assertEqual(sum(r["hits"] for r in result["rates"]), 12)
        self.assertLess(max(r["lower_ppm"] for r in result["rates"]), 1000)

    def test_blank_alarm_retained(self):
        _, t, e, y = prepare(rows())
        y[1400:1410] = [0.0] * 10
        result = study(t, e, y, read(2)[1], 1, 55, 1)
        self.assertTrue(result["blank_alarm"])
        self.assertEqual(result["review"], "REVIEW BLANK")
        self.assertLess(sum(r["hits"] for r in result["rates"]), 12)


class Physics(TestCase):
    def test_grid(self):
        for f in [1, 2]:
            probes, curves = read(f)
            self.assertEqual(len(probes), 12)
            for (wave, r), v in probes.items():
                if not r:
                    self.assertAlmostEqual(v, 1, places=10)
            self.assertEqual(set(curves), set(IMPACTS))
            for profile in curves.values():
                for t in [0, 0.001, 0.1, 0.3, 1, 2.01]:
                    self.assertAlmostEqual(
                        profile(t, 0.023), profile(-t, 0.023), places=10
                    )
                self.assertEqual(profile(3, 1), 0)
                with self.assertRaises(ValueError):
                    profile(0.1, 0)
        with self.assertRaises(ValueError):
            Profile([0] * 200, 2)

    def test_integer_endpoint(self):
        d = 10**6
        for n in [1, 7, 25, 256]:
            for k in {0, 1, n // 2, n - 1, n}:
                bound = lower(k, n, 24)
                if k == 0:
                    self.assertEqual(bound, 0)
                    continue

                def scaled(p, k=k, n=n):
                    return 480 * sum(
                        comb(n, i) * p**i * (d - p) ** (n - i) for i in range(k, n + 1)
                    )

                self.assertLessEqual(scaled(bound), d**n)
                self.assertGreater(scaled(bound + 1), d**n)
        self.assertLess(lower(256, 256, 24), 990000)
        self.assertGreaterEqual(lower(1024, 1024, 12), 990000)

    def test_accounting(self):
        results = json.loads((HERE / "sensitivity.json").read_text())
        self.assertEqual(results["field"], "ABSTAIN")
        self.assertEqual(len(results["paired"]), 12)
        self.assertEqual(sum(v["blocks"] for v in results["blanks"].values()), 13)
        for row in results["paired"]:
            self.assertEqual(row["circle"] - row["strip"], row["gain"] - row["loss"])
            self.assertGreaterEqual(
                row["refinement_flip"], abs(row["circle"] - row["fine"])
            )
            for model in ["strip", "circle"]:
                self.assertEqual(row[model + "_lower_ppm"], lower(row[model], 256, 24))


if __name__ == "__main__":
    main()
