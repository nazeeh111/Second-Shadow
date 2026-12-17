"""Negative checks and explicit edge cases from the public replay."""

import base64
import unittest
import zlib

from . import audit, compare_ports, ports


class OpticalTables(unittest.TestCase):
    def test_wrong_table(self):
        mac = (audit.HERE / "macos-profile.b64").read_bytes()
        self.assertRaises(ValueError, ports.profile, "linux", mac)
        for end in (b"x", zlib.compress(b"x")):
            wire = base64.b64encode(base64.b64decode(mac) + end) + b"\n"
            self.assertRaises(ValueError, ports.profile, "macos", wire)
        self.assertRaises(ValueError, ports.profile, "macos", mac[:-1])
        self.assertNotEqual(ports.profile("linux").data, ports.profile("macos").data)

    def test_apple_cannot_replace_registered_output(self):
        self.assertRaises(ValueError, audit.decode, compare_ports.APPLE.read_bytes())

    def test_nested_gap(self):
        for direction in (1, -1):
            moon, left, right = audit.geometry(0, direction, -300000)
            self.assertEqual(abs(moon), 1189882)
            self.assertEqual(right - left, -300000)
            self.assertEqual(audit.BODIES[0] - abs(moon) - audit.BODIES[1], 37478)
            self.assertFalse(audit.has_shutter(left, right))

    def test_threshold_crossing(self):
        linux = (3533, 3637, 3521, 3533, -1, -1)
        mac = (3535, 3639, 3523, 3535, -1, -1)
        block, center = audit.draws()[263]
        self.assertEqual((block, center), (2, 89622415))
        moon, left, right = audit.geometry(center, -1, 25000)
        self.assertEqual(moon, 88107533)
        for row, hit, error in ((linux, True, 54967), (mac, False, 104967)):
            peaks = audit.inspect(row, (left, right))
            self.assertEqual(audit.paired(peaks, center, moon), hit)
            self.assertEqual(peaks[1] - 2 * moon, 2 * error)
            self.assertFalse(audit.has_shutter(left, right))
            self.assertEqual(row[4:], (-1, -1))


if __name__ == "__main__":
    unittest.main()
