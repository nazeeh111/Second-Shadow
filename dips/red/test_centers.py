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

    def test_incomplete_or_changed(self):
        r = published((ROOT / "result.json").read_bytes())
        for raw in [b"\0" * 4105, b"\xff" * 4106, b"\xf0" * 4106, b"\0" * 4106]:
            with self.assertRaises(ValueError):
                summarize(r, raw)


if __name__ == "__main__":
    unittest.main()
