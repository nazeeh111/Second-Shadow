"""Controls for the comparison, its digit bounds and the independent checker."""

import copy
import itertools
import json
import math
import random
import unittest
from decimal import Decimal

from . import compare as c
from . import independent as ref
from .source import read


class Reproduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = c.inputs("track/horizons.json")
        cls.report = ref.load("track/comparison.json")

    def test_current(self):
        self.assertEqual(c.render(self.doc), c.REPORT.read_text())
        self.assertEqual(ref.audit(self.report), 4)
        self.assertFalse(self.report["field_validation"])
        self.assertEqual(self.report["stations_cleared"], 0)
        self.assertEqual(self.report["status"], "ABSTAIN")

    def test_replay_minute_precision(self):
        # Only the identity, fields and numerical columns used by the reader.
        # This is an artificial serialization, not the original JPL response.
        header = """Target body name: 396 Aeolia (A894 XA)            {source: JPL#79}
Center body name: Earth (399)                     {source: DE441}
Center-site name: GEOCENTRIC
 Date__(UT)__HR:MN, , , R.A.___(ICRF), DEC____(ICRF),             delta,     deldot,  RA_3sigma, DEC_3sigma,  SMAA_3sig, SMIA_3sig,   Theta, Area_3sig,
$$SOE
"""
        rows = "".join(
            " " + r[0][:-3] + ", , , " + ", ".join(r[1:]) + ",\n"
            for r in self.doc["samples"]
        )
        replay = read(
            json.dumps(
                {"signature": self.doc["signature"], "result": header + rows + "$$EOE"}
            ).encode()
        )
        self.assertEqual(replay["samples"], self.doc["samples"])
        self.assertNotEqual(replay["sha256"], self.doc["sha256"])
        self.assertEqual(
            c.analyze(replay)["scenarios"], c.analyze(self.doc)["scenarios"]
        )
        replay["orbit"] = "JPL80"
        report = c.analyze(replay)
        self.assertFalse(report["same_solution_number"])
        self.assertEqual(report["status"], "ABSTAIN")
        self.assertEqual(report["stations_cleared"], 0)

    def test_altered_results(self):
        for field in ("impact_km", "delta_impact_km", "delta_utc_s", "speed_kms"):
            doc = copy.deepcopy(self.report)
            doc["scenarios"]["printed"][field] += Decimal(".00001")
            with self.assertRaises(ValueError):
                ref.audit(doc)
        doc = copy.deepcopy(self.report)
        del doc["scenarios"]["dr4_other"]
        with self.assertRaises(ValueError):
            ref.audit(doc)
        for field, value in (
            ("status", "DEPLOY"),
            ("field_validation", True),
            ("stations_cleared", 1),
            ("same_solution_number", False),
            ("raw_response", "0" * 64),
        ):
            with self.assertRaises(ValueError):
                ref.audit({**self.report, field: value})
        for section, field in (
            ("formal_projection", "cross_km"),
            ("coarsen_120s", "delta_time_s"),
            ("published_sample_rounding", "speed_kms"),
        ):
            doc = copy.deepcopy(self.report)
            branch = doc["scenarios"]["dr4_probable"][section]
            if isinstance(branch, list):
                branch = branch[0]
            branch[field] = Decimal(0)
            with self.assertRaises(ValueError):
                ref.audit(doc)

    def test_catalog_inversion(self):
        # Round-trip each tangent coordinate using the existing catalog code.
        from field.diagnostic import plane

        base = c.reference(c.inputs("event.json")["icrf"])
        for e, n in c.alternatives().values():
            a, d = c.inverse(*base, e, n)
            x, y = plane(math.degrees(a), math.degrees(d))
            self.assertAlmostEqual(e, x, 6)
            self.assertAlmostEqual(n, y, 6)

    def test_signed_oblique_axis(self):
        # 45 degrees from east toward north coincides with the major axis.
        # A reflected theta leaves both marginals and the area unchanged.
        z = self.doc["samples"][4][1:]
        a, b = map(float, z[6:8])
        marginal = math.hypot(a, b) / math.sqrt(2)
        z[4] = z[5] = f"{marginal:.10f}"
        z[8] = "45.000"
        direction = (math.sqrt(0.5), math.sqrt(0.5))
        toward_north = c.ellipse(z, direction)
        z[8] = "-45.000"
        toward_south = c.ellipse(z, direction)
        self.assertEqual(toward_north["cross_km"], toward_north["major_km"])
        self.assertEqual(toward_south["cross_km"], toward_south["minor_km"])
        self.assertGreater(toward_north["cross_km"], toward_south["cross_km"])

    def test_ellipse(self):
        z = self.doc["samples"][4][1:]
        theta = math.radians(float(z[8]))
        p = math.cos(theta), math.sin(theta)
        hi = c.ellipse(z, p)["cross_km"]
        lo = c.ellipse(z, (-p[1], p[0]))["cross_km"]
        self.assertAlmostEqual(hi / lo, float(z[6]) / float(z[7]), 4)
        for j in (4, 5, 6, 7, 9):
            bad = z.copy()
            bad[j] = "0.01234"
            with self.assertRaises(ValueError):
                c.ellipse(bad, p)
        flipped = z.copy()
        flipped[8] = str(-float(z[8]))
        n = math.sin(0.017), math.cos(0.017)
        self.assertGreater(
            abs(c.ellipse(z, n)["cross_km"] - c.ellipse(flipped, n)["cross_km"]), 0.1
        )

    def test_rounding_vertices(self):
        # The analytic argument covers the whole box. This separate stress
        # test exercises all 64 paired endpoint corners at every nominal foot.
        raw = [row[1:] for row in self.doc["samples"]]
        tables = [list(map(float, s)) for s in raw]
        rng = random.Random(21122026)
        for offset in c.alternatives().values():
            direction = c.inverse(*c.reference(c.inputs("event.json")["icrf"]), *offset)
            points = [c.position(row, direction) for row in tables]
            nominal = c.closest(points, 60)
            bounds = c.round_limit(nominal, max(map(c.point_error, raw)), 60)
            idx = nominal["segment"]
            for perturb in itertools.chain(
                itertools.product((-1, 1), repeat=6),
                (tuple(rng.uniform(-1, 1) for _ in range(6)) for _ in range(100)),
            ):
                changed = points.copy()
                for j in range(2):
                    i = idx + j
                    values = tables[i].copy()
                    for k in range(3):
                        values[k] += perturb[3 * j + k] * c.radius(raw[i][k])
                    changed[i] = c.position(values, direction)
                trial = c.closest(changed, 60)
                self.assertEqual(idx, trial["segment"])
                for field, bound in (
                    ("b", "impact_km"),
                    ("s", "closest_s"),
                    ("v", "speed_kms"),
                ):
                    self.assertLessEqual(
                        abs(trial[field] - nominal[field]), bounds[bound]
                    )
        with self.assertRaises(ValueError):
            c.round_limit({**nominal, "gap": 0.001}, 0.005, 60)
        with self.assertRaises(ValueError):
            c.closest([(1, 3), (0, 3), (-1, 3)], 60)
        with self.assertRaises(ValueError):
            c.closest([(2, 3), (1, 3), (0, 3)], 60)


if __name__ == "__main__":
    unittest.main()
