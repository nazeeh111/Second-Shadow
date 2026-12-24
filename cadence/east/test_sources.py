"""Check the real event fields and reject shifted or mixed forecasts."""

import unittest

from .. import test_followup
from . import sources as s


def table():
    raw = test_followup.page()
    for a, b in [
        ("111927", "111934"),
        ("3379109745411574528", s.STAR),
        ("23 Dec. 2026 07:15:29", "30 Dec. 2026 15:57:13"),
        ("06 36 57.4055 +21 31 33.491", "06 29 50.6175 +21 33 00.019"),
        ("06 38 36.5928 +21 30 09.398", "06 31 30.0125 +21 31 52.948"),
        ("1.504", "0.152"),
        ("1.10 deg", "1.08 deg"),
        ("-14.71", "-14.95"),
        ("2.1970", "2.1905"),
        ("12.9", "13.2"),
        ("1.9</td>", "1.6</td>"),
        ("1.22", "1.02"),
        ("19.3 deg", "90.0 deg"),
        ("99.0%", "51.5%"),
    ]:
        if a.encode() not in raw:
            raise ValueError(a)
        raw = raw.replace(a.encode(), b.encode())
    return raw


class Verify(unittest.TestCase):
    def test_new_table(self):
        data = table()
        self.assertEqual(len(s.verify_page(data)), 64)
        self.assertRaises(ValueError, s.verify_page, test_followup.page())
        self.assertRaises(ValueError, s.followup.verify, data)
        for a, b in [
            ("15:57:13", "15:57:12"),
            (s.STAR, "3379109745411574528"),
            ("4.30", "4.90"),
            ("14.27", "12.21"),
            ("51.5%", "51.5 deg"),
            ("90.0 deg", "90 percent"),
            ("-14.95", "14.95"),
            ("13.2", "12.9"),
        ]:
            self.assertIn(a.encode(), data)
            self.assertRaises(
                ValueError, s.verify_page, data.replace(a.encode(), b.encode())
            )

    def test_units(self):
        before = table()
        for old, new in [
            (b"0.152 arcsec", b"0.152 deg"),
            (b"1.08 deg", b"1.08 rad"),
            (b" km/s", b" m/s"),
            (b"2.1905 au", b"2.1905 km"),
            (b"14.27 h", b"14.27 min"),
            (b"0.16 h", b"0.16 days"),
            (b"39.4 km", b"39.4 m"),
            (b"4.30 km", b"4.30"),
            (b"38.10 km", b"38.10 au"),
            (b"68.78 km", b"68.78 mas"),
            (b"13.2</td>", b"13.2 %</td>"),
            (b"1.02</td>", b"1.02 s</td>"),
            (b"21 31 52.948", b"21 31 52.948 arcmin"),
            (b"90.0 deg", b"90.0 arcsec"),
            (b"51.5%", b"51.5 deg"),
        ]:
            with self.subTest(case=old):
                self.assertIn(old, before)
                with self.assertRaises(ValueError):
                    s.verify_page(before.replace(old, new, 1))

    def test_new_region(self):
        self.assertEqual(s.m.region(s.STAR), s.REGION)
        self.assertNotEqual(s.m.region(s.cat.DR3)[:4], s.REGION[:4])
        db = s.catalogue()
        self.assertEqual(len(db), 7)
        for key, item in db.items():
            old = [v + "  " + k for k, v in item["files"].items()]
            self.assertRaises(ValueError, s.selected, key, old)
            if key != s.m.DEFAULTS[0]:
                changed = [r.replace("5313", "5312") for r in old]
                self.assertEqual(len(s.selected(key, changed)), len(changed))
                self.assertRaises(ValueError, s.selected, key, changed * 2)
        for n in [int(s.STAR) >> 43]:
            self.assertTrue(
                s.selected(s.m.DEFAULTS[0], ["a" * 32 + f" GaiaSource_{n}-{n}.csv.gz"])
            )
