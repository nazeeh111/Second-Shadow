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
        cls.doc = [
            json.loads((a.HERE / (k + ".json")).read_bytes())
            for k in ("report", "signed", "array")
        ]

    def test_unpacked(self):
        raw = a.BUNDLE.read_bytes()
        self.assertEqual(a.pack(self.body), raw)
        self.assertEqual(a.read_archive(raw), self.body)
        a.verify_source(self.body, *self.doc)
        verify = json.loads(a.INDEX.read_bytes())
        self.assertEqual(verify["source"], a.digest(self.body))
        self.assertEqual(verify["pdf"], a.digest(a.PDF.read_bytes()))
        self.assertEqual(verify["study_revision"], a.REV)
        self.assertEqual(verify["pages"], 7)
        self.assertIs(verify["physical_evidence"], False)
        self.assertEqual(verify["exclusions"], [])

    def test_number_time_label_and_citations(self):
        for part in (
            b"1.86559737",
            b"13:36:13",
            b"8.332441",
            b"2.0945285",
            b"0.823280255701802",
            b"443.781",
            b"87.467394",
            b"99.7697",
            b"3376075917951396096",
            b"36.386",
            b"112.520pt",
            b"No satellite is excluded.",
            b"clouded recording gives no negative evidence.",
            b"\\core{270}{24}{$+69$}",
            a.REFERENCES["buie"].encode(),
            a.REFERENCES["recovery"].encode(),
            a.REFERENCES["model"].encode(),
            a.REFERENCES["event"].encode(),
        ):
            self.assertIn(part, self.body)
            with self.subTest(part=part), self.assertRaises(ValueError):
                a.verify_source(self.body.replace(part, b"changed"), *self.doc)
        with self.assertRaises(ValueError):
            a.verify_source(self.body + b"\\input{extra}", *self.doc)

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
                data.replace(b"pdfauthor={}", b"pdfauthor={Example}"), *self.doc
            )
