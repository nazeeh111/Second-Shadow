"""Check the 241-second gate before inspecting any stellar signal."""

import unittest
from decimal import Decimal

from . import screen as s


def sample(t):
    return (t, 1, 0, 31000, 55001)


class Cadence(unittest.TestCase):
    def test_actual_inventory(self):
        _, desc = s.inventory()
        self.assertEqual(
            (len(desc), sum(x["rows"] for x in desc.values())), (11, 12858324)
        )
        self.assertTrue(
            all((x["size"], x["offset"]) == (212, 264) for x in desc.values())
        )

    def test_endpoints_and_tail(self):
        for period in (25_000, 50_000, 100_000, 100_001):
            total = 1 + (s.WINDOW + period - 1) // period
            a = [sample(period * k) for k in range(total + 17)]
            result = s.screen(a)
            self.assertEqual((result["tail"], result["full"]), (17, 1))
            self.assertEqual(len(result["eligible"]), int(period <= 100000))
            if result["eligible"]:
                self.assertEqual(
                    result["eligible"][0][-1], "fast" if period == 25_000 else "slow"
                )

    def test_bad_rows(self):
        baseline = [sample(25_000 * k) for k in range(9641)]
        for value, key in [
            ((0, 1, 0, 30000, 55001), "sky"),
            ((0, 1, 0, 31000, 55000), "ring"),
            ((0, 2, 0, 31000, 55001), "bin"),
            ((0, 1, 1, 31000, 55001), "flag"),
            ((None, 1, 0, 31000, 55001), "missing"),
            (sample(-75001), "interval"),
            (sample(1), "short"),
        ]:
            with self.subTest(key=key):
                state = s.screen([value] + baseline[1:])
                self.assertFalse(state["eligible"])
                self.assertEqual(state["failures"][key], 1)
        a = s.screen([sample(-1)] + baseline[1:])
        self.assertEqual(a["eligible"][0][-1], "slow")

    def test_disjoint(self):
        t = [sample(100000 * k) for k in range(2411)]
        self.assertEqual(len(s.screen(t + t)["eligible"]), 2)
        probe = t[:-1] + [(0, 0, 1, None, None)]
        failures = s.screen(probe)["failures"]
        self.assertEqual(
            set(failures),
            {"short", "flag", "sky", "ring", "interval", "bin", "missing"},
        )

    def test_ignore_photometry(self):
        raw = b"0.025000\xff31000550010100"
        columns = {
            1: slice(0, 8),
            7: slice(9, 14),
            8: slice(14, 19),
            14: slice(19, 21),
            15: slice(21, 23),
        }

        def read(row, flag=None):
            banned = {i: set() for i in columns}
            if flag:
                banned[flag] = {Decimal(31000)}
            return next(
                s.unpack(
                    row * 2, {"rows": 2, "size": len(row), "offset": 0}, columns, banned
                )
            )

        self.assertEqual(read(raw), sample(25000))
        self.assertIsNone(read(raw, 7)[3])
        self.assertIsNone(read(raw.replace(b"55001", b"  NaN"))[4])
        self.assertIsNone(read(raw.replace(b"0.025000", b".0000001"))[0])
