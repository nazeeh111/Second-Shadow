"""Exercise the actual field box and known synthetic primary contacts."""

import io
import json
import math
import subprocess
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from . import check as independent
from . import contacts as c
from . import veto


def example(label="PRIVATE_EXAMPLE", dt=0, radius=2):
    bracket = [
        f"2026-12-23T07:15:{t + dt:02}.{ms}Z" for t in (26, 28) for ms in ("100", "115")
    ]
    return [
        label,
        "two_edges",
        "no_candidate",
        "111927",
        "43.787496",
        "-100",
        "0",
        str(radius),
        "2026-12-23T07:14:59Z",
        "2026-12-23T07:17:02Z",
        *bracket,
        "5000",
        "yes",
    ]


def csv_stream(*records):
    return io.StringIO("\n".join(",".join(x) for x in [c.COLS, *records]))


class Return(unittest.TestCase):
    def test_inherited_plan(self):
        base = Path.read_bytes

        def altered(path):
            return base(path) + (b"change" if path.name == "primary-plan.md" else b"")

        def missing(path):
            if path.name == "primary-plan.md":
                raise FileNotFoundError
            return base(path)

        for change in (altered, missing):
            with (
                patch.object(Path, "read_bytes", change),
                self.assertRaises((OSError, ValueError)),
            ):
                c.read(csv_stream(example()))
        self.assertEqual(
            c.read(csv_stream(example()))["two_contact_status"]["scored"], 1
        )

    def test_blank(self):
        with (veto.HERE / "contacts.csv").open() as src:
            data = c.read(src)
        self.assertEqual(data["reports"], 0)
        self.assertIsNone(data["directions"])
        self.assertFalse(data["field_credit"])

    def test_all_directions(self):
        sample = csv_stream(example("EARLY", -5), example(), example("LATE", 5))
        data = c.read(sample)
        self.assertEqual(
            data["directions"], {"later": 1, "earlier": 1, "includes_zero": 1}
        )
        for token in ("PRIVATE", "EARLY", "LATE", "43.787496", "07:15"):
            self.assertNotIn(token, json.dumps(data))
        self.assertFalse(data["field_credit"])

    def test_clock_error_once(self):
        one = example(radius=0)
        a = c.read(csv_stream(one), True)["private_do_not_publish"][0]
        one[14] = "0"
        b = c.read(csv_stream(one), True)["private_do_not_publish"][0]
        self.assertEqual(a["duration_us"], b["duration_us"])
        self.assertEqual(a["duration_us"], (1985000, 2015000))
        self.assertEqual(
            a["residual_us"], (b["residual_us"][0] - 5000, b["residual_us"][1] + 5000)
        )
        for shift in (F("-0.8"), F("-0.4"), F(0)):
            p = c.north.enclosure(*c.box(F(one[4]), -100, 0, 0), epoch=(shift, shift))[
                -1
            ]
            self.assertLessEqual(a["predicted_us_CA"][0], p[0])
            self.assertGreaterEqual(a["predicted_us_CA"][1], p[1])

    def test_survey(self):
        data = c.box(44, -100, 1200, 10)
        self.assertIsNotNone(data)
        self.assertEqual(data[2], (1190, 1210))
        for lat in (43, 45):
            for lon in (-95, -105):
                for h in (-100, 2500):
                    self.assertIsNotNone(c.box(lat, lon, h, 0))
                    self.assertIsNone(c.box(lat, lon, h, 1))
        self.assertRaises(ValueError, c.box, 44, -101, 103, -1)
        a = example()
        a[4] = "45"
        b = example("noaudit")
        b[-1] = "no"
        d = example("nosurvey")
        d[4:8] = [""] * 4
        data = c.read(csv_stream(a, b, d))
        self.assertEqual(
            data["two_contact_status"],
            {"outside": 1, "unaudited": 1, "unsurveyed": 1, "scored": 0},
        )
        self.assertTrue(data["review_required"])
        self.assertIsNone(data["directions"])

    def test_dropouts_and_candidates(self):
        a = example()
        a[1:3] = ["missing", "unassessed"]
        a[4:] = [""] * 12
        b = list(a)
        b[:3] = ["c", "partial", "candidate"]
        d = c.read(csv_stream(a, b))
        self.assertEqual(d["secondary_flags"], 1)
        self.assertIsNone(d["directions"])
        self.assertTrue(d["review_required"])
        self.assertEqual(d["action"], "REFER FOR INDEPENDENT REDUCTION")
        self.assertFalse(d["field_credit"])

    def test_late_chord_remains_visible(self):
        row = example()
        row[8:14] = [t.replace("07:", "08:") for t in row[8:14]]
        data = c.read(csv_stream(row), True)
        self.assertEqual(data["directions"], {"later": 1})
        self.assertFalse(data["private_do_not_publish"][0]["both_inside_recording"])

    def test_unsafe(self):
        for field, value in [
            (3, "111926"),
            (8, "2026-12-23T07:15:26.099Z"),
            (9, "2026-12-23T07:15:28.119Z"),
            (10, "2026-12-21T07:15:25Z"),
            (12, "2026-12-23T07:15:26.115Z"),
            (5, "nan"),
            (15, ""),
            (7, ""),
        ]:
            row = example()
            row[field] = value
            with self.assertRaises(ValueError):
                c.read(csv_stream(row))
        self.assertRaises(ValueError, c.read, csv_stream(example(), example()))

    def test_private_cli(self):
        cli = [sys.executable, "-B", "-m", "cadence.field23.contacts"]
        for args in (
            ["PRIVATE_NONEXISTENT_LOCATION.csv"],
            ["--unknown", "PRIVATE_IDENTIFIER"],
        ):
            p = subprocess.run(
                cli + args, cwd=veto.ROOT, check=False, capture_output=True
            )
            self.assertEqual(p.returncode, 2)
            self.assertNotIn(b"PRIVATE", p.stdout + p.stderr)


