"""Check archive-record limits independently from the observation gate."""

import json
import unittest
from itertools import product

from scope import HERE, PIN, admit, audit, digest, overlap, parse, summary

HEADER = "Date\tDur\tNp\tNum\tSeq\ntext\ts\t\t\t\n---\t--\t--\t--\t-\n"
ITEM = "2024-01-21 12:10:11.11\t240.00\t9600\t99999\t42\n"


class IndexTests(unittest.TestCase):
    def test_reader_rejects_duplicates_and_unknown_columns(self):
        self.assertEqual(parse(HEADER + ITEM), [("2024-01-21", 99999, 24000, 9600, 42)])
        for invalid in (
            HEADER + ITEM + ITEM,
            HEADER.replace("Dur", "Other") + ITEM,
            HEADER + ITEM.replace("9600", "9600\t1"),
            HEADER + ITEM.replace("240.00", "-1"),
        ):
            with self.assertRaises(ValueError):
                parse(invalid)

    def test_exact_gates(self):
        for window, d, n in product((20, 240, 241), (-1, 0, 1), (-1, 0, 1)):
            row = ("2024-01-01", 5, window * 100 + d, window * 40 + n, 1)
            self.assertEqual(admit(row, window), d >= 0 and n >= 0)
        self.assertEqual(summary([])["max_samples"], None)

    def test_allow_no_station_identification(self):
        sample = parse(HEADER + ITEM)
        pds = [
            ("2024-01-21", 99999, True),
            ("2024-01-21", 99999, False),
            ("2024-01-22", 0, False),
            ("2024-01-22", 99999, True),
        ]
        d = overlap(pds, sample)
        self.assertEqual(d["matched_keys"], 1)
        self.assertEqual(d["events_with_proxy"], 2)
        self.assertEqual(d["flagged_with_proxy"], 1)
        self.assertEqual(d["same_day_repeated_keys"], 1)
        self.assertEqual(d["matched_pass_241"], 0)
        self.assertEqual(d["matched_pass_240"], 1)
        self.assertNotIn("99999", json.dumps(audit(sample, pds)))

    def test_published_limits(self):
        source = HERE / "catalog.json"
        self.assertEqual(
            digest(source),
            "80be42090e457eb6a1cf420a094a1b1720670e3ff62d7bb4d74bc4b3f4786816",
        )
        record = json.loads(source.read_bytes())
        self.assertIs(record["field_credit"], False)
        self.assertEqual(record["field"], "ABSTAIN")
        self.assertEqual(record["pds_sha256"], PIN)
        self.assertEqual(digest(HERE / "plan.md"), record["protocol_sha256"])
        for part in ("all", "2024_2025"):
            stats = record[part]
            self.assertLess(stats["max_samples"] * 25, 240000)
            for window in ("240", "241"):
                self.assertEqual(stats[window]["samples"], 0)
                self.assertEqual(stats[window]["both"], 0)
            self.assertLessEqual(stats["241"]["duration"], stats["240"]["duration"])
        p = record["pds_proxy"]
        previous = json.loads((HERE.parent / "data/archive.json").read_bytes())[
            "holdout"
        ]
        self.assertEqual(p["events"], previous["events"])
        self.assertEqual(p["flagged"], len(previous["satellite_flag"]))
        self.assertEqual(p["matched_pass_240"], 0)
        self.assertNotIn("observ", json.dumps(record).lower())


if __name__ == "__main__":
    unittest.main()
