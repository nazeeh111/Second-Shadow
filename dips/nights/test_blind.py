"""Adversarial controls for the six-recording experiment. No ground source signals."""

import base64
import io
import math
import unittest
import zlib
from collections import Counter
from contextlib import redirect_stdout
from decimal import Decimal
from unittest.mock import patch

from dips.gaps import peaks

from . import blind as b
from . import recount as r


class Reader(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(b.normalize([b"-1.0", b" 2", b"4"], set()), [-0.5, 1, 2])
        for row in (
            (b"1", b"-99", b"3"),
            (b"1", b""),
            (b"-2", b"1"),
            (b"NaN", b"1"),
            (b"1", b"2", b"4e13"),
            (b"\xff", b"2"),
            (b"Inf", b"2"),
        ):
            self.assertRaises(b.InvalidSignal, b.normalize, row, {Decimal(-99)})

    def test_native_grid(self):
        delta = 20000
        data = b"".join(f"{k * delta / 1e6:010.6f}".encode() for k in range(12051))
        params = (data, range(0, len(data), 10), (0, 10, set()))
        t = b.timestamps(*params, [0, 20000, 20000, 241000000, "fast"])
        self.assertEqual((len(t), t[0], t[-1]), (12051, 0, 241000000))
        self.assertRaises(
            ValueError, b.timestamps, *params, [0, 19999, 20000, 241000000, "fast"]
        )
        self.assertRaises(
            ValueError,
            b.timestamps,
            data,
            params[1],
            (0, 10, {Decimal(0)}),
            [0, 20000, 20000, 241000000, "fast"],
        )

    def test_second_can_locate_but_cannot_create_a_detection(self):
        class Box:
            def __call__(self, t, exposure):
                return float(abs(t) <= 0.125)

        t = tuple(i * 10000 + i // 2 * 100 for i in range(1700))
        # A strong feature lasting 84 samples consumes BOTH boxes. Shortening
        # it to one scanner width frees the second box on the same grid.
        long_peak = [1.0 if not 120 < i < 205 else 0.2 for i in range(len(t))]
        one_box = [1.0 if not 120 < i < 181 else 0.2 for i in range(len(t))]
        with peaks.scanner() as run:
            for baseline, expected in (
                (long_peak, "off_time"),
                (one_box, "second"),
                ([1.0] * len(t), "first"),
            ):
                plain = run(t, baseline)
                self.assertEqual(plain, peaks.oracle(t, baseline))
                self.assertEqual(plain[0] < 0, expected == "first")
                for q in (1, 2):
                    signal = b.inject(t, baseline, 8_000_000, q, 10000, Box())
                    ans = run(t, signal)
                    self.assertEqual(ans, peaks.oracle(t, signal))
                    pair = tuple(
                        x if x is not None else -1 for x in peaks.centers(t, ans)
                    )
                    self.assertEqual(
                        r.rank(pair, 8_000_000),
                        expected,
                    )
                    self.assertEqual((signal[0], signal[-1]), (1, 1))
        self.assertEqual(long_peak[796], 1)
        self.assertEqual(one_box[796], 1)

    def test_frame(self):
        m, _ = b.audit.inventory()
        t, s = b.schedule(m)
        self.assertEqual(len(t), 49239)
        self.assertEqual(t[1][1:], (3, 185684059, 1, 0))
        self.assertEqual(t[2][1:], (3, 185684059, 2, 0))
        self.assertEqual(t[-1][1:], (5, 224631535, 2, 4095))
        self.assertEqual(s[:4], [19039, 25553, 24313, 25108])


class Limits(unittest.TestCase):
    def test_endpoints_exactly(self):
        def direct(x, k, n):
            return sum(
                math.comb(n, j) * x**j * (r.D - x) ** (n - j) for j in range(k, n + 1)
            )

        for family, n in ((1, 1), (4, 16), (60, 23), (19, 40)):
            for k in range(1, n + 1):
                p = r.lower(k, n, family)
                self.assertLessEqual(direct(p, k, n) * 20 * family, r.D**n)
                self.assertGreater(direct(p + 1, k, n) * 20 * family, r.D**n)
        self.assertEqual(r.lower(4096), 998270)
        self.assertEqual(r.lower(0), 0)
        self.assertRaises(ValueError, r.lower, 4097)

    def test_late_and_absent(self):
        for pair in ((-1, 2), (-1, -2), (-2, -2), (0, 599999), (0, 4_000_001)):
            self.assertRaises(ValueError, r.check, pair, 2000000, False)
        self.assertEqual(r.check((-2, -2), 2000000, True), (-2, -2))
        self.assertRaises(ValueError, r.check, (-1, -1), 2000000, True)
        self.assertEqual(r.rank((1800000, -1), 1000000), "first")
        self.assertEqual(r.rank((1799999, -1), 1000000), "off_time")
        self.assertEqual(r.rank((-1, -1), 1000000), "quiet")

    def test_veto(self):
        pairs = [(2000000, -1), (50000, 1800000)]
        for blank in ((2000000, -1), (300000, 2200000)):
            outcomes = dict(r.keyed(1000000, pairs, blank))
            self.assertEqual(outcomes[1]["veto_first"], 1)
            self.assertEqual(outcomes[2]["veto_second"], 1)
        with patch.object(r, "lower", return_value=0):
            row = r.summarize(
                Counter(
                    quiet=10,
                    off_time=30,
                    first=4000,
                    second=56,
                    control=4,
                    veto_first=2,
                    veto_second=1,
                )
            )
        self.assertEqual(
            [
                row[x]
                for x in (
                    "credited_first",
                    "credited_either",
                    "credited_rescues",
                    "reject_if_silent",
                    "reject_if_neither_matches",
                )
            ],
            [3998, 4053, 55, 10, 40],
        )
        self.assertRaises(ValueError, r.summarize, Counter(quiet=1))

    def test_disclosure(self):
        masks, _ = b.audit.inventory()
        t, order = b.schedule(masks)
        failed = t[-1][0]
        data = bytearray()
        for key, i, x, q, j in t:
            pair = (-1, -1)
            if key == failed:
                pair = (-2, -2)
            elif q == 1:
                pair = (x * 2, -1)
            elif q == 2:
                pair = (x * 2 - 1_000_000, x * 2)
            data.extend(b.PACK.pack(*pair))
        encoded = base64.b64encode(zlib.compress(data)) + b"\n"
        self.assertEqual(r.decode(encoded), data)
        for forged in (
            encoded[:-1],
            base64.b64encode(zlib.compress(data) + b"more") + b"\n",
            base64.b64encode(zlib.compress(data[:-8])) + b"\n",
        ):
            self.assertRaises(ValueError, r.decode, forged)
        meta = {
            "lock": "unit",
            "dispatch_sha256": r.sha(
                b"".join(i.to_bytes(4, "little") for i in order if t[i][0] != failed)
            ),
            "late": {failed: [[masks[failed]["eligible"][0][0], "range"]]},
            "reference_scans": 855 - 128 - 5,
            "decoded_sha256": r.sha(data),
            "field_credit": False,
            "records": 49239,
        }
        with patch.object(r, "pins", return_value="unit"):
            out = r.score(encoded, meta)
            self.assertEqual(out["tables"][failed]["state"], "normalization failed")
            for k, v in out["tables"].items():
                if k == failed or not masks[k]["eligible"]:
                    continue
                self.assertEqual(v["full"]["credited_first"], 4096)
                self.assertEqual(v["half"]["credited_rescues"], 4096)
            with redirect_stdout(io.StringIO()) as output:
                self.assertRaises(
                    ValueError,
                    r.disclose,
                    "0" * 64,
                    r.render(meta),
                    r.render(out),
                    encoded,
                )
                self.assertEqual(output.getvalue(), "")
                first = r.commitment(r.render(meta), r.render(out))
                r.disclose(first, r.render(meta), r.render(out), encoded)
                self.assertIn("NIGHTS-BYTES 0 ", output.getvalue())
            proof = meta["dispatch_sha256"]
            meta["dispatch_sha256"] = "0" * 64
            self.assertRaisesRegex(ValueError, "order", r.score, encoded, meta)
            meta["dispatch_sha256"] = proof
            meta["decoded_sha256"] = "0" * 64
            self.assertRaises(ValueError, r.score, encoded, meta)


if __name__ == "__main__":
    unittest.main()
