"""Distinguish phase, pitch and grid restrictions for the same synthetic bands."""

import json
import unittest
from fractions import Fraction as Q

from . import certify_uniform as reader
from . import study, uniform


def load():
    return json.loads((study.HERE / "spacing.json").read_bytes())


class Controls(unittest.TestCase):
    def test_replay_and_budget(self):
        raw = (study.HERE / "spacing.json").read_bytes()
        self.assertEqual(raw, study.encoded(uniform.build()))
        self.assertEqual(reader.verify(raw), 6149)
        doc = load()
        self.assertEqual(doc["field"], "ABSTAIN")
        self.assertEqual(doc["exclusions"], [])
        for k, g in doc["budgets"].items():
            for name in ("original", "dense"):
                for method in ("uniform", "uniform_mean"):
                    row = g[name][method]["array"]
                    self.assertEqual(row["simulated_upper_percent"], 100)
                    self.assertEqual(len(row["positions_km"]), int(k))
            self.assertEqual(Q(g["real"]["mean_hit"]), Q(2870809, 4000000))

    def test_mean_tie_requires_two_hit_criterion(self):
        item = load()["budgets"]["6"]
        for domain, count in (("original", 6), ("dense", 12)):
            choice = item[domain]["uniform_mean"]
            self.assertEqual(
                (choice["first_ties"], choice["second_ties"], choice["ties"]),
                (count, 1, 1),
            )
        other = tuple(k * reader.UN for k in range(-91, -85))
        _, avg, two, _ = reader.integrate(study.source()["design_outer_mm"], other)
        self.assertEqual(avg, Q(1, 2))
        self.assertLess(two, Q(1, 2))
        self.assertEqual(item["dense"]["uniform_mean"]["array"]["mean_two"], "1/2")

    def test_intermediate_holes_change_the_comparison(self):
        doc = load()
        candidate = [-91, -59, -27, 5, 37, 69]
        self.assertEqual(
            set(candidate) - set(doc["candidate_grid_km"]), {-59, -27, 5, 37}
        )
        bands = study.source()["design_outer_mm"]
        minimum = reader.integrate(bands, tuple(x * reader.UN for x in candidate))[0]
        self.assertGreater(minimum, 0)
        six = doc["budgets"]["6"]
        self.assertEqual(
            min(map(Q, six["original"]["uniform"]["array"]["mode_hit"])), 0
        )
        self.assertGreaterEqual(
            min(map(Q, six["dense"]["uniform"]["array"]["mode_hit"])), minimum
        )
        self.assertLess(Q(six["dense"]["uniform"]["array"]["mean_hit"]), Q(1, 2))

    def test_no_loss_is_not_double_coverage(self):
        bands = study.source()["design_outer_mm"]
        for grid in ("dense", "real"):
            one = load()["minimum"]["intact"][grid]
            sites = [
                one["start_mm"] + j * one["step_mm"] for j in range(one["minimum"])
            ]
            self.assertTrue(reader.covers(bands, sites))
            self.assertFalse(reader.covers(bands, sites[1:]))
            two = load()["minimum"]["one_loss"][grid]
            sites = [
                two["start_mm"] + j * two["step_mm"] for j in range(two["minimum"])
            ]
            self.assertTrue(reader.covers(bands, sites[1:]))
            self.assertFalse(reader.covers(bands, sites[2:]))

    def test_every_reported_comparison(self):
        table = load()["budgets"]
        lines = (study.HERE / "spacing.md").read_text().splitlines()

        def percentage(q):
            if q == Q(2870809, 4000000):
                return "71.770225"
            a, b = divmod(round(q * 1000000), 10000)
            return f"{a}.{b:04d}" if b else str(a)

        def pair(item):
            low = min(map(Q, item["mode_hit"]))
            return percentage(low) + " / " + percentage(Q(item["mean_hit"]))

        answers = []
        for g in table.values():
            subset = [
                pair(g[domain][method]["array"])
                for domain in ("original", "dense")
                for method in ("uniform", "uniform_mean")
            ]
            subset += [
                pair(g["real"]),
                pair(g["free_controls"]["Arrokoth_adaptation"]),
                pair(g["free_controls"]["minimax"]),
            ]
            self.assertEqual(
                g["free_controls"]["minimax"], g["free_controls"]["detection_first"]
            )
            answers.append(subset)
        selected = [
            x.split("|")[2:4]
            for x in lines
            if x.startswith("| ") and " / " in x and "Five," not in x
        ]
        self.assertEqual(
            [[s.strip() for s in pair] for pair in selected],
            [
                [f"**{x}**" if j == 4 else x for x in col]
                for j, col in enumerate(zip(*answers, strict=True))
            ],
        )

    def test_changed_spacing_or_credit(self):
        for case in ("under", "noninteger", "field", "fixed", "mean", "rows"):
            data = load()
            if case == "under":
                data["minimum"]["one_loss"]["real"]["minimum"] -= 1
            elif case == "noninteger":
                data["minimum"]["intact"]["dense"]["start_mm"] += 1
            elif case == "field":
                data["exclusions"] = ["example"]
            elif case == "fixed":
                data["budgets"]["5"]["real"]["progression_mm"][1] = "99"
            elif case == "mean":
                data["budgets"]["6"]["dense"]["uniform_mean"]["array"]["mean_hit"] = "1"
            else:
                data["budgets"]["6"]["original"]["eligible"] = 1
            with self.subTest(case=case), self.assertRaises(ValueError):
                reader.verify(study.encoded(data))


if __name__ == "__main__":
    unittest.main()
