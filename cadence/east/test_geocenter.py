"""Negative controls on the frozen geocentric comparison and its error budget."""

import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch

from field.catalog import encode

from . import check_orbit as other
from . import geocenter as calc


class Geometry(unittest.TestCase):
    def test_exact_replay(self):
        shown = calc.analyze()
        self.assertEqual(encode(shown), calc.RESULT.read_bytes())
        self.assertEqual(shown["grid"][0]["segment"], 12)
        self.assertLess(shown["grid"][0]["delta_impact_km"], -1)
        self.assertGreater(shown["grid"][0]["delta_time_s"], 0)
        other.audit(other.load("geocenter.json"))

    def test_late_credit(self):
        report = other.load("geocenter.json")
        for field, wrong in (
            ("confirmed_sites", 1),
            ("field_validation", True),
            ("exclusion", True),
            ("path_update", True),
            ("action", "GO"),
            ("event", 111927),
            ("samples_sha256", report["stellar_sha256"]),
            ("clock_sha256", report["forecast_sha256"]),
            ("recording_utc", ["15:54:46", "16:00:15"]),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "scope"):
                other.audit({**report, field: wrong})

    def test_retiming_rejected(self):
        report = other.load("geocenter.json")
        for name in ("clock.json", "forecast.json"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                for key in ("forecast.json", "clock.json"):
                    raw = (other.BASE / key).read_bytes()
                    if name == key:
                        self.assertIn(b"15:54:45", raw)
                        raw = raw.replace(b"15:54:45", b"15:54:46")
                    (base / key).write_bytes(raw)
                with (
                    patch.object(calc, "HOME", base),
                    self.assertRaisesRegex(ValueError, "changed"),
                ):
                    calc.frozen()
                with (
                    patch.object(other, "BASE", base),
                    self.assertRaisesRegex(ValueError, name),
                ):
                    other.audit(report)

    def test_numerical_controls(self):
        report = other.load("geocenter.json")
        cases = [
            (("checked", "abs_time_lt_1s"), False),
            (("grid", 0, "delta_time_s"), D("0.04334")),
            (("grid", 0, "normal_deg"), D("1.08")),
            (("grid", 1, "distance_km"), D("240.36")),
            (("sample_print_limits", "time_s"), D("0.001")),
            (("sample_and_star_print_limits", "impact_km"), D("1.9")),
            (("sample_print_limits", "support_km"), D(".012")),
            (("orbit_ellipse_normal_along_km", 1, 1), D("1.36345")),
            (("seconds_northward_along_km", 12, 1), D("0.0")),
            (("reference_normal_residual_km", "dr4"), D("-.5692944")),
            (("ra_dec_signs_delta_impact_km_time_s", 0, 0), 1),
        ]
        for path, value in cases:
            bad = deepcopy(report)
            cursor = bad
            for key in path[:-1]:
                cursor = cursor[key]
            cursor[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                other.audit(bad)

    def test_ellipse_fields(self):
        target, rows, _ = calc.inputs()
        star = calc.c.reference(target["astrometric"])
        fit = calc.c.closest(calc.positions(rows, target["astrometric"]), 15)
        for field, wrong in ((4, "0.001"), (8, "90.0"), (9, "0.0000250")):
            wrong_rows = deepcopy(rows)
            wrong_rows[6][field] = wrong
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "ellipse"),
            ):
                calc.projections(fit, wrong_rows, star)

    def test_long_sky_displacement_breaks_isolation(self):
        target, rows, _ = calc.inputs()
        points = calc.positions(rows, target["astrometric"])
        fit = calc.c.closest(points, 15)
        with self.assertRaisesRegex(ValueError, "unisolated"):
            calc.stress(fit, rows, points, calc.c.ARCSEC)
