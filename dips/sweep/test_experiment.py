"""Test both complete pipelines on signals created for these controls."""

import base64
import contextlib
import io
import unittest
from decimal import Decimal
from unittest.mock import patch

from dips.gaps import peaks

from . import experiment as e
from . import scan, score, veto


class Data(unittest.TestCase):
    def test_decimal_scale(self):
        vec, m = e.parse([b"0.25", b"9.0e-1", b"+1", b"-0.01"], set())
        self.assertEqual(list(vec), [k * veto.SIGNAL for k in [25, 90, 100, -1]])
        self.assertEqual(m, 25 * veto.SIGNAL)
        for v in (b"1.23", b"\xff", b"1e89", b"nan", b"32842222222222"):
            self.assertRaises(e.Unusable, e.parse, [b"1", v, b"1"], {Decimal("1.23")})
        self.assertRaises(e.Unusable, e.parse, [b"-4", b"0", b"1"], set())

    def test_dispatch(self):
        key = "unseen-input"
        ids = [2, 19, 101]
        tasks, order = e.schedule(key, ids)
        check, again = score.placements(key, ids)
        self.assertEqual(e.package(tasks), e.package(check))
        self.assertEqual(order, again)
        self.assertNotEqual(order, sorted(order))
        self.assertEqual(len(order), 3 + 3 * 1024)

    def test_commit_without_disclosing(self):
        doc = {
            "group": "b",
            "decision": "ABSTAIN",
            "field_credit": False,
            "test": 123456789,
        }
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch("dips.sweep.source.expose") as sink:
            e.finish(doc, "commit")
            self.assertNotIn("123456789", buf.getvalue())
            self.assertIn(e.tag(doc), buf.getvalue())
            self.assertRaises(ValueError, e.finish, doc, "confirm", "f" * 64)
            sink.assert_not_called()
            e.finish(doc, "confirm", e.tag(doc))
            sink.assert_called_once_with("answer-b", doc)

    def test_answer_alphabet(self):
        self.assertRaises(ValueError, score.unravel, 54)
        self.assertRaises(ValueError, score.unravel, 2)
        self.assertRaises(ValueError, score.unravel, 3)
        self.assertRaises(ValueError, score.unravel, 197)
        self.assertEqual(score.unravel(54 + 2 + 3 + 18), ((2, 1, 2), 2, 0))

    def test_controls_and_requests(self):
        ids = list(range(0, 241000001, 25000))
        x, m = e.parse([b"1.000"] * len(ids), set())
        window = e.prepare(ids, x, m, 25000)
        mask = {"eligible": [[2, 25000, 25000, 241000000, "fast"]]}
        with scan.scanner() as observe, peaks.scanner() as reference:
            results = e.solve("known-noiseless", {2: window}, observe, reference, n=5)
        checks = score.analyze("known-noiseless", mask, results, 5)
        self.assertTrue(checks["passes"])
        for d in ("1", "2"):
            cell = checks["cells"][d]
            self.assertTrue(cell["all_centers"])
            self.assertEqual(cell["tests"]["local"]["matched"], 5)
            self.assertEqual(cell["tests"]["local"]["away_from_control"], 5)
        self.assertEqual(checks["cells"]["4"]["tests"]["local"]["silent"], 5)
        bad = bytearray(base64.b64decode(results["trial_bytes"]))
        bad[0] = 54
        results["trial_bytes"] = base64.b64encode(bad).decode("ascii")
        results["trials_sha256"] = e.seal(bad)
        with self.assertRaises(ValueError):
            score.analyze("known-noiseless", mask, results, 5)
        with self.assertRaises(ValueError):
            score.analyze("known-noiseless", mask, {"withheld": {"0": "median"}}, 5)
        self.assertFalse(
            score.analyze("known-noiseless", mask, {"withheld": {"2": "median"}}, 5)[
                "passes"
            ]
        )


if __name__ == "__main__":
    unittest.main()
