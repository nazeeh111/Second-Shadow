"""Timing, detector, privacy and boundary counterexamples. All camera rows are synthetic."""

import io
import random
import unittest
from array import array
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from itertools import pairwise
from unittest.mock import patch

from . import audit, blind, camera, delays, independent


def clip(start=12500, stop=330000000, error=0, edit=None):
    rows = [",".join(camera.TEST.COLUMNS)]
    for t in range(start, stop, 25000):
        row = [str(t), "25000", str(error), "1000", "100", "ok"]
        if edit:
            edit(t, row)
        if row:
            rows.append(",".join(row))
    return ("\n".join(rows) + "\n").encode("ascii")


class Operator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = clip()
        cls.report = camera.inspect(cls.example, 0, 0)

    def test_quiet(self):
        r = self.report
        self.assertEqual(r["status"], "CONDITIONAL REHEARSAL PASS")
        self.assertEqual(r["screen"]["frames"], 13200)
        self.assertEqual(r["arrival_us"], [3000000, 327000000])
        self.assertIsNone(r["fractions_by_denominator"]["4"]["limit_us"])
        self.assertFalse(r["measurement_authenticated"] or r["field_credit"])
        self.assertEqual(r["field"], "ABSTAIN")

    def test_last_89_seconds(self):
        def late(t, row):
            if abs(t - 310000000) < 120000:
                row[3:5] = ["400", "40"]

        blob = clip(edit=late)
        self.assertEqual(
            camera.camera.inspect(blob)["status"], "CONDITIONAL OPTICAL PASS"
        )
        answer = camera.inspect(blob, 0, 30000)
        self.assertEqual(answer["status"], "REVIEW BLANK")
        self.assertTrue(any(z > 309000000 for z in answer["blank_tags_us"]))

    def test_clock(self):
        padded = clip(-12500, 330025000, 3000)
        stats, _, _ = camera.parse(padded, 3000)
        self.assertEqual(stats["window_min_duty_ppm"], 1000000)
        for raw, common in [
            (padded, 0),
            (clip(error=3000), 3000),
            (clip(stop=241000000), 0),
            (self.example.replace(b"1000,100", b"999,100", 1), 0),
            (self.example.replace(b"ok", b"cloud", 1), 0),
        ]:
            with self.assertRaises(ValueError):
                camera.parse(raw, common)

    def test_private_failure(self):
        token = "LOCAL-UNSHAREABLE-xyz"
        for args in ([token, "--lag-us", "50"], [token, "--lag-us", token]):
            with (
                patch("sys.argv", ["test", *args]),
                redirect_stderr(io.StringIO()) as e,
                redirect_stdout(io.StringIO()) as s,
                self.assertRaises(SystemExit),
            ):
                camera.main()
            self.assertNotIn(token, e.getvalue() + s.getvalue())
            self.assertIn("WITHHOLD", s.getvalue())


class Durations(unittest.TestCase):
    def test_profiles(self):
        self.assertEqual(delays.least_drop(), tuple(independent.optical()))

    def test_no_hidden_gap_at_knot(self):
        a, b = delays.LEFT, delays.RIGHT
        m = (a + b) // 2
        events = [(a, m, m + 19), (m, b, b + 40)]
        self.assertEqual(delays.limit(events), 19)
        self.assertEqual(delays.gaps(delays.union(events, 19)), [])
        self.assertEqual(
            delays.gaps(delays.union(events, 20)), [[m - 1, m, False, False]]
        )
        self.assertIsNone(delays.limit([(a, m - 1, b), (m, b, b)]))
        self.assertEqual(delays.gaps([[a, a], [b, b]]), [[a, b, False, False]])

    def test_clip_after_subtracting(self):
        self.assertEqual(
            delays.union([(5000000, 5200000, 5280000)], 80000), [[5000000, 5200000]]
        )
        self.assertEqual(
            delays.union([(5000000, 5200000, 5200000)], 80000), [[5000000, 5120000]]
        )

    def test_random_recount(self):
        rng = random.Random(111934)
        for _ in range(140):
            a, b = delays.LEFT, delays.RIGHT
            parts = [a] + sorted(rng.randrange(a, b) for _ in range(9)) + [b]
            intervals = [
                (x, y, y + rng.randrange(-800, 150000)) for x, y in pairwise(parts)
            ]
            intervals.extend((x, min(x + 50000, b), x + 20000) for x in parts)
            low, hi = -1, 125001
            while hi - low > 1:
                h = (low + hi) // 2
                if delays.gaps(delays.union(intervals, h)):
                    hi = h
                else:
                    low = h
            self.assertEqual(delays.limit(intervals), None if low < 0 else low)


class Deposits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.decode((audit.HERE / "ctio.json.z").read_bytes())

    def test_changed_limits_and_blank(self):
        quiet = self.doc["windows"]["626626"]["screen"]
        row = quiet["fractions_by_denominator"]["2"]
        noisy = self.doc["windows"]["0"]["screen"]
        for target, key, value, reason in (
            (row, "limit_us", 124999, "failure witness"),
            (row, "censored", True, "delay cap"),
            (row, "first_failure", None, "failure witness"),
            (noisy, "status", "INCOMPLETE COVERAGE", "disposition"),
        ):
            with self.subTest(key=key), patch.dict(target, {key: value}):
                with self.assertRaisesRegex(ValueError, reason):
                    audit.validate(self.doc, "ctio")

    def test_plausible_but_forged_limit(self):
        # Consistent with *all* sampled gaps. Only a full replay or an
        # independently pinned receipt can reject this coordinated edit.
        screen = self.doc["windows"]["626626"]["screen"]
        row = screen["fractions_by_denominator"]["2"]
        first = row["samples"]["125000"]["gaps"][0]
        witness = {"lag_us": 125000, "arrival_twice_us": sum(first[:2])}
        with patch.dict(row, limit_us=124999, first_failure=witness):
            audit.examine(screen)
            with self.assertRaisesRegex(ValueError, "published receipt"):
                audit.validate(self.doc, "ctio")


class Challenge(unittest.TestCase):
    def test_integrate(self):
        # Compare exact per-frame differences with separate rational interpolation.
        step = 10000
        data = array("q", [10**8]) * 33000
        t = 18750237
        for test in blind.CONDITIONS:
            name, speed, lag, d = test
            result = blind.challenge(data, step, t, test)
            curve = blind.profile(name)

            def primitive(i, curve=curve, speed=speed, lag=lag):
                x = Fraction((i * step - t - lag) * speed, 25000)
                index = abs(x).__floor__()
                if index >= 8000:
                    v = Fraction(curve.data[-1])
                else:
                    y = Fraction(curve.data[index])
                    v = y + (Fraction(curve.data[index + 1]) - y) * (abs(x) - index)
                return -v if x < 0 else v

            for i in (0, 1710, 1861, 1875, 1884, 1893, 1971, 2077, 32999):
                amp = Fraction(10**8 * blind.K * 10**8, blind.H * d * step * speed)
                self.assertEqual(
                    result[i],
                    data[i]
                    - int(((primitive(i + 1) - primitive(i)) * amp).__floor__()),
                )

    def test_simultaneous_tail(self):
        for hits in (0, 1, 50, 650, 991, 1023, 1024):
            ppm = blind.lower(hits)
            audit.endpoint(hits, ppm)
            with self.assertRaises(ValueError):
                audit.endpoint(hits, ppm + 1)
        self.assertEqual(blind.lower(1024), 993316)
