"""The empty public forms must never count as a completed field campaign."""

import json
import unittest
from unittest.mock import patch

from . import after


class Intake(unittest.TestCase):
    def test_snapshot(self):
        receipt = after.canonical()
        self.assertEqual(receipt, (after.check.HERE / "after.json").read_bytes())
        result = json.loads(receipt)
        self.assertIsNone(result["primary_residual_s"])
        self.assertIsNone(result["false_exclusion_rate"])
        self.assertIsNone(result["timing_template"]["duty_lower_ppm"])
        self.assertEqual(result["contacts_template"]["reports"], 0)
        self.assertFalse(result["camera_roster_established"])
        self.assertFalse(result["claim_of_no_dip"])
        self.assertEqual(result["usable_recordings"], 0)
        self.assertEqual(result["credited_seconds"], 0)
        self.assertEqual(result["miss_upper"], 1)
        self.assertEqual(result["exclusions"], [])
        self.assertEqual(result["field"], "ABSTAIN")
        self.assertEqual(result["independent_validation"], "PENDING")

    def test_clock_and_identity(self):
        rows = json.loads(after.history.LOG.read_bytes())
        after.sequence(after.AS_OF, rows)
        for stamp in [
            "2026-12-30T15:54:44Z",
            "2026-12-30T15:57:13Z",
            "2026-12-30T16:00:15Z",
            "2026-12-30T16:00:16",
        ]:
            with self.assertRaises(ValueError):
                after.sequence(stamp, rows)
        for change in (
            {"id": 123456},
            {"head_sha": after.REVISION},
            {"run_attempt": True},
            {"conclusion": "failure"},
            {"updated_at": "2026-12-30T15:54:45Z"},
        ):
            with self.assertRaises(ValueError):
                after.sequence(after.AS_OF, rows[:5] + [rows[5] | change] + rows[6:])

    def test_no_substitution(self):
        for name in after.INPUTS:
            raw = (after.check.ROOT / name).read_bytes()
            self.assertEqual(after.pinned(name, raw), raw)
            with self.assertRaises(ValueError):
                after.pinned(name, raw + b"late,row\n")
        with self.assertRaises(ValueError):
            after.pinned(
                "docs/contacts30.csv",
                (after.check.ROOT / "docs/timing30.csv").read_bytes(),
            )

    def test_unsafe_reducers(self):
        with (
            patch.object(after.reconcile, "commitments", return_value={}),
            self.assertRaises(ValueError),
        ):
            after.replay()
        with (
            patch.object(after.returns, "contacts", return_value={"reports": 1}),
            self.assertRaises(ValueError),
        ):
            after.replay()
        with (
            patch.object(
                after.returns, "timing", return_value={"quality": {"clear": 1}}
            ),
            self.assertRaises(ValueError),
        ):
            after.replay()


if __name__ == "__main__":
    unittest.main()
