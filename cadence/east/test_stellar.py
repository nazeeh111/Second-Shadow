"""Changing the date changes both the partition and the local tangent plane."""

import math
import unittest

from ..field23.test_stellar import artificial
from . import stellar as a


class Choice(unittest.TestCase):
    def test_identifiers(self):
        inv = a.prior()
        self.assertEqual(len(inv["products"]), 9)
        self.assertNotEqual(a.STAR.identifier, a.sky.STAR)
        self.assertNotEqual(a.STAR.origin, a.sky.ORIGIN)
        self.assertNotEqual(a.STAR.region, a.sky.REGION)
        self.assertTrue(a.s.m.region(a.s.STAR).startswith(a.STAR.region))

    def test_offsets_and_private_sky(self):
        ra, dec = a.STAR.origin
        target = {**artificial(a.STAR.identifier), "ra": str(ra), "dec": str(dec)}
        self.assertTrue(a.sky.nearby(target, a.STAR))
        self.assertFalse(a.sky.nearby(target))
        self.assertFalse(a.sky.nearby(artificial(), a.STAR))
        r = a.sky.motion(target, a.STAR)
        self.assertEqual(r["cross_relative_to_chart_km"], 0)
        dt = a.diag.julian_year(a.STAR.epoch) - 2016
        test = a.sky.motion({**target, "pmdec": "1"}, a.STAR)
        self.assertAlmostEqual(
            test["cross_relative_to_chart_km"],
            math.cos(math.radians(1.08)) * dt * a.STAR.scale,
            places=5,
        )
        x = a.sky.summarize(
            {a.s.STAR: target}, {}, {"123": {"probable_match": "false"}}, {}, {}, a.STAR
        )
        self.assertEqual(x["event"], 111934)
        self.assertEqual(x["unresolved_link_count"], 1)
        self.assertFalse(x["blend_cleared"] or x["path_update"])
