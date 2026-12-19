"""Positive table control and faults that a free-text search would miss."""

import hashlib
import unittest
from unittest.mock import patch

from . import chart


def fixture():
    # Minimal test vocabulary and the numerical inputs of the frozen event.
    rows = [
        ["Occultation event id", "111926"],
        ["Date at closest approach", "21 Dec. 2026 00:38:16"],
        ["(ID) Object", "(396) Aeolia"],
        ["Star position (ICRF)", "06 39 06.4170 +21 31 03.839"],
        ["Star apparent position", "06 40 45.5151 +21 29 34.824"],
        ["Prediction source", "JPL79"],
        ["Stellar catalogue", "GaiaDR3"],
        ["Star source ID", "3378935816413954176"],
        ["C/A", "1.906 arcsec"],
        ["P/A", "1.10 deg"],
        ["Velocity", "-14.50 km/s"],
        ["Geocentric distance", "2.2023 au"],
        ["Star G magnitude", "13.8"],
        ["Magnitude drop", "1.3"],
        ["Primary diameter", "39.4 km"],
        ["RUWE", "2.58"],
        ["Wobble period", "14.54 h", "14.27 h"],
        ["Uncertainty in wobble period", "2.29 h", "0.16 h"],
        ["SNR", "3.1", "3.0"],
    ]
    for i, a, b, c, d, e, f, g, h in [
        (1, "125.60", "104.78", "68.78", "34.55", "4.80", "4.30", "0.07", "0.06"),
        (2, "570.96", "174.68", "519.31", "110.33", "38.00", "38.10", "1.51", "1.07"),
    ]:
        rows.extend(
            [
                [f"Estimated separation {i}", a, b],
                [f"Uncertainty in separation {i}", c, d],
                [f"Diameter (sol° {i})", e, f],
                [f"Uncertainty in diameter (sol° {i})", g, h],
            ]
        )
    return (
        "<table>"
        + "".join(
            "<tr><th>"
            + key
            + "</th>"
            + "".join(f"<td>{v}</td>" for v in data)
            + "</tr>"
            for key, *data in rows
        )
        + "</table>"
    ).encode()


class Checked(unittest.TestCase):
    def test_two_gates(self):
        buf = fixture()
        chart.compare(buf)
        self.assertRaisesRegex(ValueError, "response changed", chart.check_event, buf)
        with patch.object(chart, "PAGE", hashlib.sha256(buf).hexdigest()):
            self.assertIn("111926", chart.check_event(buf))
            self.assertRaisesRegex(
                ValueError, "response changed", chart.check_event, buf + b"\n"
            )
            self.assertRaises(
                ValueError, chart.check_event, buf + b" More recent <b>update</b>"
            )

    def test_stale_numbers_elsewhere(self):
        s = fixture()
        for old, new in (
            (b"111926", b"1119269"),
            (b"JPL79", b"JPL71"),
            (b"21 Dec.", b"23 Dec."),
            (b"00:38:16", b"00:38:15"),
            (b"-14.50", b"14.50"),
            (b"1.906", b"1.9061"),
            (b"03.839", b"03.893"),
            (b"34.824", b"34.842"),
            (b"14.27 h", b"14.29 h"),
            (b"14.54 h</td><td>14.27 h", b"14.27 h</td><td>14.54 h"),
            (b"4.30", b"43.00"),
            (b"38.10", b"38.01"),
            (b"104.78", b"104.87"),
            (b"519.31", b"519.13"),
            (b"0.16 h", b"0.17 h"),
            (b"13.8", b"13.9"),
            (b"2.58", b"1.00"),
            (b"JPL79", b"<script>JPL79</script>"),
        ):
            with self.subTest(old=old):
                changed = s.replace(old, new)
                self.assertNotEqual(changed, s)
                self.assertRaises(
                    ValueError,
                    chart.compare,
                    changed + b"<footer>" + old + b"</footer>",
                )

    def test_ambiguous_rows(self):
        s = fixture()
        self.assertRaises(ValueError, chart.compare, s + s)
        self.assertRaises(ValueError, chart.compare, s.replace(b"<td>3.0</td>", b""))
        self.assertRaises(
            ValueError, chart.compare, s.replace(b"39.4 km", b"39.4 to 42.8 km")
        )
        self.assertRaises(
            ValueError, chart.compare, s.replace(b"14.27 h", b"14.27 h 14.19 h")
        )
        self.assertRaises(ValueError, chart.compare, s.replace(b"SNR", b"lost"))
        self.assertRaises(ValueError, chart.compare, b"<script>" + s + b"</script>")


if __name__ == "__main__":
    unittest.main()
