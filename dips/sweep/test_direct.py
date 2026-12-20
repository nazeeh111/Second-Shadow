"""Separate implementation and analytic signal controls."""

import struct
import subprocess
import unittest
from array import array

from . import direct as d
from . import filters as f


class Compare(unittest.TestCase):
    def test_tamper(self):
        doc = d.json.loads((d.HERE / "direct.json").read_bytes())
        d.validate(doc)
        value = doc["results"]["25"]["records"]["22"][0]
        value[2] -= 25
        with self.assertRaisesRegex(ValueError, "enumeration"):
            d.validate(doc)
        value[2] = value[3] = 0
        value[4] = value[0][3] - value[0][0]
        with self.assertRaisesRegex(ValueError, "counts"):
            d.validate(doc)

    def test_levels(self):
        for port in d.PORTS:
            y = d.channel(port, 1)
            self.assertEqual(
                list(struct.iter_unpack("<qq", y)), f.trace(port, 125000)[2]
            )

    def test_singleton(self):
        span = bytes(1880001)
        out = d.inspect(span, 1)
        self.assertEqual(out, [[0, 0, 0, 0], [0, 0, 0, 0], 0, 0, 0])
        self.assertEqual(d.inspect(b"\xff" + span[1:], 1)[1], [1] * 4)
        with self.assertRaises(ValueError):
            d.inspect(b"\x11" + span[1:], 1)

    def test_direct_grid(self):
        zero = array("q", [0]) * (25000 * 2)
        full = zero[:]
        for j in range(-750, 750):
            full[2 * (12000 + j)] = full[2 * (12000 + j) + 1] = 700000000000000
        samples = array("q", [1]) * (d.N * 3)
        with d.timegate.staging() as root:
            exe = d.build(root)
            out = subprocess.check_output(
                [exe, "1"],
                input=samples.tobytes() + full.tobytes() + zero.tobytes(),
                timeout=900,
            )
        self.assertEqual(len(out), 1880001 * 6)
        for j in range(3):
            a = out[2 * j * 1880001 : (2 * j + 1) * 1880001]
            self.assertEqual(a.count(15), len(a))
            self.assertEqual(
                d.inspect(a, 1),
                [[0, 0, 235000000, 235000000], [0, 0, 1, 1], 0, 235000000, 0],
            )


if __name__ == "__main__":
    unittest.main()
