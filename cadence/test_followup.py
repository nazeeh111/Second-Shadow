"""Simulated positive and adverse table checks with public fields only."""

import re
import unittest

from track.test_chart import fixture

from . import followup


def page():
    buf = fixture()
    for old, new in [
        (b"111926", b"111927"),
        (b"21 Dec. 2026 00:38:16", b"23 Dec. 2026 07:15:29"),
        (b"3378935816413954176", b"3379109745411574528"),
        (b"06 39 06.4170 +21 31 03.839", b"06 36 57.4055 +21 31 33.491"),
        (b"06 40 45.5151 +21 29 34.824", b"06 38 36.5928 +21 30 09.398"),
        (b"1.906", b"1.504"),
        (b"-14.50", b"-14.71"),
        (b"2.2023", b"2.1970"),
        (b"13.8", b"12.9"),
        (b"1.3</td>", b"1.9</td>"),
        (b"2.58", b"1.22"),
        (
            b"</table>",
            b"<tr><th>Moon distance to the object</th><td>19.3 deg</td></tr><tr><th>Fraction of illuminated Moon</th><td>99.0%</td></tr></table>",
        ),
    ]:
        if old not in buf:
            raise ValueError(old)
        buf = buf.replace(old, new)
    # Match the provider's dimensioned double-solution rows.
    return re.sub(
        rb"(<tr><th>(?:Estimated separation|Uncertainty in separation|Diameter |Uncertainty in diameter)[^<]+</th>)(.*?)</tr>",
        lambda m: m[1] + m[2].replace(b"</td>", b" km</td>") + b"</tr>",
        buf,
    )


class Chart(unittest.TestCase):
    def test_reject_wrong_lunar_units_and_exchanged_fields(self):
        data = page()
        with self.assertRaisesRegex(ValueError, "public page"):
            followup.checked_page(data)
        for bad in (
            data.replace(b"99.0%", b"0.99%"),
            data.replace(b"19.3 deg", b"99 deg").replace(b"99.0%", b"19.3%"),
            data.replace(b"99.0%", b"99.0"),
            data.replace(b"19.3 deg", b"19.3%"),
            data.replace(b"19.3 deg", b"19.3 23 deg"),
        ):
            with self.assertRaises(ValueError):
                followup.verify(bad)

    def test_keep_both_time_references(self):
        data = page()
        self.assertEqual(len(followup.verify(data)), 64)
        self.assertRaises(ValueError, followup.verify, fixture())
        for old, new in [
            (b"111927", b"111926"),
            (b"07:15:29", b"07:15:29.8"),
            (b"07:15:29", b"07:15:29 revised to 07:20:13"),
            (b"-14.71", b"14.71"),
            (b"19.3 deg", b"18.3 deg"),
            (b"99.0%", b"49.0%"),
            (b"0.16 h", b"0.01 h"),
            (b"14.54 h", b"7.27 h"),
            (b"06 36 57", b"06 36 58"),
            (b"4.30", b"4.31"),
            (b"38.10", b"38.20"),
        ]:
            with self.subTest(old=old):
                self.assertIn(old, data)
                self.assertRaises(ValueError, followup.verify, data.replace(old, new))
        self.assertRaises(ValueError, followup.verify, data + b"Newer prediction")
