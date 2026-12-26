"""Counterexamples to mixing positions or using rounded display values as evidence."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from . import check, compare


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = check.load()

    def change(self, f):
        data = deepcopy(self.files)
        f(*data)
        with self.assertRaises(ValueError):
            check.verify(*data)

    def test_replay(self):
        self.assertEqual(compare.run(), self.files[0])
        self.assertEqual(len(check.verify(*self.files)), 3)

    def test_two_observer_axes_signed_residuals(self):
        q = self.files[0]["systems"]
        for name in ("dr3", "dr4_association"):
            ok = q["iau2006"]["untranslated"][name]
            self.assertTrue(ok["all_eight_inside"] and ok["separation_inside"])
            self.assertFalse(ok["angle_inside"])
            self.assertFalse(q["iau1976"]["untranslated"][name]["all_eight_inside"])
        for item in q.values():
            self.assertFalse(item["witness_at_centers"]["both_strictly_inside"])
            self.assertTrue(
                item["witness_plus_minus_quarter_mas"]["both_strictly_inside"]
            )
        self.assertTrue(q["iau2006"]["untranslated"]["quarter"]["all_eight_inside"])

    def test_use_full_precision_before_formatting(self):
        s = compare.radians(compare.bearing.parse(compare.bearing.DATE))
        b = [s[0], s[1] + 151.500002 * compare.MAS]
        self.assertEqual(compare.measure(b, s)[0], 151.5)
        self.assertTrue(compare.round_test(s, b, s, b)["separation_inside"])
        row = self.files[0]["systems"]["iau2006"]["untranslated"]
        self.assertEqual(row["dr4_association"]["smallest_fraction_left"], 0.21203)

    def test_constructed_example_is_not_a_fit(self):
        q = self.files[0]["systems"]["iau2006"]
        out = q["untranslated"]["rounding_example"]
        self.assertTrue(
            out["all_eight_inside"] and out["separation_inside"] and out["angle_inside"]
        )
        self.assertLess(q["example_astrometric"][1], 1.075)
        self.assertNotIn("rounding_example", q["one_second"]["0"]["same_frame"])
        self.assertNotIn("rounding_example", compare.STARS)

    def test_flipped_shift_or_mixed_origin(self):
        def changed(doc, *_):
            doc["systems"]["iau1976"]["witness_plus_minus_quarter_mas"][
                "translation_mas"
            ][0] *= -1

        def mixed(doc, *_):
            x = doc["systems"]["iau2006"]["one_second"]["0"]
            x["same_frame"]["dr3"] = x["mixed_with_horizons"]["dr3"]

        for bad in (changed, mixed):
            self.change(bad)

    def test_wrong_scale_time_or_earth_rotation(self):
        def bad_time(doc, vectors, *_):
            vectors["samples"]["0"]["context"]["jd_tt"][1] -= 69.184 / 86400

        def wrong_unit(doc, vectors, *_):
            v = vectors["samples"]["1"]["context"]["barycentric_v_over_c"]
            v[1] *= 86400

        def improper(doc, vectors, *_):
            r = vectors["samples"]["-1"]["context"]["iau2006"]
            r[:3] = [-x for x in r[:3]]

        for bad in (bad_time, wrong_unit, improper):
            self.change(bad)

    def test_deflection_and_origins(self):
        def infinite(doc, vectors, *_):
            rows = vectors["samples"]["0"]["directions"]
            rows["jpl"] = rows["infinite"]

        def uncorrected(doc, vectors, *_):
            vectors["samples"]["-1"]["directions"]["chart"]["distant_via_cirs"][0] += (
                0.005
            )

        def sign(doc, vectors, obs, catalog):
            catalog["dr3"]["east_mas"] *= -1

        for bad in (infinite, uncorrected, sign):
            self.change(bad)

    def test_wrong_status_or_extra_authority(self):
        for key, value in (
            ("field_validation", True),
            ("path_correction", True),
            ("confirmed_sites", 1),
            ("action", "DEPLOY"),
            ("provider_method_identified", True),
        ):
            self.change(lambda doc, *_, k=key, v=value: doc.update({k: v}))
        self.change(
            lambda doc, *_: doc["systems"]["iau2006"]["untranslated"]["dr3"].update(
                angle_inside=True
            )
        )

    def test_vector_replay_and_shape(self):
        prev = self.files[1]
        bad = deepcopy(prev)
        bad["samples"]["1"]["directions"]["jpl"]["iau2006"][0] += 1e-11
        with self.assertRaisesRegex(ValueError, "ERFA replay"):
            compare.same_vectors(prev, bad)
        self.change(lambda doc, raw, *_: raw["samples"].pop("1"))

    def test_no_overwrite(self):
        before = [p.read_bytes() for p in (compare.OUT, compare.RAW)]
        with self.assertRaisesRegex(ValueError, "initial capture"):
            compare.run(compare.RAW, write=True)
        self.assertEqual(before, [p.read_bytes() for p in (compare.OUT, compare.RAW)])

    def test_stored_frame_matches_frozen_prior(self):
        with (
            patch.object(compare, "sha", return_value="f" * 64),
            self.assertRaisesRegex(ValueError, "protocol"),
        ):
            compare.pinned()
        self.assertFalse(json.loads(compare.OUT.read_bytes())["exclusions"])


if __name__ == "__main__":
    unittest.main()
