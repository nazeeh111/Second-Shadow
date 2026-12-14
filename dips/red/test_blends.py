import base64
import struct
import unittest
from random import Random

import blends as b


class Challenge(unittest.TestCase):
    def screen(self):
        original = base64.b64decode((b.ROOT / "peaks.b64").read_bytes())
        old = [i for (i,) in struct.iter_unpack(">H", original)]
        ctrl = {
            n: q
            for (n, t, _, _), q in zip(b.centers.schedule(), old, strict=True)
            if t is None
        }
        return b"".join(
            struct.pack(">H", ctrl[i] if t is None else b.centers.SILENT)
            for i, t, k, j in b.schedule()
        )

    def test_assignment(self):
        rows = b.schedule()
        check = Random(39620261221)
        expected = [(i, None, None, None) for i in (0, 1, 26, 27, 28)]
        for j in range(1024):
            v = b.CONTROL[check.randrange(5)]
            t = 3 + 235 * check.random()
            for k in (
                "full",
                "bright1",
                "bright3",
                "bright10",
                "extra1",
                "half",
                "faint1",
                "faint3",
            ):
                expected.append((v, t, k, j))
        check.shuffle(expected)
        self.assertEqual(rows, expected)
        self.assertEqual(len(set(rows)), 8197)
        z = b.fractions()
        self.assertAlmostEqual(z["faint1"] + z["bright1"], 1)
        self.assertLess(z["faint3"], z["faint1"])
        self.assertLess(z["bright1"], z["extra1"])
        self.assertLess(z["bright10"], z["bright3"])

    def test_withhold(self):
        raw = self.screen()
        r = b.result(raw)
        self.assertEqual(r["action"], "ABSTAIN")
        self.assertFalse(r["field_credit"])
        self.assertTrue(
            all(
                k["counts"]["silent"] == 1024 and k["lower_ppm"]["clear"] == 0
                for k in r["cases"].values()
            )
        )
        for other in (raw[:-2], raw + b"xx", b"\xfd\xff" + raw[2:], b"\x00\x01" * 8197):
            with self.assertRaises(ValueError):
                b.result(other)

    def test_published_if_present(self):
        if (b.ROOT / "blends.json").is_file():
            raw = base64.b64decode((b.ROOT / "blends.b64").read_bytes())
            b.verify(raw)
            with self.assertRaises(ValueError):
                b.verify(self.screen())


if __name__ == "__main__":
    unittest.main()
