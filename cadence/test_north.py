"""Synthetic stress tests, independent scalar projection, and adverse station reports."""

import copy
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from itertools import product
from pathlib import Path
from random import Random

from field.frames import Frame

from . import north as n
from . import north_check as bounds
from . import north_frames as camera


def cross(lat, lon, h, shift):
    angle = math.radians(lat)
    e2 = 0.00669437999014
    normal = 6378.137 / math.sqrt(1 - e2 * math.sin(angle) ** 2)
    rho = (normal + h * 0.001) * math.cos(angle)
    z = (normal * (1 - e2) + h * 0.001) * math.sin(angle)
    ra = math.radians(99.65247)
    dec = math.radians(21 + 30 / 60 + 9.398 / 3600)
    pa = math.radians(1.1)
    direction = (
        -math.sin(ra) * math.cos(pa) + math.cos(ra) * math.sin(dec) * math.sin(pa),
        math.cos(ra) * math.cos(pa) + math.sin(ra) * math.sin(dec) * math.sin(pa),
        -math.cos(dec) * math.sin(pa),
    )
    low, high = -450.0, 450.0
    for _ in range(54):
        t = (low + high) / 2
        d = 9852 + (7 * 3600 + 15 * 60 + 29.8 - 43200 + t) / 86400 + 1
        sidereal = math.radians((280.46061837 + 360.98564736629 * d + lon) % 360)
        pos = (rho * math.cos(sidereal), rho * math.sin(sidereal), z)
        if (
            math.fsum(u * v for u, v in zip(direction, pos, strict=True))
            + 14.71 * (t - shift)
            < 0
        ):
            low = t
        else:
            high = t
    return (low + high) * 0.5


class Grid(unittest.TestCase):
    def test_models(self):
        raw = json.loads(n.formatted())
        self.assertEqual(raw, json.loads(n.OUT.read_bytes()))
        a, z, c, d = bounds.proof(raw)
        self.assertTrue(a < 0 < z and d < 0 < c)
        low, top = raw["iterations_us"][-1]
        for lat, lon, height, offset in product(
            (43, 44, 45), range(-105, -94), (-100, 0, 2500), (-0.8, -0.4, 0.0)
        ):
            actual = cross(lat, lon, height, offset)
            self.assertTrue(low <= actual * 1e6 <= top)
        for label, w in raw["witnesses"].items():
            x = cross(*w["point"], w["shift_us"] / 1e6)
            lo, hi = w["crossing_us"]
            self.assertTrue(lo < x * 1e6 < hi)
            if label == "start":
                self.assertLess(x + 29.8 - 130, -120)
            else:
                self.assertGreater(x + 29.8 + 131, 180)
        for key, value in [
            ("status", "EXCLUDE"),
            ("field_credit", True),
            ("utc", ["07:13:00", "07:18:15"]),
            ("utc", ["07:12:45", "07:18:00"]),
            ("grid_s", 5),
        ]:
            bad = copy.deepcopy(raw)
            bad[key] = value
            if key == "utc":
                bad["duration_s"] = 315
            with self.assertRaises(ValueError):
                bounds.proof(bad)


def shutter_brute(xs, end):
    bound = xs[0].shared * 2
    return min(
        sum(
            min(
                max(
                    0,
                    min(end * 2, 2 * f.mid + q + r + f.lo)
                    - max(0, 2 * f.mid + q + r - f.lo),
                )
                for r in (-2 * f.residual, 2 * f.residual)
            )
            for f in xs
        )
        for q in range(-bound, bound + 1)
    )


def tape(nrows=13201, shift=0, shared=5000, exposure=22500, jitter=0, flag=None):
    yield (",".join(camera.frame.COLUMNS) + "\n").encode()
    for i in range(nrows):
        stamp = (
            (camera.ZERO + timedelta(microseconds=i * 25000 + shift))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )
        q = "cloud" if i == flag else "ok"
        yield f"LOCAL,{i},{stamp},{exposure},{exposure},{shared},{jitter},{q}\n".encode()


class Exposure(unittest.TestCase):
    def test_open_duration(self):
        rng = Random(111927)
        for _ in range(200):
            q = rng.randrange(10)
            step = rng.randrange(22, 28)
            offset = rng.randrange(-13, 15)
            series = [
                Frame(i, step * i + offset, 14 + i % 5, 20, q, rng.randrange(2))
                for i in range(6)
            ]
            end = rng.randrange(94, 138)
            self.assertEqual(camera.minimum(series, end), shutter_brute(series, end))

    def test_330s(self):
        valid = camera.check(tape())
        self.assertEqual(valid["duty_lower_ppm"], 900000)
        self.assertTrue(valid["passes_timing_only"])
        self.assertFalse(valid["field_credit"])
        for changes, reason in [
            ({"nrows": 1}, "short"),
            ({"shift": 6251}, "start"),
            ({"shift": -6251}, "end"),
            ({"shared": 4999, "jitter": 1}, "cadence"),
            ({"flag": 1111}, "flagged"),
            ({"shift": -86400000000}, "end"),
        ]:
            with self.subTest(case=reason):
                wrong = camera.check(tape(**changes))
                self.assertIn(reason, wrong["faults"])
                self.assertNotEqual(valid["log_commitment"], wrong["log_commitment"])
                self.assertFalse(wrong["passes_timing_only"])

    def test_cli_status(self):
        with tempfile.TemporaryDirectory() as path:
            test = Path(path) / "LOCAL-01.csv"
            for records, code in (
                (tape(), 0),
                (tape(nrows=0), 2),
                (tape(shift=-2 * 86400 * 1000000), 2),
            ):
                test.write_bytes(b"".join(records))
                status = subprocess.run(
                    [sys.executable, "-B", "-m", "cadence.north_frames", str(test)],
                    cwd=n.HERE.parent,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=180,
                )
                self.assertEqual(status.returncode, code)
                result = json.loads(status.stdout)
                self.assertEqual(result["passes_timing_only"], code == 0)
                self.assertFalse(result["field_credit"])
                self.assertNotIn("LOCAL-01", status.stdout + status.stderr)

    def test_no_frames(self):
        self.assertIn("short", camera.check(tape(nrows=0))["faults"])
        with self.assertRaises(ValueError):
            camera.check(io.BytesIO(b"lat,lon\n"))
