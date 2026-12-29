"""Black-box packet regression, including private evidence outside the download."""

import csv
import hashlib
import io
import json
import stat
import subprocess
import sys
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from ..test_returns import csv_stream, example30, samples
from . import bundle

PIN = "2feb0fd02b0285c12b55a426d5f0a0122ecdd5731a754677d82a9b794badb2b3"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("src", "srcset", "action", "formaction"):
                raise ValueError("unexpected resource dependency")
            if name == "href" and value and not value.startswith("#"):
                u = urlsplit(value)
                if u.scheme:
                    if u.scheme != "https" or tag != "a":
                        raise ValueError("unexpected external link")
                elif (
                    u.netloc
                    or not u.path
                    or Path(u.path).is_absolute()
                    or ".." in Path(u.path).parts
                ):
                    raise ValueError("unexpected relative path")
                else:
                    self.targets.append(u.path)


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = bundle.DEST.read_bytes()
        cls.records = bundle.public()
        if bundle.compare(cls.packet, cls.records) != PIN:
            raise ValueError("different release")
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        cls.dir = cls.root / "Aeolia-111934"
        cls.private = cls.root / "not for release"
        cls.private.mkdir()
        with zipfile.ZipFile(io.BytesIO(cls.packet)) as source:
            source.extractall(cls.root)

    def command(self, *args, cwd=None, expected=0):
        call = subprocess.run(
            [sys.executable, "-IB", str(self.dir / "verify.py"), *map(str, args)],
            cwd=cwd or self.root,
            check=False,
            capture_output=True,
            timeout=240,
        )
        self.assertEqual(call.stderr, b"")
        self.assertEqual(call.returncode, expected, call.stdout[:220])
        for token in (
            b"not for release",
            b"clock-A7.csv",
            b"23.83",
            b"PRIVATE_EXAMPLE",
        ):
            self.assertNotIn(token, call.stdout)
        result = json.loads(call.stdout)
        self.assertEqual(result["event"], 111934)
        self.assertEqual(result["field"], "ABSTAIN")
        self.assertEqual(result["exclusions"], [])
        self.assertIs(result["field_credit"], False)
        return result

    def test_member_list_and_blank_forms(self):
        self.assertEqual(self.packet, bundle.render(self.records))
        self.assertEqual(len(self.records), 74)
        with zipfile.ZipFile(io.BytesIO(self.packet)) as archive:
            self.assertEqual(len(set(archive.namelist())), 74)
            for item in archive.infolist():
                self.assertEqual(item.compress_type, 0)
                self.assertTrue(stat.S_ISREG(item.external_attr >> 16))
                self.assertNotIn("..", Path(item.filename).parts)
                self.assertEqual(Path(item.filename).parts[0], "Aeolia-111934")
        for name in ("roster.csv", "contacts30.csv", "timing30.csv"):
            self.assertEqual(len(self.records[name].splitlines()), 1)
        points = list(
            csv.DictReader(io.StringIO(self.records["aeolia30.csv"].decode()))
        )
        self.assertEqual(len(points), 14)
        self.assertTrue(
            all(
                v["deployment"] == "SIMULATED" and v["decision"] == "ABSTAIN"
                for v in points
            )
        )
        raw = self.records["SHA256SUMS"].decode().splitlines()
        self.assertEqual(len(raw), 73)
        for line in raw:
            sha, name = line.split("  ")
            self.assertEqual(
                hashlib.sha256((self.dir / name).read_bytes()).hexdigest(), sha
            )
        added = {**self.records, "clock-A7.csv": b"extra"}
        with self.assertRaises(ValueError):
            bundle.compare(bundle.render(added), self.records)

    def test_every_offline_link(self):
        found = set()
        for name in (
            "index.html",
            "frame-check.html",
            "response30.html",
            "aeolia30.html",
        ):
            parser = Links()
            parser.feed(self.records[name].decode())
            parser.close()
            for t in parser.targets:
                self.assertIn(t, self.records)
                found.add(t)
        self.assertTrue(
            {
                "aeolia30.html",
                "aeolia30.pdf",
                "frame-check.html",
                "response30.html",
                "roster.csv",
                "contacts30.csv",
                "timing30.csv",
            }
            <= found
        )

    def test_offline_clock(self):
        read = self.command(cwd=self.private)
        self.assertTrue(read["complete_clock"])
        self.assertFalse(read["cloud_passed"] or read["absent_credit"])
        self.assertEqual(read["files_verified"], 73)
        self.assertEqual(read["examples"], "synthetic")

    def test_private_readers(self):
        clock = self.private / "clock-A7.csv"
        clock.write_bytes(b"".join(samples()))
        ok = self.command("timing", clock)
        self.assertTrue(ok["passes_timing_only"])
        self.assertRegex(ok["log_commitment"], "^[0-9a-f]{64}$")
        (self.private / "roster.csv").write_bytes(
            self.records["roster.csv"] + ("A7," + ok["log_commitment"] + "\n").encode()
        )
        row = example30()
        row[0] = "A7"
        doc = self.private / "contacts.csv"
        doc.write_text(csv_stream(row).getvalue())
        reports = self.command("contacts", doc)
        self.assertEqual(reports["two_contact_status"]["scored"], 1)
        match = self.command("reconcile", self.private)
        self.assertEqual(
            match["timing_checks_on_matched_contact_pairs"], {"full_timing": 1}
        )
        self.assertNotIn(ok["log_commitment"], json.dumps(match))
        clock.write_bytes(b"".join(samples(flag=5820)))
        bad = self.command("timing", clock, expected=2)
        self.assertNotEqual(ok["log_commitment"], bad["log_commitment"])
        self.assertTrue(
            self.command("reconcile", self.private, expected=2)["review_required"]
        )
        row[2] = "ambiguous"
        doc.write_text(csv_stream(row).getvalue())
        self.assertEqual(
            self.command("contacts", doc, expected=2)["secondary_flags"], 1
        )
        row[3] = "111927"
        doc.write_text(csv_stream(row).getvalue())
        self.assertTrue(self.command("contacts", doc, expected=2)["review_required"])

    def test_changed_member(self):
        target = self.dir / "contacts30.csv"
        saved = target.read_bytes()
        try:
            target.write_bytes(saved + b"unexpected\n")
            self.assertTrue(self.command(expected=2)["review_required"])
        finally:
            target.write_bytes(saved)

    def test_input_boundaries(self):
        for p in (
            self.dir / "timing30.csv",
            self.private / "PRIVATE_EXAMPLE.csv",
            "clock-A7.csv",
        ):
            self.assertTrue(self.command("timing", p, expected=2)["review_required"])


if __name__ == "__main__":
    unittest.main()
