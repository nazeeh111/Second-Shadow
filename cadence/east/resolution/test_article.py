"""Use the actual archive and try to change the scientific statements."""

import io
import json
import tarfile
import unittest

from . import article as a


class Submission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = a.TEX.read_bytes()
        cls.doc = json.loads((a.HERE / "limits.json").read_bytes())

    def test_unpacked(self):
        raw = a.BUNDLE.read_bytes()
        self.assertEqual(a.pack(self.body), raw)
        self.assertEqual(a.read_archive(raw), self.body)
        a.verify_source(self.body, self.doc)
        verify = json.loads(a.INDEX.read_bytes())
        self.assertEqual(verify["source"], a.digest(self.body))
        self.assertEqual(verify["pdf"], a.digest(a.PDF.read_bytes()))
        self.assertEqual(verify["study_revision"], a.REV)
        self.assertEqual(verify["pages"], 6)
        self.assertIs(verify["physical_evidence"], False)
        self.assertEqual(verify["exclusions"], [])

    def test_number_time_label_and_citations(self):
        for part in (
            b"270.611707",
            b"0.378",
            b"09:04:11",
            b"08:41:01",
            b"No moon model is excluded.",
            b"at the same observer",
            a.REFERENCES["model"].encode(),
            a.REFERENCES["event"].encode(),
        ):
            self.assertIn(part, self.body)
            with self.subTest(part=part), self.assertRaises(ValueError):
                a.verify_source(self.body.replace(part, b"changed"), self.doc)
        with self.assertRaises(ValueError):
            a.verify_source(self.body + b"\\input{extra}", self.doc)

    def test_no_other_inputs(self):
        for name in ("data.txt", "main.tex", "sub/main.tex"):
            buf = io.BytesIO()
            with tarfile.open(mode="w:gz", fileobj=buf) as t:
                for k in ("main.tex", name):
                    item = tarfile.TarInfo(k)
                    item.size = len(self.body)
                    t.addfile(item, io.BytesIO(self.body))
            with self.assertRaises(ValueError):
                a.read_archive(buf.getvalue())

    def test_invalid_pdf_marker(self):
        data = a.read_archive(a.BUNDLE.read_bytes())
        with self.assertRaises(ValueError):
            a.verify_source(
                data.replace(b"pdfauthor={}", b"pdfauthor={Example}"), self.doc
            )
