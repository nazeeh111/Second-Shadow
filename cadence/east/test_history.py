"""Do not infer temporal precedence from a current file or overlapping jobs."""

import json
import unittest

from . import history as h


class PublicOrder(unittest.TestCase):
    def test_order(self):
        raw = h.LOG.read_bytes()
        phases = h.check(raw)
        self.assertEqual(len(phases), 7)
        self.assertNotEqual(phases[0], phases[-2])
        with self.assertRaises(ValueError):
            h.check(raw + b"\n")

    def test_wrong_context(self):
        clean = json.loads(h.LOG.read_bytes())
        for i, key, replacement in [
            (0, "head_branch", "staging"),
            (1, "created_at", clean[0]["updated_at"]),
            (2, "run_attempt", 2),
            (3, "conclusion", "skipped"),
            (4, "id", clean[1]["id"]),
            (5, "updated_at", h.WHEN.isoformat()),
            (6, "path", clean[8]["path"]),
            (7, "event", "push"),
            (8, "head_sha", clean[5]["head_sha"]),
        ]:
            with self.subTest(step=i, key=key):
                rows = clean.copy()
                rows[i] = {**rows[i], key: replacement}
                with self.assertRaises(ValueError):
                    h.chronology(rows)
