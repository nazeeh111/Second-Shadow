import unittest
from copy import deepcopy

from . import maskcheck as m


class Audit(unittest.TestCase):
    def test_counts(self):
        masks, _ = m.inventory()
        self.assertEqual(
            sorted(len(x["eligible"]) for x in masks.values()),
            [0, 0, 0, 0, 0, 1, 1, 5, 7, 25, 48],
        )

    def test_reject_alterations(self):
        data = next(x for x in m.inventory()[0].values() if x["eligible"])
        for pos, val in [
            (0, data["full"]),
            (1, 0),
            (2, 100001),
            (3, 240999999),
            (4, "slow"),
        ]:
            changed = deepcopy(data)
            changed["eligible"][0][pos] = val
            with self.assertRaises(ValueError):
                m.membership(changed)
        changed = deepcopy(data)
        changed["eligible"] += changed["eligible"]
        self.assertRaises(ValueError, m.membership, changed)

    def test_median(self):
        self.assertEqual(m.histogram_median([1, 5, 7, None, 1, 3, 6]), (2, 2, 4, 2))
        self.assertEqual(m.histogram_median([0, 8, 10, 13]), (3, 2, 8, 0))
        self.assertRaises(ValueError, m.histogram_median, [2, None, 3])
