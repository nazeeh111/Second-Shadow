"""Verify risk endpoints independently of the dashboard."""

from fractions import Fraction as F
from itertools import combinations, product
from math import comb
from unittest import TestCase

from . import risk


class TestRisk(TestCase):
    def test_breakpoints(self):
        for p, rho in ((F(1, 20), F(1, 6)), (F(1, 10), F(1, 216))):
            at = risk.forecast([2] * 11, p, rho)
            self.assertEqual(at["min_active"], 22)
            self.assertEqual(at["miss"], F(1, 20))
            self.assertIsNone(
                risk.forecast([2] * 11, p, rho + F(1, 10**12))["min_active"]
            )
            self.assertGreater(risk.forecast([1] + [2] * 10, p, rho)["miss"], F(1, 20))
        self.assertEqual(risk.forecast([1] * 11, F(1, 96), F(1))["miss"], F(1, 20))

    def test_finite_masks(self):
        # Certify all 4^11 labeled masks by inclusion-exclusion
        # on missing pairs, separately for each number of recordings.
        counts = risk.census()
        for n, x in enumerate(counts):
            by_gap = sum(
                (-1) ** (k + 1) * comb(11, k) * comb(22 - 2 * k, n)
                for k in range(1, 12)
                if n <= 22 - 2 * k
            )
            self.assertEqual(comb(22, n) - by_gap, x)
        self.assertEqual(counts[11], 2048)
        self.assertEqual(counts[-2:], [22, 1])
        self.assertEqual(sum(counts), 177147)

    def test_bivariate_law(self):
        for p, rho in product((F(1, 100), F(1, 20), F(1, 5)), (F(0), F(1, 6), F(1))):
            value = risk.forecast([2] * 11, p, rho)
            # Generate the same joint mass by mixing a common Bernoulli
            # and two independent Bernoulli failures.
            q = rho * p + (1 - rho) * p**2
            atoms = [q, p - q, p - q, 1 - 2 * p + q]
            self.assertEqual(sum(atoms), 1)
            self.assertGreaterEqual(min(atoms), 0)
            self.assertEqual(value["pair"], q)
            self.assertEqual(value["no_hit"], q)
            self.assertEqual(value["family_gap"], [q, min(1, 11 * q)])
            self.assertEqual(
                value["independent_gap"],
                sum(comb(11, j) * q**j * (1 - q) ** (11 - j) for j in range(1, 12)),
            )
            self.assertEqual(value["miss"], q + (1 - q) / 25)
        self.assertEqual(risk.forecast([2] * 11, F(1, 20), F(0))["miss"], F("0.0424"))
        self.assertEqual(risk.forecast([2] * 11, F(1, 20), F(1))["miss"], F("0.088"))

    def test_loss_patterns(self):
        for a, b in combinations(range(22), 2):
            mask = [2] * 11
            mask[a // 2] -= 1
            mask[b // 2] -= 1
            self.assertEqual(risk.after(mask), 1 if a // 2 == b // 2 else F(1, 25))
        for x in ([2], [2] * 10 + [3], [True] * 11):
            with self.assertRaises(ValueError):
                risk.after(x)
        self.assertEqual(risk.forecast([0] * 11, F(0), F(0))["miss"], 1)
        with self.assertRaises(ValueError):
            risk.forecast([2] * 11, F(1, 20), F(-1, 6))
