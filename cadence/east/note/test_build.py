"""Prevent drift between the submission package and the numerical certificates."""

import json
import tarfile
import unittest
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import pairwise
from pathlib import Path

from . import build, display


class Paper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = json.loads(build.META.read_bytes())
        cls.source = build.contents(build.BUNDLE.read_bytes())
        cls.doc = json.loads(build.DOC.read_bytes())

    def test_metadata_and_plot(self):
        self.assertEqual(self.state["pages"], 6)
        self.assertEqual(self.state["field_validation"], "PENDING")
        self.assertEqual(self.state["exclusions"], [])
        self.assertEqual(self.state["decision"], "ABSTAIN")
        self.assertEqual(
            self.state["package"], sha256(build.BUNDLE.read_bytes()).hexdigest()
        )
        for name, body in self.source.items():
            self.assertEqual(sha256(body).hexdigest(), self.state["files"][name])
        self.assertTrue(self.source["sensitivity.pdf"].startswith(b"%PDF-"))
        self.assertEqual(display.plot(self.doc), self.source["sensitivity.pdf"])
        for key, cut in (("expanded", 442), ("nominal", 1221)):
            points = display.trace(self.doc, key)
            self.assertEqual(len(points), 301)
            self.assertTrue(all((v > 0) == (x <= cut) for x, v in points))
            self.assertTrue(all(a[1] > b[1] for a, b in pairwise(points)))

    def test_rows(self):
        table = self.source["limits.tex"].decode("ascii")
        counts = Counter(
            len(row.split("&")) for row in table.splitlines() if "&" in row
        )
        self.assertEqual(counts, Counter({5: 10, 4: 6}))
        self.assertIn("G1 small & 2,096 & 1,346 & 442 & ---", table)
        self.assertIn("D1 short & 1,221 & 935 & 1,191 & 903", table)
        self.assertIn("30 Dec & 331.0 & 14.3868876 & 6.7515770 & 5.0775579", table)
        self.assertIn("Expanded & 600 & $-1.220$", table)
        self.assertIn("Fixed & 780 & $+8.304$", table)

    def test_links(self):
        original = self.source["main.tex"]
        build.references(original)
        for target in [
            *build.CITES.values(),
            build.REV,
            r"\input{limits}",
            "sensitivity.pdf",
            "45,783",
        ]:
            with self.subTest(target=target), self.assertRaises(ValueError):
                build.references(original.replace(target.encode(), b"invalid"))

    def test_inventory(self):
        self.assertEqual(build.contents(build.bundle(self.source)), self.source)
        # Read only the named three members. No external images or shared directory.
        for names in (
            build.NAMES[:2],
            build.NAMES + ("private.txt",),
            build.NAMES[::-1],
        ):
            stream = BytesIO()
            with tarfile.open(fileobj=stream, mode="w:gz") as archive:
                for name in names:
                    info = tarfile.TarInfo(name)
                    info.size = 1
                    info.mtime = build.TIME
                    archive.addfile(info, BytesIO(b"x"))
            with self.assertRaisesRegex(ValueError, "archive order"):
                build.contents(stream.getvalue())
        self.assertEqual(Path(build.PUBLISHED).read_bytes()[:5], b"%PDF-")
