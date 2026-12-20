"""Transport faults must stop scoring even when the first digest is right."""

import base64
import random
import unittest
import zlib

from . import attest as a


def fixtures():
    raw = random.Random(21).randbytes(27_900)
    blob = zlib.compress(raw, 9)
    text = base64.b64encode(blob).decode("ascii")
    notes = [f"summary {len(raw)} {len(text)} {a.seal(raw)}"]
    notes.extend(f"part {i} " + text[i : i + 3000] for i in range(0, len(text), 3000))
    return [{"title": "Sweep answer-d", "message": v} for v in notes], blob, raw


class Transport(unittest.TestCase):
    def test_annotation_cut(self):
        notes, packed, raw = fixtures()
        self.assertGreater(len(notes), 10)
        self.assertEqual(a.decode(notes[::-1], "d"), raw)
        self.assertRaises(ValueError, a.decode, notes[:10], "d")
        self.assertEqual(a.decode(notes[:10][::-1], "d", packed), raw)
        for bad in [notes[0:2] + notes[3:10], notes[1:10], notes[:3] + notes[2:4]]:
            self.assertRaises(ValueError, a.decode, bad, "d", packed)
        self.assertRaises(ValueError, a.decode, notes, "b", packed)
        self.assertRaises(
            ValueError, a.decode, notes[:10], "d", packed[:-1] + bytes([packed[-1] ^ 1])
        )
        notes[1]["message"] = notes[1]["message"][:-1] + "!"
        self.assertRaises(ValueError, a.decode, notes[:10], "d", packed)

    def test_body_and_receipt(self):
        _, packed, raw = fixtures()
        visible = base64.b64encode(packed)[:27000]
        row = {
            "raw_sha256": a.seal(raw),
            "packed_sha256": a.seal(packed),
            "raw_bytes": len(raw),
            "packed_bytes": len(packed),
            "visible_chars": len(visible),
            "prefix_sha256": a.seal(visible),
        }
        a.validate_packed(packed, row, raw)
        for field, value in row.items():
            mutant = {**row, field: 1 if isinstance(value, int) else "0" * 64}
            self.assertRaises(ValueError, a.validate_packed, packed, mutant, raw)
        extra = packed + zlib.compress(raw)
        mutant = {**row, "packed_sha256": a.seal(extra), "packed_bytes": len(extra)}
        self.assertRaises(ValueError, a.validate_packed, extra, mutant, raw)

    def test_metadata(self):
        mark = "9" * 64
        entry = {
            "first_run": 5,
            "confirm_run": 7,
            "revision": a.STUDY,
            "commitment": mark,
        }
        row = {
            "id": 7,
            "job": 20,
            "head_sha": a.STUDY,
            "head_branch": "main",
            "path": a.WORKFLOW,
            "repository": a.REPO,
            "status": "completed",
            "conclusion": "success",
            "step": a.STEP,
            "event": "workflow_dispatch",
            "run_attempt": 1,
            "created_at": a.FLOOR,
            "run_started_at": a.FLOOR,
            "completed_at": "2026-12-20T00:33:44Z",
            "commitment": mark,
            "display_title": "Archive sweep-confirm group c " + mark,
        }
        a.validate(row, "c", "confirm", entry)
        for name, value in [
            ("created_at", "2026-12-19T00:32:00Z"),
            ("conclusion", "failed"),
            ("head_sha", a.PARENT),
            ("job", 0),
            ("run_attempt", 2),
            ("display_title", row["display_title"][:-1] + "a"),
        ]:
            self.assertRaises(
                ValueError, a.validate, {**row, name: value}, "c", "confirm", entry
            )

    def test_history_order(self):
        try:
            book, receipts, bodies = a.offline()
        except FileNotFoundError:
            if (a.HERE / "disclosure.json").exists():
                raise
            self.skipTest("awaiting public disclosure")
        row = receipts["b"]["confirm"]
        row["created_at"] = a.FLOOR
        self.assertRaises(ValueError, a.validate_all, book, receipts, bodies)


if __name__ == "__main__":
    unittest.main()
