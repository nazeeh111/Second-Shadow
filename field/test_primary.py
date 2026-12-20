"""Public inputs and synthetic camera contacts only. No private files or network."""

import csv
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from random import Random

import geometry

from . import crossing as x
from . import primary as p


def root_at_offset(lat, lon, height, perturbation):
    """Scalar bisection independent of the fixed point interval implementation."""
    lo, hi = -450.0, 450.0
    for _ in range(56):
        t = (lo + hi) / 2
        if (
            geometry.plane(float(lat), float(lon), t, float(height))[0] + perturbation
            < 0
        ):
            lo = t
        else:
            hi = t
    return (lo + hi) * 500000


def example():
    return [
        "demo007",
        "two_edges",
        "unassessed",
        "DE",
        "50.05325",
        "8",
        "0",
        "3",
        *[
            "2026-12-21T00:" + s + "Z"
            for s in (
                "37:40",
                "37:50",
                "37:45.110000",
                "37:45.130001",
                "37:47.750001",
                "37:47.790001",
            )
        ],
        "4000",
        "yes",
    ]


def csv_text(*data, cols=p.COLS):
    buf = io.StringIO(newline="")
    out = csv.writer(buf)
    out.writerow(cols)
    out.writerows(data)
    return buf.getvalue()


def evaluate(*data, detail=False):
    return p.read(io.StringIO(csv_text(*data)), detail)


class Projection(unittest.TestCase):
    def test_two_charts(self):
        with (p.b.ROOT / "sites.csv").open() as f:
            sites = list(csv.DictReader(f))
        self.assertEqual(len(sites), 56)
        for row in sites:
            self.assertEqual(row["status"], "SIMULATED")
            loc = F(row["lat_N"]), F(row["lon_E"]), F(0)
            lo, hi = x.outward(x.enclose(*loc, 0))
            self.assertLessEqual(hi - lo, 3)
            t = geometry.local(*map(float, loc))[0] * 1e6
            self.assertLessEqual(lo, t)
            self.assertGreaterEqual(hi, t)
            self.assertLess(abs(t - 1e6 * float(row["seconds_CA"])), 5100)
        for loc in product((33, 40), (-85, -75), (-100, 2100)):
            a, z = x.outward(x.enclose(*loc, 0))
            self.assertTrue(328457000 <= a <= z <= 372663000)

    def test_global_and_survey(self):
        rng = Random(396)
        cases = list(product((-90, 0, 90), (-180, 0, 180), (-1000, 10000)))
        cases.extend(
            (
                F(rng.randint(-900000, 900000), 10000),
                F(rng.randint(-1800000, 1800000), 10000),
                rng.randint(-900, 9900),
            )
            for _ in range(24)
        )
        for i, loc in enumerate(cases):
            radius = (0, 7, 50, 10000)[i % 4]
            a, z = x.outward(x.enclose(*loc, radius))
            for delta in (-radius, 0, radius):
                # A scalar offset along the projected axis can attain either
                # endpoint inside a geocentric ball at the corresponding root.
                t = root_at_offset(*loc, delta / 1000)
                self.assertTrue(a <= t <= z)
            self.assertLess(z - a, 5 + 2e3 * radius / 14.02)

    def test_quadrant_extrema(self):
        for i in range(-4, 5):
            a, b = x.sine(i * 90 - 1, i * 90 + 2)
            for k in range(-10, 21):
                v = math.sin(math.radians(i * 90 + k / 10))
                self.assertTrue(float(a) - 1e-14 <= v <= float(b) + 1e-14)
        self.assertEqual(x.sine(-200, 180), (-1, 1))
        self.assertEqual(x.sine(-90, 90), (-1, 1))

    def test_clock_is_one_shared_term(self):
        for common in (0, 1, 5000, 300000):
            for d, r in [
                ((-9, -8), (5, 6)),
                ((2, 2), (4, 7)),
                ((-20, -19), (-17, -17)),
            ]:
                pred = (-8, -4)
                raw = p.residual(d, r, common, pred)
                values = [
                    (F(a + b, 2) + e - t, b - a)
                    for a, b, e, t in product(d, r, (-common, common), pred)
                ]
                residuals, durations = zip(*values, strict=True)
                self.assertEqual(raw["duration_us"], (min(durations), max(durations)))
                self.assertEqual(
                    raw["residual_us"],
                    (math.floor(min(residuals)), math.ceil(max(residuals))),
                )
        self.assertEqual(
            p.residual((0, 0), (2, 2), 0, (0, 1))["direction"], "includes_zero"
        )

    def test_synthetic_crossing(self):
        status = evaluate(example(), detail=True)
        point = status["private_do_not_publish"][0]
        self.assertEqual(point["duration_us"], (2620000, 2680001))
        self.assertEqual(point["midpoint_us_CA"], (-29774000, -29735999))
        self.assertEqual(point["direction"], "later")
        self.assertEqual(point["residual_us"], (44, 38468))
        self.assertEqual(status["scored"], 1)
        self.assertFalse(status["field_credit"])
        # A genuine late return must not be trimmed to fit the planned interval.
        row = example()
        for i in range(8, 14):
            row[i] = row[i].replace("37:", "41:")
        row[8] = "2026-12-21T00:37:39Z"
        s = evaluate(row, detail=True)
        self.assertFalse(s["private_do_not_publish"][0]["both_within_nominal_window"])
        self.assertEqual(s["timing_summary"], {"later": 1})

    def test_after_a_gap_and_before_the_planned_interval(self):
        for minute in ("33:", "40:"):
            row = example()
            row[2] = "candidate"
            row[8:14] = [s.replace("37:", minute) for s in row[8:14]]
            result = evaluate(row, detail=True)
            self.assertEqual(result["action"], "REFER FOR INDEPENDENT REDUCTION")
            self.assertEqual(result["scored"], 1)
            self.assertFalse(result["field_credit"])
            self.assertFalse(
                result["private_do_not_publish"][0]["overlaps_nominal_window"]
            )
            if minute == "40:":
                row[8] = "2026-12-21T00:40:00.999999Z"
                other = evaluate(row, detail=True)
                self.assertTrue(
                    other["private_do_not_publish"][0]["overlaps_nominal_window"]
                )
                self.assertEqual(
                    result["private_do_not_publish"][0]["residual_us"],
                    other["private_do_not_publish"][0]["residual_us"],
                )

    def test_two_cameras_at_end_of_window(self):
        primary = example()
        row = example()
        row[0] = "other"
        row[2] = "ambiguous"
        row[8:14] = [s.replace("37:", "40:") for s in row[8:14]]
        previous = None
        for start in ("00:40:01", "00:40:00.999999"):
            row[8] = "2026-12-21T" + start + "Z"
            report = evaluate(primary, row, detail=True)
            self.assertEqual(report["scored"], 2)
            self.assertEqual(report["secondary_flags"], 1)
            self.assertEqual(report["action"], "REFER FOR INDEPENDENT REDUCTION")
            late = report["private_do_not_publish"][1]
            self.assertFalse(late["both_within_nominal_window"])
            if previous is not None:
                self.assertEqual(late["residual_us"], previous)
            previous = late["residual_us"]

    def test_west(self):
        row = example()
        row[3:7] = ["US", "36", "-80", "0"]
        row[8:14] = [s.replace("37:", "44:") for s in row[8:14]]
        u = evaluate(row, detail=True)
        point = u["private_do_not_publish"][0]
        self.assertTrue(point["both_within_nominal_window"])
        self.assertTrue(
            point["predicted_us_CA"][0] < 354422689 < point["predicted_us_CA"][1]
        )
        self.assertEqual(point["direction"], "later")


