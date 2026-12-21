"""Historical public status cannot be promoted to a field measurement."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import after


class History(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(
            after.canonical(), (after.ROOT / "field/after.json").read_bytes()
        )
        r = json.loads(after.canonical())
        self.assertIsNone(r["contacts"]["timing_summary"])
        self.assertIsNone(r["false_exclusion_rate"])
        self.assertEqual(r["coverage_rows"], 0)
        self.assertFalse(r["claim_of_no_dip"])
        self.assertEqual((r["coverage"]["conditional_bound"], r["exclusions"]), (1, []))
        self.assertEqual(r["independent_validation"], "PENDING")
        self.assertEqual(r["record_utc"]["US"][-1], "2026-12-21T00:46:45Z")

    def test_before_end(self):
        for t in ("00:36:00", "00:40:02", "00:46:44", "00:46:45"):
            with (
                patch.object(after, "WHEN", "2026-12-21T" + t + "Z"),
                self.assertRaises(ValueError),
            ):
                after.replay()

    def test_wrong_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mock.csv"
            orig = after.ROOT / "coverage.csv"
            p.write_bytes(orig.read_bytes() + b"PRIVATE_TEST,cloud\n")
            with self.assertRaisesRegex(ValueError, "Historical") as e:
                after.pinned(p, after.PINS["coverage.csv"])
            self.assertNotIn("PRIVATE_TEST", str(e.exception))
            link = Path(tmp) / "ref.csv"
            link.symlink_to(orig)
            with self.assertRaises(ValueError):
                after.pinned(link, after.PINS["coverage.csv"])

    def test_missing_coverage(self):
        bad = after.planner.replay(after.ROOT / "coverage.csv")
        bad["conditional_bound"] = 0.04
        with (
            patch.object(after.planner, "review_stream", return_value=bad),
            self.assertRaises(ValueError),
        ):
            after.replay()


if __name__ == "__main__":
    unittest.main()
