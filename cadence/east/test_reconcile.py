"""Private joining, half-us geometry, missed records and lost-frame controls."""

import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from field.frames import Frame

from . import reconcile as audit
from . import returns as east
from .test_returns import csv_stream, example30, samples


def register(entries):
    return (
        "camera,log_commitment\n" + "".join(f"{k},{v}\n" for k, v in entries)
    ).encode()


def csv_reports(*records):
    return csv_stream(*records).getvalue().encode()


def stamp(data):
    return east.timing(io.BytesIO(data))["log_commitment"]


def bundle(evidence, logs=None, contact=None, seal=None):
    row = example30() if contact is None else contact
    names = {"clock-" + row[0] + ".csv": evidence} if logs is None else logs
    reg = register([(row[0], stamp(evidence) if seal is None else seal)])
    return audit.inspect(reg, csv_reports(row), names.__getitem__, set(names))


def make(mid, i, width=22000, jitter=0, shared=2000):
    return Frame(i, mid, width, width, shared, jitter)


class Joining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good = b"".join(samples())
        cls.original = stamp(cls.good)

    def withhold(self, result):
        self.assertFalse(result["field_credit"])
        self.assertEqual(result["field"], "ABSTAIN")
        self.assertEqual(result["exclusions"], [])
        for s in (example30()[0], "23.83", "2026-12-", self.original):
            self.assertNotIn(s, json.dumps(result))

    def test_complete_and_late(self):
        precise = bundle(self.good, seal=self.original)
        self.assertFalse(precise["review_required"])
        self.assertEqual(
            precise["timing_checks_on_matched_contact_pairs"], {"full_timing": 1}
        )
        self.withhold(precise)
        row = example30()
        row[8:14] = [s.replace("15:57", "16:08") for s in row[8:14]]
        late = bundle(self.good, contact=row, seal=self.original)
        # Keep the independent contact-only score even on a late report.
        self.assertEqual(late["primary_scores_from_contacts_only"], 1)
        self.assertEqual(
            late["timing_checks_on_matched_contact_pairs"], {"no_complete_run": 1}
        )
        self.assertTrue(late["review_required"])
        self.withhold(late)

    def test_same_number_of_flagged_frames(self):
        for index, result in (
            (160, "local_only"),
            (5770, "no_complete_run"),
            (5800, "no_complete_run"),
            (5840, "no_complete_run"),
            (8000, "local_only"),
        ):
            with self.subTest(index=index):
                doc = bundle(b"".join(samples(flag=index)))
                self.assertEqual(doc["timing"], {"failed_timing": 1})
                self.assertEqual(
                    doc["timing_checks_on_matched_contact_pairs"], {result: 1}
                )
                self.withhold(doc)

    def test_distant_loss_keeps_clock_evidence(self):
        normal = list(samples(shared=2000))
        row = example30()
        row[2] = "unassessed"
        row[14] = "3000"
        # Each altered stream is independently sealed. Changing the timing
        # bytes after sealing would exercise a different rejection path.
        for changes, expected in (
            ({}, "local_only"),
            ({5: "5000"}, "understated_clock"),
            ({5: "1000"}, "changed_clock"),
            ({5: "1000", 7: "ok"}, "changed_clock"),
            ({5: "5000", 2: ""}, "understated_clock"),
            ({1: "13199"}, "ambiguous_order"),
            ({1: "13198", 2: ""}, "ambiguous_order"),
            ({2: normal[-3].decode().split(",")[2], 1: ""}, "ambiguous_order"),
        ):
            with self.subTest(changes=changes):
                last = normal[-1].decode().strip().split(",")
                last[-1] = "cloud"
                for i, value in changes.items():
                    last[i] = value
                raw = b"".join(normal[:-1]) + (",".join(last) + "\n").encode()
                result = bundle(raw, contact=row)
                self.assertEqual(
                    result["timing_checks_on_matched_contact_pairs"], {expected: 1}
                )
                self.assertEqual(result["review_required"], expected != "local_only")
                self.withhold(result)

    def test_understated_shared_and_no_survey(self):
        row = example30()
        row[14] = "4999"
        result = bundle(self.good, contact=row, seal=self.original)
        self.assertEqual(
            result["timing_checks_on_matched_contact_pairs"], {"understated_clock": 1}
        )
        row[4:8] = [""] * 4
        result = bundle(self.good, contact=row, seal=self.original)
        self.assertEqual(
            result["timing_checks_on_matched_contact_pairs"], {"unscored_pair": 1}
        )
        self.assertEqual(result["primary_scores_from_contacts_only"], 0)
        self.withhold(result)

    def test_swap_change_and_candidate(self):
        first = example30()
        second = example30()
        second[:3] = ["N2", "two_edges", "candidate"]
        other = self.good.replace(b"\n", b"\r\n")
        reg = register([(first[0], self.original), ("N2", stamp(other))])
        clock = {"clock-" + first[0] + ".csv": other, "clock-N2.csv": self.good}
        for remove in (False, True):
            if remove:
                del clock["clock-N2.csv"]
            result = audit.inspect(
                reg, csv_reports(first, second), clock.__getitem__, set(clock)
            )
            self.assertTrue(result["review_required"])
            self.assertEqual(result["timing"]["changed"], 2 - int(remove))
            self.assertEqual(result["secondary_flags"], 1)
            self.assertEqual(result["timing_checks_on_matched_contact_pairs"], {})
            self.withhold(result)

    def test_mismatched_populations(self):
        cases = [
            ["NO_CLOCK", "loss", "unassessed", "111934"] + [""] * 12,
            ["EXTRA", "missing", "ambiguous", "111934"] + [""] * 12,
        ]
        reg = register([("NO_CLOCK", "ABSENT"), ("NOT_FILED", "ABSENT")])
        result = audit.inspect(
            reg, csv_reports(*cases), lambda _: self.fail(), {"clock-OTHER.csv"}
        )
        self.assertEqual(
            [
                result[k]
                for k in (
                    "unregistered_reports",
                    "missing_reports",
                    "unregistered_logs",
                    "secondary_flags",
                )
            ],
            [1] * 4,
        )
        self.assertEqual(result["timing"], {"declared_absent": 2})
        self.assertTrue(result["review_required"])
        self.withhold(result)
        # An honest, explicit absence is retained without fabricating a negative.
        only = register([("NO_CLOCK", "ABSENT")])
        before = audit.inspect(
            only, csv_reports(cases[0]), lambda _: self.fail(), set()
        )
        self.assertFalse(before["review_required"])
        self.assertEqual(before["primary_reports"]["loss"], 1)
        cases[0][2] = "no_candidate"
        after = audit.inspect(only, csv_reports(cases[0]), lambda _: self.fail(), set())
        self.assertTrue(after["review_required"])
        self.withhold(after)

    def test_bad_names_and_reuse(self):
        for ids in ([], ["A", "a"], ["A", "A"], ["A.."], ["../a"], ["-"]):
            with self.assertRaises(ValueError):
                audit.commitments(register((name, "ABSENT") for name in ids))
        cases = [
            [n, "no_primary", "no_candidate", "111934"] + [""] * 12 for n in ("A", "B")
        ]
        reg = register([(r[0], self.original) for r in cases])
        paths = {"clock-" + r[0] + ".csv": self.good for r in cases}
        result = audit.inspect(reg, csv_reports(*cases), paths.__getitem__, set(paths))
        self.assertEqual(result["cameras_sharing_timing_bytes"], 2)
        self.assertTrue(result["review_required"])
        self.withhold(result)

    def test_real_cli_and_redaction(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as p:
            folder = Path(p)
            key = example30()[0]
            (folder / "roster.csv").write_bytes(register([(key, self.original)]))
            report = folder / "contacts.csv"
            report.write_bytes(csv_reports(example30()))
            log = folder / ("clock-" + key + ".csv")
            log.write_bytes(self.good)
            for correct in (True, False):
                if not correct:
                    report.write_bytes(
                        report.read_bytes().replace(b"111934", b"111927")
                    )
                proc = subprocess.run(
                    [sys.executable, "-B", "-m", "cadence.east.reconcile", p],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode, 0 if correct else 2, proc.stdout + proc.stderr
                )
                self.assertEqual(proc.stderr, "")
                self.assertNotIn(p, proc.stdout)
                self.withhold(json.loads(proc.stdout))
            self.assertEqual(log.read_bytes(), self.good)


class Contacts(unittest.TestCase):
    def test_edge_and_shared(self):
        x = (-3000, 103000, 25000, 26000, 74000, 75000, 3000)

        def item(t, width=22000):
            return make(t, 0, width=width)

        self.assertEqual(audit.phase(item(14000), x), "before")
        self.assertEqual(audit.phase(item(14000, 22001), x), "boundary")
        self.assertEqual(audit.phase(item(37000), x), "between")
        self.assertEqual(audit.phase(item(86000), x), "after")
        self.assertEqual(audit.phase(item(11000), x), "before")
        self.assertEqual(audit.phase(item(11000, 22001), x), "outside")

    def test_broken_counter_and_reversed_time(self):
        x = (-90000, 180000, 12000, 12500, 35000, 35500, 3000)
        good = [make(24000 * i, i) for i in range(3)]
        self.assertEqual(audit.support(good, x), "bracketed")
        self.assertEqual(
            audit.support([good[0], good[1], make(48000, 5)], x), "no_complete_run"
        )
        self.assertEqual(audit.support([*good, good[1]], x), "ambiguous_order")
        self.assertEqual(
            audit.support([good[0], None, *good[1:]], x), "no_complete_run"
        )
