"""Exercise input identity, the endpoint directions and the scope of the bound."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import check as c
from . import controls
from . import solve as s


class Earth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = s.FILE.read_bytes()
        cls.body = c.parse(cls.raw)
        cls.rates = cls.body["phase_bound_ppb"]

    def test_production(self):
        self.assertEqual(s.encode(s.build()), self.raw)
        self.assertEqual(c.replay(self.body), 256)
        for table in self.rates.values():
            for branch in ("1", "2"):
                self.assertEqual(table["GM1." + branch], table["GM3." + branch])
                self.assertEqual(table["GM2." + branch], table["GM4." + branch])
            for key in table:
                lo = table[key]["14.50"]
                hi = table[key]["14.95"]
                for test in hi:
                    self.assertGreaterEqual(hi[test][0], lo[test][0])
                for entry in (lo, hi):
                    for kind in ("edge", "near"):
                        self.assertGreaterEqual(
                            entry[kind + "_joined"][0], entry[kind + "_nested"][0]
                        )
        case = self.rates["expanded"]["GM2.1"]
        self.assertEqual(case["14.95"]["near_joined"], [55452619, 55452620])
        self.assertEqual(case["14.50"]["near_joined"], [54392910, 54392911])
        self.assertEqual(
            self.rates["expanded"]["GM1.2"]["14.95"]["near_joined"], [0, 0]
        )
        self.assertEqual(
            sum(
                row["14.50"]["near_joined"][0] > 50000000
                for row in self.rates["expanded"].values()
            ),
            6,
        )

    def test_bounds(self):
        for change in (-1, 1):
            report = deepcopy(self.body)
            row = report["phase_bound_ppb"]["central"]["DR4.1.area_equivalent.1"][
                "14.95"
            ]
            row["edge_joined"] = [a + change for a in row["edge_joined"]]
            with self.assertRaisesRegex(ValueError, "endpoint"):
                c.replay(report)
        doc = deepcopy(self.body)
        cut = doc["GM2.1_expanded_near_joined_5pct_reach_m"]
        cut["14.50"] = cut["14.95"]
        with self.assertRaisesRegex(ValueError, "reach"):
            c.replay(doc)
        with self.assertRaisesRegex(ValueError, "sine range"):
            c.sin_endpoint(c.S, True)
        with self.assertRaises(ValueError):
            s.motion(Q(20), Q(4000), Q(400), Q(14))

    def test_scope(self):
        for field, value in (
            ("exclusions", ["GM2.1"]),
            ("decision", "EXCLUDE"),
            ("field_credit", True),
            ("field_credit", 0),
            ("threshold_ppb", 60000000),
            ("site_reach_km", 6000),
            ("event", 111926),
            ("alignment_rad", "1.08"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.replay({**self.body, field: value})
        incomplete = deepcopy(self.body)
        del incomplete["phase_bound_ppb"]["expanded"]["GM3.2"]
        with self.assertRaisesRegex(ValueError, "model list"):
            c.replay(incomplete)
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            c.parse(b'{"event":111934,"event":111934}')
        self.assertEqual(json.loads(self.raw)["inputs"], s.PINS)
        with TemporaryDirectory() as tmp:
            for k in c.PIN:
                slot = Path(tmp) / k
                slot.parent.mkdir(parents=True, exist_ok=True)
                slot.write_bytes((s.ROOT / k).read_bytes())
            protocol = Path(tmp) / "protocol.md"
            saved = (s.ROOT / "protocol.md").read_bytes()
            protocol.write_bytes(saved.replace(b"1/20", b"1/25"))
            self.assertNotEqual(protocol.read_bytes(), saved)
            with self.assertRaisesRegex(ValueError, "protocol"):
                c.read(Path(tmp))
            with (
                patch.object(s, "ROOT", Path(tmp)),
                self.assertRaisesRegex(ValueError, "protocol"),
            ):
                s.inputs()
            protocol.write_bytes(saved)
            c.read(Path(tmp))
            slot = Path(tmp) / "cadence/targets.json"
            slot.write_bytes(slot.read_bytes().replace(b"14.95", b"14.96"))
            with self.assertRaisesRegex(ValueError, "source"):
                c.read(Path(tmp))

    def test_contacts(self):
        out = controls.verify()
        self.assertGreater(out["min_primary_margin_m"], 0)
        self.assertGreater(out["transverse_miss_margin_m"], 0)
        self.assertEqual(out["grazing_cases"], 768)
        self.assertEqual(out["time_origin_checks"], 1536)
        self.assertGreater(out["uninterrupted_extension_ms"], 0)
        shifts = out["fixed_site_crossings_km"]
        self.assertEqual(len(shifts), 12)
        for i in range(0, 12, 4):
            self.assertLess(max(shifts[i : i + 3]), 2.15)
            self.assertGreater(shifts[i + 3], 2.15)
        self.assertEqual(shifts[1], 0)
        a, b, d = out["gap_us"]
        self.assertLess(a, b)
        self.assertLess(b, d)
        self.assertEqual(b, 0)