class Intake(unittest.TestCase):
    def test_distinguish_unreported_and_veto(self):
        with (p.HERE / "primary.csv").open() as f:
            blank = p.read(f)
        self.assertEqual(blank["reported"], 0)
        self.assertIsNone(blank["timing_summary"])
        for outcome in p.PRIMARY[1:]:
            row = ["blind", outcome, "candidate", "US"] + [""] * 12
            summary = evaluate(row)
            self.assertEqual(summary["scored"], 0)
            self.assertEqual(summary["primary"][outcome], 1)
            self.assertTrue(summary["review_required"])
            self.assertFalse(summary["field_credit"])
            self.assertEqual(summary["secondary_flags"], 1)
        row = example()
        row[2] = "ambiguous"
        self.assertEqual(evaluate(row)["action"], "REFER FOR INDEPENDENT REDUCTION")

    def test_reject_unusable_and_malformed(self):
        row = example()
        for i, word in [
            (0, "=TEST"),
            (1, "loss"),
            (2, "neg"),
            (3, "uk"),
            (4, "NaN"),
            (4, "91"),
            (5, "181"),
            (6, "1e10"),
            (7, "-1"),
            (7, "1_0"),
            (8, row[10]),
            (9, row[13]),
            (10, row[13]),
            (10, row[10].replace("21T", "22T")),
            (11, row[12]),
            (12, ""),
            (13, row[13].replace("Z", "+00:00")),
            (14, "-1"),
            (14, "1.0"),
            (15, "no"),
        ]:
            trial = row.copy()
            trial[i] = word
            with self.subTest(field=i), self.assertRaises(ValueError):
                evaluate(trial)
        for rows in ((row, row), (row[:-1],), (row + [""],)):
            with self.assertRaises(ValueError):
                evaluate(*rows)

    def test_cli_extra_argument(self):
        for argv in (
            ("fake", "SECRET.csv"),
            ("--SECRET", "fake"),
            ("--private-d", "SECRET.csv"),
        ):
            result = subprocess.run(
                [sys.executable, "-B", "-m", "field.primary", *argv],
                check=False,
                cwd=p.b.ROOT,
                text=True,
                capture_output=True,
                timeout=90,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot score", result.stderr)
            self.assertNotIn("SECRET", result.stdout + result.stderr)

    def test_cli_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private034.csv"
            for value in (
                csv_text(example()),
                "SECRET",
                csv_text(example(), cols=p.COLS + ["PRIVATE"]),
                None,
            ):
                if value is not None:
                    path.write_text(value)
                else:
                    path = path.with_name("missing-private034.csv")
                proc = subprocess.run(
                    [sys.executable, "-B", "-m", "field.primary", str(path)],
                    cwd=p.b.ROOT,
                    check=False,
                    text=True,
                    capture_output=True,
                    timeout=90,
                )
                joined = proc.stdout + proc.stderr
                for token in (
                    "demo007",
                    "50.05325",
                    "T00:",
                    "private034",
                    "PRIVATE",
                    "SECRET",
                    "residual_us",
                    "Traceback",
                ):
                    self.assertNotIn(token, joined)
                if value == csv_text(example()):
                    self.assertEqual(proc.returncode, 0)
                    self.assertFalse(json.loads(proc.stdout)["field_credit"])
                else:
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("Cannot score", joined)
