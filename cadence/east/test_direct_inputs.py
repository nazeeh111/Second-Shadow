"""Reduced examples for epoch, frame, unit and catalogue errors."""

import json
import math
import unittest
from copy import deepcopy

from . import direct_inputs as d


def reply():
    return json.dumps(
        {
            "signature": {"source": "NASA/JPL Horizons API", "version": "1.3"},
            "result": "\n".join(
                [
                    "Target body name: 396 Aeolia (A894 YA) {source: JPL#79}",
                    "Center body name: Earth (399) {source: DE441}",
                    "Center-site name: GEOCENTRIC",
                    " Date__(UT)__HR:MN:SC.fff,, ,R.A._(ICRF),DEC_(ICRF),R.A._(a-app),DEC_(a-app),delta,deldot,",
                    "$$SOE",
                    *[
                        f"{t}.000, , ,97.460906940,21.550047300,97.875000000,21.531000000,2.19045,0.43949,"
                        for t in d.TIMES
                    ],
                    "$$EOE",
                ]
            ),
        }
    ).encode()


class Inputs(unittest.TestCase):
    def test_settings(self):
        d.prior()
        self.assertEqual(d.ARGS["QUANTITIES"], "1,2,20")
        self.assertEqual(d.ARGS["CENTER"], "500@399")
        self.assertEqual(d.ARGS["STEP_SIZE"], "2")
        self.assertEqual(d.ARGS["APPARENT"], "AIRLESS")
        self.assertEqual(d.ARGS["TIME_TYPE"], "UT")

    def test_truncated_or_mixed(self):
        original = reply()
        data = d.parse_reply(original)
        self.assertEqual([r[0] for r in data["samples"]], d.TIMES)
        whole = original.replace(b".fff,", b",").replace(b".000, ", b", ")
        self.assertEqual(data["samples"], d.parse_reply(whole)["samples"])
        for key, new in [
            (b"57:13.000", b"57:13.005"),
            (b"57:12", b"57:13"),
            (b"JPL#79", b"JPL#80"),
            (b"Earth (399)", b"Earth (0)"),
            (b"DE441", b"DE440"),
            (b"GEOCENTRIC", b"TOPOCENTRIC"),
            (b"(UT)", b"(TT)"),
            (b"(a-app)", b"(r-app)"),
            (b"(ICRF)", b"(ecliptic)"),
            (b"$$EOE", b""),
            (b"21.550047300", b"NaN"),
            (b"97.875000000", b"97.875"),
            (b"97.875000000", b"97.080000000"),
            (b"0.43949", b"Infinity"),
        ]:
            self.assertIn(key, original)
            with self.subTest(key=key), self.assertRaises(ValueError):
                d.parse_reply(original.replace(key, new))
        for k, v in (
            ("url", "stale"),
            ("columns", d.LABELS[::-1]),
            ("orbit", "JPL99"),
            ("samples", data["samples"][:2]),
            ("plan_sha256", "other"),
        ):
            with self.subTest(field=k), self.assertRaises(ValueError):
                d.valid_rays({**data, k: v})

    def test_motion(self):
        keys = ("ra", "dec", "pmra", "pmdec")
        row = {
            "ra": d.verify.CENTER[0],
            "dec": d.verify.CENTER[1],
            "pmra": 0.4,
            "pmdec": -0.21,
            "ref_epoch": 2016,
        }
        for j, k in enumerate(keys):
            row[k + "_error"] = 0.1
            for latter in keys[j + 1 :]:
                row[k + "_" + latter + "_corr"] = 0.0
        height, sigma = d.verify.tilt(row)
        ref = {
            "motion": {
                "cross_relative_to_chart_km": round(height, 5),
                "formal_sigma_km": round(sigma, 5),
            }
        }
        answer = d.propagate(row, ref)
        self.assertAlmostEqual(
            answer["east_mas"],
            0.4 * (2000 + (d.verify.WHEN.timestamp() - 946728000) / 31557600 - 2016),
            5,
        )
        self.assertAlmostEqual(
            answer["east_mas"] / answer["north_mas"], 0.4 / (-0.21), 5
        )
        for k, v in (
            ("ref_epoch", 2000),
            ("pmdec", 0.21),
            ("ra", row["ra"] + 1),
            ("pmra", math.nan),
        ):
            with self.subTest(k=k), self.assertRaises(ValueError):
                d.propagate({**row, k: v}, ref)
        bad = deepcopy(ref)
        bad["motion"]["formal_sigma_km"] += 0.1
        with self.assertRaises(ValueError):
            d.propagate(row, bad)
