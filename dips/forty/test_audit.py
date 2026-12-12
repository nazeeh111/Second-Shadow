"""Mutate published outcomes without decoding or rerunning any detector."""

import json
import math
import unittest

from audit import HERE, check, perfect_need, tail_below


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((HERE / "results.json").read_bytes())
        self.cell = self.record["pairs"][0]

    def reject(self, why):
        with self.assertRaisesRegex(ValueError, why):
            check(self.record)

    def test_record_and_scope(self):
        self.assertEqual(check(self.record), 0)
        self.record["field_credit"] = True
        self.reject("evidence")

    def test_unrecorded_block(self):
        self.record["windows"]["241"]["eligible"].append(3)
        self.reject("blocks")

    def test_blank_control(self):
        self.record["windows"]["20"]["control_alarms"] = []
        self.reject("control")

    def test_duplicate(self):
        self.record["pairs"][1] = self.cell
        self.reject("duplicate")

    def test_silent_omission(self):
        self.record["pairs"].pop()
        self.reject("omitted")

    def test_swapped_bit_with_same_total(self):
        before = self.cell["additive"]["mask"]
        mask = int(before, 16)
        ones = mask & -mask
        zeroes = (~mask) & (mask + 1)
        self.cell["additive"]["mask"] = f"{mask ^ ones ^ zeroes:0{len(before)}x}"
        self.reject("paired")

    def test_wrong_lower_bound(self):
        self.cell["counts"]["lower_ppm"] += 1
        self.reject("limit")

    def test_impossible_sample_size(self):
        self.cell["n"] += 1
        self.reject("denominator")

    def test_flawless_limit(self):
        self.assertTrue(tail_below(256, 256, 976172))
        self.assertFalse(tail_below(256, 256, 976173))
        for cells in (1, 6, 12, 24, 40, 108, 216):
            self.assertEqual(
                perfect_need(cells), math.ceil(math.log(0.05 / cells) / math.log(0.99))
            )
        self.assertEqual([perfect_need(24, k) for k in range(3)], [615, 838, 1031])
        for z in (True, -1, 0, 0.4):
            with self.assertRaises(ValueError):
                perfect_need(z)


if __name__ == "__main__":
    unittest.main()
