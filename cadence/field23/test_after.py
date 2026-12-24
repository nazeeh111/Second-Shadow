"""Reject an early date, different registration or substituted forms."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from . import after


class Actual(unittest.TestCase):
    def test_receipt(self):
        data = after.canonical()
        self.assertEqual(data, (after.check.HERE / "after.json").read_bytes())
        checked = json.loads(data)
        self.assertEqual((checked["usable_recordings"], checked["miss_upper"]), (0, 1))
        self.assertFalse(checked["claim_of_no_dip"])
        self.assertIsNone(checked["primary_residual_s"])
        self.assertFalse(checked["timing"]["passes_timing_only"])
        self.assertIsNone(checked["false_exclusion_rate"])
        self.assertEqual(checked["exclusions"], [])
        self.assertEqual(checked["previous_event"]["event"], 111926)
        self.assertNotIn("private_do_not_publish", checked["contacts"])

    def test_clock(self):
        record = json.loads((after.check.HERE / "published.json").read_bytes())
        start, end = after.north_frames.ZERO, after.north_frames.STOP
        after.chronology(after.AS_OF, record, start, end)
        for change in (
            {"run_attempt": True},
            {"head_sha": after.SNAPSHOT},
            {"event": "workflow_dispatch"},
            {"updated_at": "2026-12-23T07:12:45Z"},
            {"updated_at": "2026-12-21T00:50:00Z"},
            {"conclusion": "failure"},
        ):
            with self.assertRaises(ValueError):
                after.chronology(after.AS_OF, {**record, **change}, start, end)
        for stamp in (
            "2026-12-23T07:12:44Z",
            "2026-12-23T07:18:15Z",
            "2026-12-23T07:18:16",
        ):
            with self.assertRaises(ValueError):
                after.chronology(stamp, record, start, end)

    def test_late_rows_and_date_mix(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.csv"
            for name in ("docs/timing23.csv", "docs/contacts23.csv"):
                path.write_bytes(
                    (after.check.ROOT / name).read_bytes() + b"LOCAL,late\n"
                )
                with self.assertRaises(ValueError):
                    after.earlier.pinned(path, after.PINS[name])
            path.write_bytes((after.check.ROOT / "field/primary.csv").read_bytes())
            with self.assertRaises(ValueError):
                after.earlier.pinned(path, after.PINS["docs/contacts23.csv"])
