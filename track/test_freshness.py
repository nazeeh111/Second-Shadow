"""Mutation checks for optional external reference checks."""

import copy
import json
import unittest
from unittest.mock import patch

from . import freshness as f


class Fresh(unittest.TestCase):
    def test_same_printed_values(self):
        data = f.inputs("track/horizons.json")
        self.assertIn("match", f.consistency({**data, "sha256": "a" * 64}))
        for field in f.LABELS:
            changed = copy.deepcopy(data)
            if field == "samples":
                changed["samples"][-1][-1] += "0"
            else:
                changed[field] = None
            self.assertRaises(ValueError, f.consistency, changed)

    def test_event_signal(self):
        block = b"396 Aeolia <b>111926</b> 21 Dec. 2026 00:38:16 1.906 2.2023 -14.50 06 39 06.4170 +21 31 03.839 3378935816413954176 JPL79"
        self.assertRaises(ValueError, f.check_event, block)
        for changed in (
            block.replace(b"JPL79", b"JPL71"),
            block.replace(b"Aeolia", b"Unknown"),
            block + b" More recent <b>update</b>",
            b"<script>" + block + b"</script>",
        ):
            self.assertRaises(ValueError, f.check_event, changed)
        with patch.object(f, "urlopen") as read:
            self.assertRaises(ValueError, f.retrieve, "https://example.invalid")
            read.assert_not_called()

    def test_article(self):
        meta = {
            "data": {
                "attributes": {
                    "doi": f.VERSION,
                    "state": "findable",
                    "titles": [
                        {
                            "title": "Can a single occultation rule out a satellite of (396) Aeolia?"
                        }
                    ],
                    "publicationYear": 2026,
                }
            }
        }
        f.check_citation(json.dumps(meta))
        meta["data"]["attributes"]["state"] = "draft"
        self.assertRaises(ValueError, f.check_citation, json.dumps(meta))


if __name__ == "__main__":
    unittest.main()
