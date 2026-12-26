"""Reject differences between the numerical record and the single-file paper."""

import json
import unittest
from copy import deepcopy

from paper.build import pack

from . import article as a


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads((a.HERE / "bounds.json").read_bytes())
        cls.source = a.TEX.read_bytes()

    def test_archive(self):
        blob = a.BUNDLE.read_bytes()
        self.assertEqual(a.read_archive(blob), self.source)
        self.assertEqual(a.read_archive(pack(self.source)), self.source)
        a.verify_source(self.source, self.model)
        manifest = json.loads(a.INDEX.read_bytes())
        self.assertEqual(manifest["pdf"], a.digest(a.PDF.read_bytes()))
        self.assertEqual(manifest["archive"], a.digest(blob))
        self.assertEqual(manifest["exclusions"], [])
        self.assertIs(manifest["physical_evidence"], False)

    def test_drift(self):
        for old, new in (
            (b"5.545 &", b"5.454 &"),
            (b"7435.180", b"7435.179"),
            (b"25.876", b"25.780"),
            (b"111934", b"111926"),
            (b"staa3077", b"staa3770"),
            (b"2612.04628v1", b"2612.04628v2"),
            (a.REV.encode(), b"main"),
        ):
            self.assertIn(old, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                a.verify_source(self.source.replace(old, new), self.model)
        wrong = deepcopy(self.model)
        wrong["phase_bound_ppb"]["expanded"]["GM3.2"]["14.95"]["near_joined"] = [1, 2]
        with self.assertRaisesRegex(ValueError, "duplicate solution"):
            a.verify_source(self.source, wrong)
