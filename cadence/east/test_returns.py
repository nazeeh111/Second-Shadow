"""Exercise a full timestamp stream, partial contacts, wrong days and privacy."""

import json
import subprocess
import sys
import unittest
from datetime import timedelta
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from ..field23.test_clock import csv_stream, example
from ..test_north import tape
from . import returns as r


def samples(**kw):
    offset = (r.ZERO - r.shutter.ZERO) // timedelta(microseconds=1)
    return tape(shift=offset, **kw)


def example30():
    out = example()
    out[3:8] = ["111934", "23.83", "120", "0", "2"]
    out[8:14] = [
        "2026-12-30T15:57:" + v + "Z"
        for v in ("01", "23", "09.100", "09.115", "11.100", "11.115")
    ]
    return out


class Observation(unittest.TestCase):
    def test_complete_and_tainted(self):
        v = r.timing(samples())
        self.assertEqual(v["event"], 111934)
        self.assertTrue(v["passes_timing_only"])
        self.assertEqual(v["quality"], {"ok": 13201})
        self.assertFalse(v["field_credit"])
        self.assertEqual(v["duty_lower_ppm"], 900000)
        for rows, why in [
            (samples(flag=401), "flagged"),
            (samples(nrows=0), "short"),
            (tape(), "end"),
            (samples(jitter=1, shared=4998), "cadence"),
        ]:
            q = r.timing(rows)
            self.assertIn(why, q["faults"])
            self.assertNotEqual(q["log_commitment"], v["log_commitment"])
            self.assertFalse(q["passes_timing_only"] or q["field_credit"])
        self.assertFalse(r.shutter.check(samples())["passes_timing_only"])

    def test_private(self):
        report = example30()
        redacted = r.contacts(csv_stream(report))
        self.assertEqual(redacted["two_contact_status"]["scored"], 1)
        self.assertEqual(redacted["action"], "ABSTAIN")
        self.assertNotIn(report[0], json.dumps(redacted))
        self.assertNotIn(report[4], json.dumps(redacted))
        first = r.contacts(csv_stream(report), True)["private_do_not_publish"][0]
        report[14] = "0"
        second = r.contacts(csv_stream(report), True)["private_do_not_publish"][0]
        self.assertEqual(first["duration_us"], (1985000, 2015000))
        self.assertEqual(first["duration_us"], second["duration_us"])
        self.assertEqual(
            (second["residual_us"][0] - 5000, second["residual_us"][1] + 5000),
            first["residual_us"],
        )
        self.assertTrue(first["both_inside_recording"])

    def test_review(self):
        report = example30()
        report[2] = "candidate"
        self.assertTrue(r.contacts(csv_stream(report))["review_required"])
        for label in ("loss", "partial", "missing", "unclear", "no_primary"):
            stub = ["LOCAL", label, "unassessed", "111934"] + [""] * 12
            out = r.contacts(csv_stream(stub))
            self.assertIsNone(out["directions"])
            self.assertFalse(out["field_credit"])
            self.assertEqual(out["review_required"], label in ("partial", "unclear"))
        late = example30()
        late[8:14] = [v.replace("15:57", "16:08") for v in late[8:14]]
        out = r.contacts(csv_stream(late), True)
        self.assertFalse(out["private_do_not_publish"][0]["both_inside_recording"])
        self.assertEqual(out["two_contact_status"]["scored"], 1)
        self.assertEqual(r.contacts(csv_stream())["reports"], 0)

    def test_reject(self):
        with self.assertRaises(ValueError):
            r.contacts(csv_stream(example()))
        with self.assertRaises(ValueError):
            r.c.read(csv_stream(example30()))
        with self.assertRaises(ValueError):
            r.contacts(csv_stream(example30(), example30()))
        for n, value in [
            (8, "2026-12-23T15:57:01Z"),
            (4, "23.5e0"),
            (9, "2026-12-30T15:57:11Z"),
            (14, "-1"),
        ]:
            report = example30()
            report[n] = value
            with self.assertRaises(ValueError):
                r.contacts(csv_stream(report))

    def test_survey(self):
        self.assertIsNone(r.box(23, 120, 200, 1))
        self.assertIsNone(r.box(24, -120, 200, 1))
        self.assertIsNone(r.box(24, 112, 200, 1))
        b = r.box(24, 120, 200, 10)
        self.assertEqual(b[0][1] - b[0][0], F(1, 5000))
        row = example30()
        row[4] = "23"
        out = r.contacts(csv_stream(row))
        self.assertEqual(out["two_contact_status"]["outside"], 1)
        self.assertTrue(out["review_required"])

    def test_cli(self):
        with TemporaryDirectory() as td:
            dest = Path(td) / "PRIVATE-TEST.csv"
            for candidate, expected in [("candidate", 2), ("no_candidate", 0)]:
                row = example30()
                row[2] = candidate
                dest.write_text(csv_stream(row).getvalue())
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "cadence.east.returns",
                        "contacts",
                        str(dest),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
                self.assertEqual(expected, result.returncode)
                self.assertFalse(json.loads(result.stdout)["field_credit"])
                for secret in (str(dest), row[0], row[4], row[9]):
                    self.assertNotIn(secret, result.stdout + result.stderr)
