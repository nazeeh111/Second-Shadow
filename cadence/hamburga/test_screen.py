"""Stress the angular and timing limits, data identity and abstention."""

import copy
import json
import unittest
from fractions import Fraction as Q

from . import check, horizons, screen
from .budget import budget


class Trial(unittest.TestCase):
    def test_contacts(self):
        # 30 degree contact cones at (1+k)/s = 1/2.
        self.assertEqual(screen.closest(90, (360, 360), 0)[0], 90)
        self.assertEqual(screen.closest(177, (360, 360), 2)[0], 0)
        self.assertEqual(screen.closest(192, (350, 371), 1)[0], Q(360 * 190, 371) - 180)
        self.assertEqual(screen.closest(200, (360, 410), 0)[0], 0)
        self.assertEqual(screen.closest(180, (360, 360), 0)[0], 0)
        self.assertEqual(screen.closest(1, (360, 360), 1)[0], 0)
        self.assertEqual(
            budget(90, (360, 360), 3, Q(1, 2), 30, 0)["geometry"], "UNRESOLVED"
        )
        self.assertEqual(
            budget(90, (360, 360), 3, Q(1, 2), 29, 0)["whole_seconds_certified"], 0
        )
        self.assertEqual(
            budget(90, (360, 360), 3, Q(1, 2), 0, 0)["whole_seconds_certified"], 14
        )
        self.assertIsNone(
            budget(180, (360, 360), 3, Q(1, 2), 0, 0)["whole_seconds_certified"]
        )

    def test_bad(self):
        for pair in [(2, 1), (0, 0), (4, -1), (4, 2)]:
            with self.assertRaises(ValueError):
                screen.shape(*pair)
        self.assertEqual(screen.classification([Q(1, 20)] * 2), "undecided")
        self.assertEqual(screen.classification([Q(1, 20), Q(51, 1000)]), "threshold")
        for text in ["{}", '{"error":"busy","result":""}', '{"result":"$$SOE$$EOE"}']:
            with self.assertRaises(ValueError):
                horizons.read(text)

    def test_counterfactual(self):
        doc = json.loads((screen.HERE / "screen.json").read_bytes())
        check.verify(doc)
        for path, change in [
            (("single", "1"), None),
            (("hypotheses", "signal", "wobble_period"), 24),
            (("pair", "AB", "wide", "box", "sufficient_caps"), [5, 30]),
            (("pair", "AC", "wide", "attained", "half_turn"), 11),
            (("station_deployment",), "TRAVEL"),
            (("pair", "AE"), None),
        ]:
            damaged = copy.deepcopy(doc)
            node = damaged
            for key in path[:-1]:
                node = node[key]
            if change is None:
                del node[path[-1]]
            else:
                node[path[-1]] = change
            with self.assertRaises(ValueError):
                check.verify(damaged)
        for drop in "ABCDE":
            safe = [
                k
                for k, v in doc["pair"].items()
                if drop not in k and 5 in v["wide"]["box"]["sufficient_caps"]
            ]
            self.assertEqual(safe, [] if drop in "AB" else ["AB"])

    def test_unfamiliar(self):
        for gap in (30, 91, 176, 200, 260, 540, 615, 915):
            for ends in ((360, 361), (252, 359), (437, 437)):
                for cap in (0, 4, 60):
                    result = budget(gap, ends, 8, Q(1, 4), cap, 4)
                    w = result["whole_seconds_certified"]
                    self.assertTrue(result["next_second_ruled_out"])
                    self.assertEqual(
                        result["geometry"] == "ONE WHOLE WINDOW CLEAR",
                        w is not None and w >= 4,
                    )
                    self.assertEqual(result["deployment"], "ABSTAIN")
