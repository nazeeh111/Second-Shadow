"""Guard the two geocentric requests against plausible substitutions."""

import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from track import source
from track.test_source import response, wrap

from . import orbit


def artificial():
    r = response().split("$$SOE")[0] + "$$SOE\n"
    line = response().split("$$SOE\n")[1].splitlines()[0]
    return (
        r
        + "".join(
            line.replace(source.TIMES[0], value).replace("99.750000", "97.500000")
            + "\n"
            for value in source.EAST_TIMES
        )
        + "$$EOE\n"
    )


class East(unittest.TestCase):
    def test_url(self):
        orbit.check_plan()
        early = parse_qs(urlsplit(source.URL).query)
        late = parse_qs(urlsplit(source.EAST_URL).query)
        self.assertEqual(
            late,
            dict(
                early,
                START_TIME=["'2026-12-30 15:54'"],
                STOP_TIME=["'2026-12-30 16:01'"],
                STEP_SIZE=["'28'"],
            ),
        )
        self.assertNotIn("SITE_COORD", late)
        self.assertEqual(late["CENTER"], ["'500@399'"])

    def test_samples(self):
        sample = artificial()
        captured = source.read(wrap(sample), east=True)
        self.assertEqual(len(captured["samples"]), 29)
        self.assertEqual(captured["samples"][1][0], "2026-Dec-30 15:54:15")
        self.assertEqual(captured["samples"][-1][0], "2026-Dec-30 16:01:00")
        self.assertEqual(captured["url"], source.EAST_URL)
        with self.assertRaisesRegex(ValueError, "new orbit"):
            orbit.previous(captured)
        orbit.previous(dict(captured, orbit="JPL79"))
        with self.assertRaises(ValueError):
            source.read(wrap(sample))
        with self.assertRaises(ValueError):
            source.read(wrap(response()), east=True)
        for a, b in (
            ("15:57:15", "15:57:13"),
            ("15:54:30", "15:54:15"),
            ("97.500000", "99.750000"),
            ("HR:MN:SC", "HR:MN"),
            ("(UT)", "(TT)"),
            ("(ICRF)", "(apparent)"),
            ("GEOCENTRIC", "station"),
            ("Aeolia", "Kalliope"),
            ("DE441", "bad"),
        ):
            with self.subTest(a=a), self.assertRaises(ValueError):
                source.read(wrap(sample.replace(a, b, 1)), east=True)

    def test_registered_milliseconds(self):
        raw = artificial()
        ms = raw.replace("HR:MN:SC", "HR:MN:SC.fff")
        for when in source.EAST_TIMES:
            ms = ms.replace(when + ",", when + ".000,")
        self.assertEqual(
            source.read(wrap(ms), east=True)["samples"],
            source.read(wrap(raw), east=True)["samples"],
        )
        for wrong in (
            ms.replace("15:57:15.000", "15:57:15.001"),
            ms.replace("15:57:15.000", "15:57:14.999"),
            ms.replace(".fff", ""),
            ms.replace(".000,", ","),
            ms.replace(".fff", ".ff"),
            ms.replace(".fff", ".ffffff"),
        ):
            with self.assertRaises(ValueError):
                source.read(wrap(wrong), east=True)

    def test_keep_prior(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "capture.json"
            path.write_bytes(b"prior chart")
            with self.assertRaisesRegex(ValueError, "new private destination"):
                orbit.collect(path, fetch=True)
            self.assertEqual(path.read_bytes(), b"prior chart")
