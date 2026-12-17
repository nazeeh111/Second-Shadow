"""Artificial ephemerides test the parser and the restrictions on scope."""

import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .source import TIMES, URL, fetch, read


def response():
    first = """Target body name: 396 Aeolia (A894 XC) {source: JPL#111}
Center body name: Earth (399) {source: DE441}
Center-site name: GEOCENTRIC
 Date__(UT)__HR:MN:SC, , , R.A._(ICRF), DEC_(ICRF), delta, deldot, RA_3sigma, DEC_3sigma, SMAA_3sig, SMIA_3sig, Theta, Area_3sig,
**************
$$SOE
"""
    return (
        first
        + "".join(
            f" {s}, , , 99.750000, 21.500000, 2.2100, -2.4, 0.001, 0.002, 0.002, 0.001, 90.00, 6.3E-06,\n"
            for s in TIMES
        )
        + "$$EOE\n"
    )


def wrap(text):
    return json.dumps(
        {
            "result": text,
            "signature": {"source": "NASA/JPL Horizons API", "version": "1.3"},
        }
    ).encode()


class Input(unittest.TestCase):
    def test_ephemeris(self):
        doc = read(wrap(response()))
        self.assertEqual(doc["orbit"], "JPL111")
        prior = read(wrap(response()).replace(b'"1.3"', b'"1.2"'))
        self.assertEqual(prior["signature"]["version"], "1.2")
        self.assertEqual(doc["samples"], prior["samples"])
        self.assertEqual(len(doc["samples"]), 11)
        self.assertEqual(doc["samples"][0][1], "99.750000")
        self.assertEqual(doc["samples"][-1][0], "2026-Dec-21 00:44:00")
        params = parse_qs(urlparse(URL).query)
        self.assertEqual(params["CENTER"], ["'500@399'"])
        self.assertEqual(params["COMMAND"], ["'396;'"])
        self.assertNotIn("SITE_COORD", params)

    def test_exact_minute_columns(self):
        compact = response().replace("HR:MN:SC", "HR:MN")
        for stamp in TIMES:
            compact = compact.replace(stamp, stamp[:-3])
        self.assertEqual(
            read(wrap(compact))["samples"], read(wrap(response()))["samples"]
        )
        for bad in (
            compact.replace("00:34,", "00:34:01,"),
            compact.replace("00:34,", "00:35,"),
            compact.replace("HR:MN", "HR:MN:SC"),
            compact.replace("HR:MN", "HR"),
        ):
            with self.assertRaises(ValueError):
                read(wrap(bad))

    def test_bad_tables(self):
        for first, second in (
            ("396 Aeolia", "396 Moon"),
            ("Earth (399)", "Mars (499)"),
            ("GEOCENTRIC", "observatory"),
            ("JPL#111", "unknown"),
            ("(UT)", "(TT)"),
            ("R.A._(ICRF)", "R.A._(a-app)"),
            ("SMAA_3sig", "SMIA_3sig"),
            ("00:40:00", "00:39:00"),
            ("2.2100", "2.1E+08"),
            ("2.2100", "nan"),
            ("2.2100", ""),
            ("0.001", "n.a."),
            ("6.3E-06", "1e9999"),
            ("$$SOE", "$$SOE\n$$SOE"),
        ):
            with self.subTest(change=second), self.assertRaises(ValueError):
                read(wrap(response().replace(first, second, 1)))
        short = response().splitlines()
        del short[-2]
        with self.assertRaises(ValueError):
            read(wrap("\n".join(short)))
        with self.assertRaises(ValueError):
            read(wrap(response()).replace(b'"1.3"', b'"190.0"'))

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "evidence"
            p.write_bytes(b"prior")
            with self.assertRaisesRegex(ValueError, "new private destination"):
                fetch(p)
            self.assertEqual(p.read_bytes(), b"prior")


if __name__ == "__main__":
    unittest.main()
