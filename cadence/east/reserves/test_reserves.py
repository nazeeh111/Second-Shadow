"""Fault injection for local decisions, proofs and the downloadable page."""

import base64
import copy
import hashlib
import json
import re
import unittest
from fractions import Fraction
from html.parser import HTMLParser
from itertools import chain, combinations
from math import inf

from ..two_images.array import MM, Coverage
from . import audit, page, study


class Planning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = study.source()
        cls.report = json.loads((study.HERE / "reserves.json").read_bytes())
        cls.model = Coverage(study.GRID, cls.doc["design_outer_mm"])
        cls.six = cls.doc["budgets"]["6"]["minimax"]["positions_km"]

    def test_mean_is_not_the_limit(self):
        five = self.doc["budgets"]["5"]["minimax"]["positions_km"]
        r = study.inspect(self.model, five, [])
        self.assertGreater(Fraction(r["now"]["mean_hit"]), Fraction(997, 1000))
        self.assertEqual(r["now"]["simulated_upper_percent"], 100)
        self.assertEqual(
            r["uncovered"],
            [
                {
                    "band": 1,
                    "edges_mm": [71 * MM, 71200843],
                    "edge_uncovered": [False, True],
                    "length_mm": 200843,
                }
            ],
        )
        self.assertEqual(r["field"], "ABSTAIN")
        self.assertEqual(r["confirmed_sites"], 0)

    def test_endpoint_and_missing_stations(self):
        live = [p for p in self.six if p != 68]
        out = study.inspect(self.model, live, [68])
        self.assertEqual(out["minimum_additions_km"], [67])
        self.assertEqual(
            out["uncovered"],
            [
                {
                    "band": 1,
                    "edges_mm": [67011784, 68 * MM],
                    "edge_uncovered": [True, False],
                    "length_mm": 988216,
                }
            ],
        )
        self.assertEqual(
            out["if_ready_before_first_exposure"]["simulated_upper_percent"], 4
        )
        trapped = study.inspect(self.model, live, [67, 68])
        self.assertEqual(trapped["now"], out["now"])
        self.assertIsNone(trapped["minimum_additions_km"])
        self.assertIsNone(trapped["if_ready_before_first_exposure"])
        self.assertEqual(
            study.inspect(self.model, self.six, [])["minimum_additions_km"], []
        )

    def test_merged_gaps_and_empty(self):
        empty = study.inspect(self.model, [], [])
        self.assertEqual(empty["now"]["mean_hit"], "0")
        self.assertEqual(len(empty["minimum_additions_km"]), 6)
        self.assertEqual(len(empty["uncovered"]), 2)
        self.assertEqual(empty["uncovered"][0]["edges_mm"], [-90298921, -85971216])
        self.assertTrue(all(all(x["edge_uncovered"]) for x in empty["uncovered"]))
        gap = study.inspect(self.model, [p for p in self.six if p != -88], [-88])
        self.assertEqual(gap["uncovered"][0]["edges_mm"], [-89 * MM, -87 * MM])
        self.assertEqual(gap["uncovered"][0]["edge_uncovered"], [False, False])

    def test_bad_states(self):
        for active, lost in [
            ([68, 68], []),
            ([68], [68]),
            ([], [72, 72]),
            ([], [73]),
            ([True], []),
            ([68.0], []),
            ([], ["68"]),
            ([inf], []),
        ]:
            with self.subTest(active=active, lost=lost), self.assertRaises(ValueError):
                study.inspect(self.model, active, lost)

    def test_every_six_site_loss_and_fault(self):
        for row in self.doc["losses"]:
            p = row["lost_km"]
            r = study.inspect(self.model, [x for x in self.six if x != p], [p])
            self.assertEqual(r["now"], row["after"])
            insert = r["minimum_additions_km"]
            self.assertEqual(len(insert), 1 if row["distinct_replacements_km"] else 2)
            if len(insert) == 1:
                self.assertEqual(insert, row["distinct_replacements_km"])
            self.assertNotIn(p, insert)
            self.assertEqual(
                r["if_ready_before_first_exposure"]["simulated_upper_percent"], 4
            )

    def test_full_grid_any_loss_and_second_loss(self):
        grid = list(study.GRID)
        for p in grid:
            sites = [s for s in grid if s != p]
            self.assertEqual(study.inspect(self.model, sites, [p])["uncovered"], [])
        for a, b in combinations(grid, 2):
            sites = [s for s in grid if s not in (a, b)]
            r = study.inspect(self.model, sites, [a, b])
            self.assertEqual(bool(r["uncovered"]), b - a == 1)

    def test_independent_masks_and_repair_minima(self):
        # Exhaustive dynamic-programming digest vs every constrained greedy result.
        cells = self.model.cells
        grid = list(study.GRID)
        subsets = [
            frozenset(study.GRID[j] for j in range(13) if m >> j & 1)
            for m in range(8192)
        ]
        lookup = {(i, x): frozenset((x, x + 1)) for i, x in cells}

        def full(active):
            return all(not active.isdisjoint(pair) for pair in lookup.values())

        oracle = json.loads((study.HERE / "audit.json").read_bytes())
        self.assertEqual(grid, self.report["grid_km"])
        seq = bytearray()
        for mask, blocked in enumerate(subsets):
            allowed = 8191 ^ mask
            active = allowed
            while True:
                now = subsets[active]
                extra = study.insertions(cells, now, blocked)
                if extra is None:
                    seq.append(255)
                else:
                    self.assertEqual(len(set(extra)), len(extra))
                    self.assertTrue(now.isdisjoint(extra) and blocked.isdisjoint(extra))
                    self.assertTrue(full(now.union(extra)))
                    seq.append(len(extra))
                if not active:
                    break
                active = (active - 1) & allowed
        self.assertEqual(len(seq), 3**13)
        self.assertEqual(hashlib.sha256(seq).hexdigest(), oracle["repair_bytes_sha256"])

    def test_mutated_frontier_and_reused_position(self):
        for mode in ("smaller", "lost", "field", "new observations"):
            changed = copy.deepcopy(self.report)
            front = changed["frontier"]
            if mode == "smaller":
                front[1]["minimum_active"] -= 1
            elif mode == "lost":
                resp = front[2]["response"][0]
                resp["activate_km"] = [resp["lost_km"]]
            elif mode == "field":
                changed["field"] = "GO"
            else:
                changed["confirmed_sites"] = True
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit.audit_report(self.doc, study.encoded(changed))

    def test_continuous_lower_and_constructive_upper(self):
        cover = copy.deepcopy(self.report["sensitivity"])
        sites = list(chain.from_iterable(cover["two_disjoint_covers_mm"]))
        self.assertEqual(len(set(sites)), 12)
        for p in sites:
            for a, b in self.doc["design_outer_mm"]:
                edge = a - MM
                for s in sorted(q for q in sites if q != p):
                    if s - MM <= edge:
                        edge = max(edge, s + MM)
                self.assertGreaterEqual(edge, b + MM)
        cover["separated_points_mm"][0][1] = cover["separated_points_mm"][0][0] + 2 * MM
        with self.assertRaises(ValueError):
            audit.check_continuous(self.doc, cover)

    def test_offline_scope_and_hashes(self):
        html = page.PAGE.read_text()
        self.assertEqual(html.encode(), page.render())

        class Resources(HTMLParser):
            def handle_starttag(self, tag, attrs):
                forbidden = {"src", "action", "style", "srcset", "formaction"}
                if any(
                    k in forbidden or k.startswith("on") or (k == "href" and tag != "a")
                    for k, _ in attrs
                ):
                    raise ValueError(f"Unexpected resource or inline handler on {tag}")

        parser = Resources()
        parser.feed(html)
        parser.close()
        for mutation in (
            '<script src="x">',
            '<img onerror="x">',
            '<link href="data:">',
        ):
            with self.assertRaises(ValueError):
                Resources().feed(mutation)
        self.assertNotRegex(
            html, r"\b(?:fetch|sendBeacon|localStorage|XMLHttpRequest|WebSocket)\b"
        )
        self.assertIn("connect-src 'none'", html)
        self.assertIn("Abstain from exclusion.", html)
        self.assertIn("Simulated miss bound", html)
        self.assertIn('id="tool" hidden', html)
        for tag in ("style", "script"):
            [code] = re.findall(f"<{tag}>(.*?)</{tag}>", html, re.DOTALL)
            value = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{value}'", html)
        payload, _ = page.data()
        self.assertEqual(payload["field"], "ABSTAIN")
        self.assertEqual(payload["presets"]["six"], self.six)
        self.assertEqual(
            payload["presets"]["eight"],
            self.report["frontier"][1]["initial"]["positions_km"],
        )


if __name__ == "__main__":
    unittest.main()
