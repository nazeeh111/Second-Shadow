"""Verify the reader directly on binomial tails and the two real silent trials."""

import json
import math
import unittest

from . import audit as a
from . import overlap


class Recount(unittest.TestCase):
    def test_exact_tail(self):
        # Explicit sums at both ends, and symmetry through the central tie.
        m = a.F
        unit = m**a.N
        for p in (0, 13, m // 2, m - 1, m):
            for k in (0, 1, 2, 3, a.N - 2, a.N - 1, a.N):
                if k < 5:
                    expected = unit - sum(
                        math.comb(a.N, j) * p**j * (m - p) ** (a.N - j)
                        for j in range(k)
                    )
                else:
                    expected = sum(
                        math.comb(a.N, j) * p**j * (m - p) ** (a.N - j)
                        for j in range(k, a.N + 1)
                    )
                self.assertEqual(a.tail(p, k), expected)
        self.assertEqual(a.tail(m // 2, a.N // 2) + a.tail(m // 2, a.N // 2 + 1), unit)
        a.endpoint(1024, 990165)
        for bad in (990164, 990166):
            self.assertRaises(ValueError, a.endpoint, 1024, bad)

    def test_counterexample(self):
        group = json.loads((a.HERE / "answer-a.json").read_bytes())
        key = "u14_ctio_150cm_2200nm_counts-v-time_occult"
        v = group["recordings"][key]["controls"]["0"]
        a.check_sets(v)
        low, high = v["sets_us"][1][1]
        self.assertIn([79110000, 79670000, False, False], a.gaps(high))
        for t in (79355335, 79312231):
            self.assertFalse(a.contains(high, t, t))
            self.assertFalse(a.contains(low, t, t))
        for t in (79110000, 79670000):
            self.assertTrue(a.contains(high, t, t))
        high[0][1] -= 1
        with self.assertRaises(ValueError):
            a.check_sets(v)

    def test_disclosure(self):
        raw = (a.HERE / "overlap.json").read_bytes()
        doc = json.loads(raw)
        self.assertEqual(
            a.digest(raw),
            "1c383b9e07216e4ae7da7027d87d8e957ad1e80fec270700e431310816828ed5",
        )
        overlap.check(doc)
        matched = doc["comparison"]
        self.assertEqual(matched["distinct_normalized_blocks"], 69)
        self.assertEqual(len(matched["matching_printed_files"]), 1)
        self.assertEqual(
            matched["matching_normalized_blocks"], matched["matching_printed_blocks"]
        )
        self.assertEqual(len(matched["matching_printed_blocks"]), 3)
        x, y = matched["matching_printed_files"][0]
        self.assertEqual((x.split("_")[0], y.split("_")[0]), ("u102a", "u102b"))
        doc["records"][x]["all_time"] = "0" * 64
        with self.assertRaises(ValueError):
            overlap.check(doc)

    def test_same_marginals_are_insufficient(self):
        with self.assertRaises(ValueError):
            a.labels(162)
        with self.assertRaises(ValueError):
            a.labels(3)
        with self.assertRaises(ValueError):
            a.gaps([[a.LO, a.LO + 10], [a.LO + 10, a.HI]])
        self.assertEqual(
            a.gaps([[a.LO, a.LO], [a.HI, a.HI]]), [[a.LO, a.HI, False, False]]
        )


if __name__ == "__main__":
    unittest.main()
