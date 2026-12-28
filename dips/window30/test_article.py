"""Boundary controls for the retrospective recording analysis."""

import io
import tarfile
import unittest

from . import article, diagnostic


class Controls(unittest.TestCase):
    def test_endpoint_flags(self):
        def sample(gaps):
            half = {"samples": {"125000": {"gaps": gaps}}}
            return {"screen": {"fractions_by_denominator": {"2": half}}}

        windows = {
            "626626": sample([[3000000, 3000001, True, False], [3000001, 3000002, False, False]]),
            "659626": sample([[326999998, 327000000, False, True]]),
        }
        drawn = [
            (626626, 3000000, False),
            (626626, 3000001, False),
            (659626, 327000000, False),
        ]
        result = diagnostic.gap_chance({"windows": windows}, drawn)
        self.assertEqual(result["rows"], [[626626, 2, 2, 1, 1], [659626, 1, 1, 2, 1]])
        self.assertEqual(result["avoid_ppm_floor"], 999999)

    def test_extra_member(self):
        raw = io.BytesIO()
        with tarfile.open(mode="w:gz", fileobj=raw) as stream:
            for name in ("main.tex", "extra.tex"):
                stream.addfile(tarfile.TarInfo(name))
        with self.assertRaisesRegex(ValueError, "extra"):
            article.extract(raw.getvalue())

    def test_wrong_bibliography(self):
        tex = article.TEX.read_text()
        with self.assertRaisesRegex(ValueError, "reference"):
            article.references(tex.replace("26.4.404", "26.4.405"))

    def test_transposed_limits(self):
        wrong = article.TEX.read_text().replace("81.619 ms", "96.295 ms")
        with self.assertRaisesRegex(ValueError, "table differs"):
            article.verify(wrong)
