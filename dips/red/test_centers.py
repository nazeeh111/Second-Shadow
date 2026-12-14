import base64
import unittest
from centers import SILENT, pack, classify, tick, summarize, ROOT, published


class Times(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(classify(45, 25, 0.224), ("hit", False, True, True))
        self.assertEqual(classify(46, 25, 0.240), ("hit", False, False, False))
        self.assertEqual(classify(25, 25, 4.0), ("off_center", True, True, False))
        self.assertEqual(classify(SILENT, 25, 0.150), ("silent", False, False, True))
        self.assertEqual(classify(100, SILENT, 0.505), ("hit", False, False, False))
        self.assertEqual(classify(SILENT, SILENT, 5.0), ("silent", False, False, False))
        with self.assertRaises(ValueError):
            classify(45, 25, 0.125)

    def test_compare(self):
        self.assertEqual(
            pack([0, 1], [(0, None), (1, 241)], [None, 241.0]), b"\xff\xff\xbcH"
        )
        for v in [False, float("nan"), -0.5, 241.01, 0.016]:
            with self.assertRaises(ValueError):
                tick(v)
        for trial in [
            [],
            [(0, 0.01)],
            [(1, 0.015)],
            [(0, None)],
            [(0, 0.015), (1, None)],
        ]:
            with self.assertRaises(ValueError):
                pack([0], trial, [0.015])

    def test_changed_times_preserving_all_counts(self):
        from centers import verify_published
        from check import schedule

        raw = bytearray(base64.b64decode((ROOT / "peaks.b64").read_bytes()))
        r = published((ROOT / "result.json").read_bytes())
        self.assertEqual(verify_published(r, raw), (ROOT / "centers.json").read_bytes())
        # Shift a hit on a quiet control by one half-sample towards the injection.
        i, x = next(
            (i, x) for i, (b, x, f, j) in enumerate(schedule()) if b == 26 and f == 1
        )
        pos = slice(2 * i, 2 * i + 2)
        steps = int.from_bytes(raw[pos], "big")
        steps += 1 if steps * 0.005 < x else -1
        raw[pos] = steps.to_bytes(2, "big")
        original = summarize(r, base64.b64decode((ROOT / "peaks.b64").read_bytes()))
        self.assertEqual(summarize(r, raw)["blocks"], original["blocks"])
        with self.assertRaisesRegex(ValueError, "centers or order"):
            verify_published(r, raw)

    def test_incomplete_or_changed(self):
        r = published((ROOT / "result.json").read_bytes())
        for raw in [b"\0" * 4105, b"\xff" * 4106, b"\xf0" * 4106, b"\0" * 4106]:
            with self.assertRaises(ValueError):
                summarize(r, raw)


if __name__ == "__main__":
    unittest.main()
