"""Input integrity, pairing, masking and confidence limits without network access."""

import math
import random
import unittest

from experiment import plan, shoot, stream, summarize, verify
from telemetry import PHOTOMETRY, acquire, blocks, parse


class Controls(unittest.TestCase):
    def test_integrity_and_invalid_observations(self):
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            parse(b"SIMPLE  = T")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            blocks([[1] * 40] * 3, 1)
        sample = [[42] * 164 for _ in range(4)]
        for col in sample:
            col[80] = 0
        sample[0][45] = 99_999_999
        sample[1][123] = -1
        valid, report = blocks(sample, 1)
        self.assertEqual(valid, {0: [168] * 40})
        self.assertEqual(report["discarded_samples"], 4)
        self.assertEqual(report["rejected"]["2"]["nonpositive"], 1)
        self.assertEqual(report["rejected"]["3"]["out_of_range"], 1)

    def test_count_transform(self):
        r = random.Random(112336)
        self.assertEqual(shoot(50, 0, r), 50)
        self.assertEqual(shoot(50, 1, r), 0)
        with self.assertRaises(ValueError):
            shoot(50, 1.01, r)
        for loss in (-0.1, 0.1, 0.8):
            mean = sum(shoot(100, loss, r) for _ in range(3000)) / 3000
            self.assertLess(abs(mean - 100 * (1 - loss)), 0.65)

    def test_injections_are_paired_and_undisclosed(self):
        old = [1.0] * 800
        taken = {(20, 3): ([100] * 800, 100, old)}
        entries = [
            (20, 3, None, None, None, None, None),
            (20, 3, 10, 1.0, 1, "additive", 0),
            (20, 3, 10, 1.0, 1, "counts", 0),
        ]
        out = list(stream(entries, taken, {1.0: lambda t, dt: float(abs(t) <= 0.15)}))
        self.assertEqual(out[0][2], [1.0] * 800)
        self.assertEqual(out[0][1][0], 0.0125)
        self.assertEqual(out[0][1], out[2][1])
        self.assertEqual(old, [1.0] * 800)
        for _, _, y in out[1:]:
            self.assertLess(y[400], 0.55)
            self.assertEqual(y[450], 1.0)

    def test_matched_counts_and_bounds(self):
        g = summarize(8, 0b0011, 0b0110)
        self.assertEqual((g["counts_gained"], g["counts_lost"]), (1, 1))
        with self.assertRaises(ValueError):
            summarize(8, 0, 1 << 8)
        for n in [256, 1024]:
            row = summarize(n, 0, (1 << n) - 1)
            self.assertEqual(row["additive"]["lower_ppm"], 0)
            self.assertEqual(
                row["counts"]["lower_ppm"], math.floor(1e6 * (1 / 480) ** (1 / n))
            )

    @unittest.skipUnless(
        PHOTOMETRY.exists(), "supply pinned raw FITS for acquisition replay"
    )
    def test_pinned_file(self):
        verify()
        data = acquire(None)
        channels = parse(data)
        with self.assertRaises(ValueError):
            parse(data[:-1] + bytes([data[-1] ^ 1]))
        order, _, windows, digest = plan(channels)
        self.assertEqual(
            digest, "57dd8f411e98f38500053323f11489c783b574bd12d64f740c3bfebdf2ab0d7f"
        )
        self.assertEqual(len(order), 15464)
        self.assertEqual(len(windows["20"]["eligible"]), 102)
        self.assertEqual(windows["241"]["eligible"], [2, 6])
        self.assertEqual(
            sum(v["nonpositive"] for v in windows["20"]["rejected"].values()), 445
        )
        self.assertEqual(
            sum(v["out_of_range"] for v in windows["20"]["rejected"].values()), 36
        )


if __name__ == "__main__":
    unittest.main()
