"""No field data. Synthetic clocks, counterexamples and privacy controls."""

import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from . import camera as c
from . import camera_check as other

L = 3_000_000
R = 238_000_000


def raw(edit=None, start=12500, step=25000, d=25000, clock=0):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(c.FIELDS)
    for i, t in enumerate(range(start, 241_000_000 + step // 2, step)):
        row = [t, d, clock, 1000, 100, "ok"]
        if edit:
            edit(i, row)
        if row:
            w.writerow(row)
    return out.getvalue().encode("ascii")


class Clip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = raw()
        cls.tests = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.path = Path(cls.tests) / "private-contact-NEVER-PRINT.csv"

    def check_no_field(self, out):
        self.assertEqual(out["field"], "ABSTAIN")
        for key in (
            "field_credit",
            "injection_attestation",
            "response_calibrated",
            "measurement_authenticated",
        ):
            self.assertIs(out[key], False)

    def test_alarm_and_incomplete(self):
        def plateau(i, row):
            if 3990 <= i <= 4010:
                row[3] = 1750

        def blank(i, row):
            if 3990 <= i <= 4010:
                row[3] = 600
                row[4] = 55

        for action, expected in [
            (plateau, "INCOMPLETE OPTICAL COVERAGE"),
            (blank, "REVIEW BLANK"),
        ]:
            with self.subTest(expected):
                data = raw(action)
                out = c.inspect(data)
                self.check_no_field(out)
                self.assertEqual(out["status"], expected)
                _, t, x = c.validated(data, 0)
                other.compare(t, x, out)
                if action is plateau:
                    half = out["fractions_by_denominator"]["2"]
                    self.assertFalse(out["blank_tags_us"])
                    gaps = half["impossible_us_with_endpoint_flags"]
                    self.assertTrue(
                        any(
                            a < 100_000_000 < b and not l and not r
                            for a, b, l, r in gaps
                        )
                    )
                    half["outer_closed_us"][0][1] += 1
                    with self.assertRaisesRegex(ValueError, "different coverage"):
                        other.compare(t, x, out)
                else:
                    self.assertTrue(out["blank_tags_us"])

    def test_start_outside_and_constant_split(self):
        clip = raw(start=-4000, d=22500, step=24000, clock=3500)
        with self.assertRaises(c.rehearse.Ineligible):
            c.inspect(clip)
        out = c.inspect(clip, 3000)
        self.check_no_field(out)
        self.assertEqual(out["status"], "CONDITIONAL OPTICAL PASS")
        screen = out["screen"]
        self.assertGreaterEqual(screen["outside_midpoints_retained"], 1)
        self.assertEqual(
            (screen["max_interval_us"], screen["min_duty_ppm"]), (25000, 900000)
        )

    def test_shifted_origin(self):
        # Identical data with two legal choices of clip origin. An interior
        # gap must shift by precisely 321 us, not snap to a sample or grid.
        def step(i, r):
            if 4010 <= i <= 4038:
                r[3] = 1912

        def calc(offset):
            b = raw(step, start=-7000 + offset)
            r = c.inspect(b)
            _, t, x = c.validated(b, 0)
            other.compare(t, x, r)
            return r["fractions_by_denominator"]["2"][
                "impossible_us_with_endpoint_flags"
            ]

        a, b = calc(0), calc(321)
        self.assertTrue(a)
        self.assertEqual([[u + 321, v + 321, l, h] for u, v, l, h in a], b)

    def test_eligibility(self):
        for edit in (
            lambda i, r: r.clear() if i == 4841 else None,
            lambda i, r: r.clear() if i == 9639 else None,
            lambda i, r: r.__setitem__(5, "cloud") if i == 3927 else None,
            lambda i, r: r.__setitem__(2, 1) if i == 11 else None,
            lambda i, r: r.__setitem__(1, 22499) if i == 111 else None,
            lambda i, r: (
                r.__setitem__(3, "999.9999999999999999999999999999")
                if i == 90
                else None
            ),
        ):
            with self.assertRaises(c.rehearse.Ineligible):
                c.inspect(raw(edit))
        with self.assertRaises(c.rehearse.Ineligible):
            c.inspect(self.base, 1)

    def test_decimal_identity(self):
        def edit(i, row):
            if i == 0:
                row[3] = "1000.0000000000000000001"
            if i == 1:
                row[3] = "1.0e3"

        screen, t, x = c.validated(raw(edit), 0)
        self.assertEqual((screen["frames"], t[0], t[-1]), (9640, 12500, 240987500))
        self.assertEqual((x[0] - x[1]) * 10**22, x[1])
        self.assertEqual(x[1], x[2])

    def test_cli_privacy(self):
        def call(data):
            if data is not None:
                self.path.write_bytes(data)
            s = io.StringIO()
            with (
                redirect_stdout(s),
                patch.object(sys, "argv", ["camera", str(self.path)]),
            ):
                rc = c.main()
            self.assertNotIn("NEVER-PRINT", s.getvalue())
            out = json.loads(s.getvalue())
            self.check_no_field(out)
            return out, rc

        for data in (
            None,
            b"\xffNEVER-PRINT",
            b"mid_us,NEVER-PRINT",
            self.base.replace(b",ok", b",NEVER-PRINT", 1),
            self.base.replace(b"1000,100", b"NaN,100", 1),
        ):
            out, rc = call(data)
            self.assertEqual((rc, out["status"]), (2, "WITHHOLD"))
            self.assertNotIn("screen", out)
        out, rc = call(self.base)
        self.assertEqual((rc, out["status"]), (0, "CONDITIONAL OPTICAL PASS"))
        self.assertEqual(
            out["fractions_by_denominator"]["2"]["guaranteed_closed_us"], [[L, R]]
        )
        self.assertNotIn("recording_sha256", out)

    def test_malformed_arguments(self):
        secret = "private/NEVER-PRINT.csv"
        for fields in (
            ["--shared-us", secret],
            [secret, secret],
            ["--" + secret],
            [secret, "--shared-us=" + secret],
            [secret, "--shared", secret],
            [],
        ):
            output = io.StringIO()
            err = io.StringIO()
            with (
                redirect_stdout(output),
                redirect_stderr(err),
                patch.object(sys, "argv", ["NEVER-PRINT", *fields]),
                patch.object(
                    c, "load", side_effect=AssertionError("opened unexpected path")
                ),
            ):
                self.assertEqual(c.main(), 2)
            self.assertEqual(err.getvalue(), "")
            self.assertNotIn("NEVER-PRINT", output.getvalue())
            result = json.loads(output.getvalue())
            self.assertEqual(result["status"], "WITHHOLD")
            self.check_no_field(result)

    def test_bounding_clip_can_have_shutter_gap_at_zero(self):
        clip = raw(start=-12000, step=24000, d=21600)
        screen, t, _ = c.validated(clip, 0)
        self.assertEqual(screen["min_duty_ppm"], 900000)
        self.assertEqual(t[0], 12000)
        self.assertEqual(t[0] - 10800, 1200)

    def test_interval_edges(self):
        hole = [(L, L), (10_000_000, 10_000_000), (R, R)]
        rows = {d: ([], hole) for d in [1, 2, 4]}
        a = c.report([], rows)["fractions_by_denominator"]["2"]
        self.assertFalse(a["all_arrivals"])
        self.assertEqual(
            a["impossible_us_with_endpoint_flags"],
            [[L, 10_000_000, False, False], [10_000_000, R, False, False]],
        )
        rows[1] = ([(L, R)], hole)
        with self.assertRaises(ValueError):
            c.report([], rows)
        self.assertEqual(
            other.continuous([(L, L + 3), (L + 3, L + 22), (R, R)]),
            [[L, L + 22], [R, R]],
        )


if __name__ == "__main__":
    unittest.main()
