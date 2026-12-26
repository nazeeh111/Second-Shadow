"""Changing a display bin, star identity or timing interpretation invalidates the audit."""

import copy
import unittest

from . import bearing as b
from . import check_bearing as other


def table():
    rows = [
        ("Star astrometric position with proper motion (ICRF)", b.ICRF),
        ("Star apparent position (date)", b.DATE),
        ("Object astrometric position (ICRF)", b.AST),
        ("Object apparent position (date)", b.APP),
    ]
    return (
        "<table>"
        + "".join(f"<tr><th>{label}</th><td>{text}</td></tr>" for label, text in rows)
        + "</table>"
    ).encode()


class Bearing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = other.prior.load("bearing.json")

    def test_published(self):
        raw = table()
        b.verify_pairs(raw)
        for a, c in (
            (b.ICRF, b.AST),
            (b.AST, b.ICRF),
            (b.DATE, b.APP),
            (b.APP, b.DATE),
            ("Object apparent", "Body apparent"),
            ("Object astrometric", "Object apparent"),
        ):
            with self.subTest(a=a), self.assertRaises(ValueError):
                b.verify_pairs(raw.replace(a.encode(), c.encode()))
        with self.assertRaises(ValueError):
            b.verify_pairs(raw + raw)

    def test_both_programs(self):
        self.assertEqual(b.encode(b.analyze()), b.RESULT.read_bytes())
        other.audit(self.payload)

    def test_individual_coordinate_changes(self):
        for k, v in (
            ("star_offsets", [50, 0]),
            ("object_offsets", [-33, 0.24]),
            ("separation_mas", b.D("152.10")),
            ("bearing_deg", b.D("1.080")),
        ):
            data = copy.deepcopy(self.payload)
            data["at_printed_second"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                other.audit(data)

    def test_time_or_scope(self):
        for k, v in (
            ("min_lead_us", 102000),
            ("max_lead_us", 103500),
            ("nearest_tenth_compatible", True),
            ("nearest_20ms_grid_compatible", True),
        ):
            data = copy.deepcopy(self.payload)
            data["necessary_lead"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                other.audit(data)
        for k, v in (
            ("action", "GO"),
            ("provider_convention_established", True),
            ("path_update", True),
            ("exclusions", ["G2"]),
            ("clock_sha256", "different"),
        ):
            with self.subTest(field=k), self.assertRaises(ValueError):
                other.audit({**self.payload, k: v})

    def test_wrong_star_or_motion(self):
        rows = copy.deepcopy(self.payload)
        rows["directions"]["astrometric"][0] = b.DATE
        with self.assertRaises(ValueError):
            other.audit(rows)
        with self.assertRaises(ValueError):
            b.example(b.ICRF, b.AST, b.parse(b.ICRF), b.parse(b.AST))
        report = other.prior.load("geocenter.json")
        report["sample_and_star_print_limits"]["speed_kms"] = 0.1
        with self.assertRaises(ValueError):
            b.phase_bound(report)

    def test_no_correlated_change(self):
        # An asteroid within the print bin and a correct PA are still
        # insufficient unless they use the same interpolated body.
        data = copy.deepcopy(self.payload)
        data["at_printed_second"]["object_offsets"][0] += b.D("0.05")
        with self.assertRaisesRegex(ValueError, "interpolated"):
            other.audit(data)