class NoLayout(unittest.TestCase):
    def test_proof(self):
        self.assertEqual(veto.main(), veto.OUT.read_bytes())
        obj = independent.validate()
        self.assertEqual(
            obj["tilt_checks"]["whole_branch_recording_padded"]["uniform_lower_ppb"],
            50783366,
        )
        self.assertEqual(obj["witness_72_km_ppb"]["wide"], [110037217, 110037218])
        self.assertEqual(
            obj["largest_orbit_ppb"]["recording_padded"], [67523557, 67523558]
        )
        self.assertIsNone(obj["station_minimum"])

    def test_two_different_models(self):
        d = json.loads(veto.OUT.read_bytes())["nominal_ppb"]
        self.assertNotEqual(d["GM1.1"], d["GM2.1"])
        self.assertNotEqual(d["DR4.1.primary.1"], d["DR4.1.primary.2"])
        self.assertEqual(d["DR4.1.primary.1"], d["DR4.1.area_equivalent.1"])
        self.assertEqual(d["GM2.2"]["wide"], [0, 0])

    def test_wrong_side(self):
        ratio = F("17.55") / 72
        h = F("14.27")
        direct = 2 * math.asin(float(ratio)) / math.pi - 2400 / (14.27 * 3600)
        self.assertTrue(110037217 < direct * 1e9 < 110037218)
        for pair in ([110037218, 110037219], [110037216, 110037217], [0, 0]):
            self.assertRaises(ValueError, independent.endpoint, pair, ratio, F(1200), h)
        self.assertRaises(
            ValueError,
            veto.tilted,
            F("17.55") / F("139.33"),
            h,
            F(".09"),
            F(".10"),
            F("330.8"),
        )
        self.assertRaises(
            ValueError, veto.tilted, F(".2"), h, F(".07"), F(".09"), F("330.8")
        )


if __name__ == "__main__":
    unittest.main()
