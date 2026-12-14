from itertools import combinations
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import catalog as cat, diagnostic as d


def fixture():
    v = dict(
        ra=str(cat.RA),
        dec=str(cat.DEC),
        ref_epoch="2016",
        pmra="3",
        pmdec="-5",
        source_id=cat.DR3,
        phot_g_mean_mag="13.5",
        ruwe="2.58",
        ipd_frac_multi_peak="0",
        non_single_star="0",
        duplicated_source="false",
    )
    for key in d.AXES:
        v[key + "_error"] = "1"
    for a, b in combinations(d.AXES, 2):
        v[a + "_" + b + "_corr"] = "0"
    return v


class Field(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(d.separation((359.99, 0), (0.01, 0)), 72)
        self.assertAlmostEqual(d.separation((1, 20), (181, -20)), 648000)
        self.assertAlmostEqual(d.separation((2, 80), (182, 80)), 72000)
        self.assertAlmostEqual(d.separation((120, 12), (120, 12)), 0)
        with self.assertRaises(ValueError):
            d.separation((120, 12), (120, -91))
        with self.assertRaises(ValueError):
            d.plane(1, 20, 181, -20)

    def test_covariance(self):
        row = fixture()
        row["dec_pmdec_corr"] = "-0.5"
        out = d.project(row, 2017.0, 0, 2.0)
        self.assertEqual(
            (out["cross_scale_km"], out["formal_cross_sigma_km"]), (-10.0, 2.0)
        )
        self.assertEqual(d.project(row, 2017.0, 90, 2.0)["cross_scale_km"], 6.0)
        row["ra_dec_corr"] = "1"
        with self.assertRaises(ValueError):
            d.covariance(row)
        row["pmra"] = ""
        self.assertIsNone(d.project(row, 2017.0, 90, 2.0)["formal_cross_sigma_km"])

    def test_aperture(self):
        s = fixture()
        b = dict(s, source_id="2", dec=str(cat.DEC + 1.5 / 3600))
        self.assertAlmostEqual(d.separation(d.position(s), d.position(b)), 1.5)
        a = d.aperture([s, b], s)
        self.assertEqual([r["other_over_target"] for r in a], [0.0, 1.0, 1.0, 1.0, 1.0])
        self.assertIsNone(
            d.aperture([s, dict(b, phot_g_mean_mag="")], s)[1]["other_over_target"]
        )

    def test_ids_and_query(self):
        cat.event()
        for v in ("+3", str(float(cat.DR3)), "01", "0", "NaN", "-4", 3):
            with self.assertRaises(ValueError):
                cat.identifier(v)
        self.assertIn(cat.DR3, cat.query("dr3_neighbourhood")[1])
        with self.assertRaises(ValueError):
            cat.decode(b"HTML error", ["source_id"])
        with tempfile.TemporaryDirectory() as tmp:
            body = (
                ",".join(cat.NEIGHBORS) + "\n1," + cat.DR3 + ",1.2,0,true,false\n"
            ).encode()
            with (
                patch.object(cat, "SERVICES", {"ari": "test"}),
                patch.object(cat, "fetch", side_effect=[body, b"census_n\n2\n"]),
            ):
                with self.assertRaises(ValueError):
                    cat.collect("dr3_neighbourhood", online=True, base=Path(tmp))
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_tabledata(self):
        raw = b'<VOTABLE><RESOURCE><INFO name="QUERY_STATUS" value="OK"/><TABLE><FIELD name="Source_ID"/><DATA><TABLEDATA><TR><TD>3378935816413954176</TD></TR></TABLEDATA></DATA></TABLE></RESOURCE></VOTABLE>'
        self.assertEqual(cat.decode(raw, ["source_id"]), [{"source_id": cat.DR3}])
        for fault in [
            b"<html></html>",
            raw.replace(b"OK", b"OVERFLOW"),
            raw.replace(b"OK", b"ERROR"),
            raw.replace(b"TABLEDATA", b"BINARY2"),
        ]:
            with self.assertRaises(ValueError):
                cat.decode(fault, ["source_id"])

    def test_all_matches(self):
        s = fixture()
        b = dict(
            s,
            source_id="11",
            blended="0",
            unreliable_astrometry="false",
            unreliable_g_photometry="false",
        )
        c = dict(b, source_id="12", blended="1")
        v = dict(
            dr3=[s],
            dr4=[b, c],
            nss=[dict(source_id="12", number_of_pairs="1")],
            dr3_neighbourhood=[
                dict(source_id="11", probable_match="true"),
                dict(source_id="12", probable_match="false"),
            ],
        )
        r = d.summarize(v, {})
        self.assertEqual(len(r["catalog_layers"]["dr4"]), 2)
        self.assertFalse(r["blend_cleared"])
        self.assertFalse(r["path_update"])
        self.assertEqual(r["action"], "ABSTAIN")
        with self.assertRaises(ValueError):
            d.summarize(dict(v, dr4=[b]), {})
