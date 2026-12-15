"""Protect geometry, conditional probabilities and optimization against false credit."""

import csv
import io
import json
import unittest
from fractions import Fraction as Q
from itertools import combinations, product
from math import comb

from . import check, masks, mixed
from .model import track


def covered(keys, n):
    # A mixed state can cross an interface exactly when the two ends have
    # a common working meridian. Construct the connected sequence directly.
    previous = set()
    for j in range(1, n + 1):
        available = {row for row in "AB" if f"C{row}{j:03d}" in keys}
        if not available or (j > 1 and not previous & available):
            return False
        previous = available
    return True


class Return(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        event, _, raw = check.read()
        cls.project = staticmethod(track(event)[0])
        cls.positions = {s["ID"]: s for s in csv.DictReader(io.StringIO(raw.decode()))}
        cls.records = mixed.slots((check.HERE / "gaps.csv").read_bytes())

    def test_circular_gap(self):
        for index in (0, 1, 112, 113, 224, 225, 226, 227, 450, 451):
            record = self.records[index]
            self.assertGreater(mixed.certify(record, self.positions, self.project), 0)
        forced = dict(self.records[0], shift_mm="0")
        with self.assertRaisesRegex(ValueError, "not a gap"):
            mixed.certify(forced, self.positions, self.project)
        for name, val in (
            ("hours", "7.05"),
            ("shift_mm", "10000001"),
            ("q_mm", "97000000"),
            ("attempt", "2"),
            ("status", "failed"),
        ):
            with self.assertRaises(ValueError):
                mixed.orbit({**self.records[1], name: val})

    def test_inventory(self):
        raw = (check.HERE / "gaps.csv").read_bytes()
        for bad in (raw[:-128], raw.replace(b"CA001", b"CB001", 1)):
            with self.assertRaises(ValueError):
                mixed.slots(bad)

    def test_dp_and_matching(self):
        for n in range(1, 6):
            ids = masks.cams(n)
            count = [0] * (n + 1)
            for bits in product((0, 1), repeat=2 * n):
                lost = [name for name, bit in zip(ids, bits, strict=True) if bit]
                active = set(ids) - set(lost)
                d = masks.inspect(lost, n)
                good = covered(active, n)
                self.assertEqual(good, d["conditional_upper"] == "1/25")
                if good:
                    count[len(lost)] += 1
                paid = d["simulated_pre_event_repair"]
                self.assertTrue(
                    set(paid) <= set(lost) and covered(active | set(paid), n)
                )
                if paid:
                    self.assertFalse(
                        any(
                            covered(active | set(group), n)
                            for group in combinations(lost, len(paid) - 1)
                        )
                    )
            self.assertEqual(count, masks.polynomial(n))

    def test_all_sizes(self):
        masks.confirm()
        d = json.loads((check.HERE / "masks.json").read_bytes())
        # Classify j losses by runs of consecutive missing positions.
        for j, count in enumerate(d["sufficient_by_losses"]):
            expected = (
                1
                if not j
                else sum(
                    2**r * comb(j - 1, r - 1) * comb(115 - j, r)
                    for r in range(1, min(j, 115 - j) + 1)
                )
            )
            self.assertEqual(count, expected)
        self.assertEqual(d["two_losses_tested"], comb(228, 2))
        self.assertEqual(d["two_losses_insufficient"], 340)
        self.assertEqual(d["two_losses_sufficient"], 25538)
        self.assertEqual(d["complete"], 52260531008463579965807666117220432733918759)
        self.assertEqual(d["all"], 4**114)
        # Another recurrence for weighted masks, without polynomial tallies.
        x, y = 0, 1
        for _ in range(114):
            x, y = 19 * (x + y), 361 * (2 * x + y)
        self.assertEqual(
            Q(d["independent"]["any_state_uncovered"]), 1 - Q(2 * x + y, 400**114)
        )
        self.assertEqual(d["independent"]["any_state_uncovered_floor_ppm"], 540595)
        self.assertEqual(masks.forecast(Q(1, 96)), Q(1, 20))
        self.assertGreater(masks.forecast(Q(1, 95)), Q(1, 20))
        self.assertEqual(masks.forecast(Q(1, 400)), Q(53, 1250))
        self.assertEqual(masks.forecast(Q(1, 20)), Q(11, 125))

    def test_invalid(self):
        for bad in (["CB001", "CB001"], ["CA0"], ["A-89"], ["CA115"]):
            with self.assertRaises(ValueError):
                masks.inspect(bad)
        with self.assertRaises(ValueError):
            masks.check_repair(
                [("a", "b"), ("a", "c")], ["b", "c"], [["a", "b"], ["a", "c"]]
            )
        with self.assertRaises(ValueError):
            masks.check_repair([("a", "b")], ["c"], [["a", "b"]])
        for value in (-1, 2, 0.05, Q(101, 100)):
            with self.assertRaises(ValueError):
                masks.forecast(value)
