"""Independent checks for the 23 December stellar field. Synthetic stars only."""

import csv
import gzip
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from field import catalog as cat

from . import stellar as s


def artificial(key=s.STAR, arcsec=0):
    return {
        **{k: "0" for k in (*cat.COMMON, *cat.EXTRA["dr3"], *cat.EXTRA["dr4"])},
        "source_id": key,
        "ra": str(s.ORIGIN[0]),
        "dec": str(s.ORIGIN[1] + arcsec / 3600),
        "ruwe": "1.1",
        "phot_g_mean_mag": "12",
        "ref_epoch": "2016",
        "ra_error": "0.5",
        "dec_error": "0.5",
        "pmra_error": "0.1",
        "pmdec_error": "0.1",
    }


class Scalar(unittest.TestCase):
    def test_star_and_partition(self):
        pins = s.fixed()
        self.assertEqual(len(pins), 8)
        self.assertNotEqual(s.STAR, cat.DR3)
        self.assertLess(s.ORIGIN[0], 99.3)
        self.assertEqual(s.manifest.region(s.STAR), "5313022001031")
        self.assertRaises(ValueError, s.index, [artificial(), artificial()])
        self.assertRaises(ValueError, s.index, [artificial(str(float(s.STAR)))])

    def test_field_and_light(self):
        a, b, c, d = [
            artificial(str(int(s.STAR) + k), w)
            for k, w in enumerate([0, 0.4, 2.7, 4.5])
        ]
        b["phot_g_mean_mag"] = "14.5"
        c["phot_g_mean_mag"] = ""
        self.assertTrue(s.nearby(artificial(arcsec=179.99)))
        self.assertFalse(s.nearby(artificial(arcsec=180.01)))
        r = s.source(a, s.index([a, b, c, d]))
        self.assertEqual(r["nearest_arcsec"], 0.4)
        self.assertEqual([v["count"] for v in r["aperture"]], [1, 1, 2, 3, 3])
        self.assertEqual(
            [v["other_over_target"] for v in r["aperture"]],
            [0.1, 0.1, None, None, None],
        )
        with (
            patch.object(s.recheck, "angle", return_value=1.00000000001),
            patch.object(s.diag, "separation", return_value=0.99999999999),
        ):
            self.assertRaises(ValueError, s.distance, (0, 0), (0, 0))

    def test_projection(self):
        base = artificial()
        result = s.motion(base)
        dt = s.diag.julian_year(s.EPOCH) - 2016
        self.assertAlmostEqual(
            result["formal_sigma_km"], math.hypot(0.5, dt * 0.1) * s.SCALE, places=5
        )
        self.assertEqual(result["cross_relative_to_chart_km"], 0)
        self.assertIsNone(s.motion({**base, "pmra": ""}))
        self.assertIsNone(s.motion({**base, "pmra_error": ""})["formal_sigma_km"])
        self.assertRaises(ValueError, s.motion, {**base, "ra_dec_corr": "2"})

    def test_unresolved_association(self):
        a = artificial()
        j = str(int(s.STAR) + 3)
        bad = {j: {"probable_match": "false"}}
        report = s.summarize({s.STAR: a}, {}, bad, {}, {})
        self.assertEqual(report["unresolved_link_count"], 1)
        self.assertIs(report["dr4_associations"][0]["probable"], False)
        self.assertFalse(report["complete_cone"] or report["blend_cleared"])
        self.assertEqual(report["action"], "ABSTAIN")


class Parquet(unittest.TestCase):
    def test_all_products(self):
        import duckdb

        with (
            TemporaryDirectory() as tmp,
            duckdb.connect(":memory:", config={"threads": "1"}) as con,
        ):
            folder = Path(tmp)
            inputs = {"dr3": [folder / "test.gz"]}
            a = artificial()
            b = artificial(str(int(s.STAR) + 1), 0.3)
            c = artificial(str(int(s.STAR) + 2), 1.2)
            far = artificial(str(int(s.STAR) + 3), 500)
            with gzip.open(inputs["dr3"][0], "wt") as out:
                fields = cat.COMMON + cat.EXTRA["dr3"]
                table = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
                table.writeheader()
                table.writerows([a, b] + [far] * 4097)

            def make(key, items):
                out = folder / (key + ".parquet")
                columns = items[0]
                fields = ",".join(
                    '"'
                    + v
                    + '" '
                    + (
                        "bigint"
                        if v.endswith(("source_id", "_secondary"))
                        or v
                        in (
                            "unreliable_g_photometry",
                            "unreliable_astrometry",
                            "probable_match",
                        )
                        else "double"
                    )
                    for v in columns
                )
                con.execute("create or replace table test (" + fields + ")")
                params = ",".join("?" for _ in columns)
                con.executemany(
                    "insert into test values (" + params + ")",
                    [[item[k] for k in columns] for item in items],
                )
                con.table("test").write_parquet(str(out))
                return out

            def slim(r):
                return {k: r[k] for k in cat.COMMON + cat.EXTRA["dr4"]}

            links = [
                {
                    **dict.fromkeys(cat.NEIGHBORS, "0"),
                    "source_id": row["source_id"],
                    "dr3_source_id": s.STAR,
                    "probable_match": 1 - i,
                }
                for i, row in enumerate([b, c])
            ]
            inputs["dr4"] = [make("dr4", [slim(b), slim(c), slim(far)])]
            inputs["dr3_neighbourhood"] = [make("links", links)]
            inputs["nss"] = [
                make("nss", [{"source_id": far["source_id"], "number_of_pairs": 1}])
            ]
            pairs = [
                {
                    "source_id": c["source_id"],
                    "source_id_secondary": b["source_id"],
                    "separation": 0.9,
                }
            ]
            optional = {"OpticalPair": make("pair", pairs)}
            result = s.objects(inputs, optional, con)
            self.assertEqual(result["region_inputs"]["dr4"]["selected"], 2)
            self.assertEqual(
                result["region_inputs"]["OpticalPair"]["links_as_second"], 1
            )
            self.assertEqual(result["unresolved_link_count"], 0)
            self.assertEqual(len(result["dr4_associations"]), 2)
            self.assertFalse(result["exclusion"] or result["path_update"])


if __name__ == "__main__":
    unittest.main()
