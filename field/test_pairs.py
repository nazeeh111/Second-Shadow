import csv
import gzip
import tempfile
import unittest
from math import hypot
from pathlib import Path

from . import catalog as cat
from . import diagnostic as d
from . import pairs as p
from . import recheck as c
from .test_diagnostic import fixture


class Geometry(unittest.TestCase):
    def test_project(self):
        row = fixture()
        row.update(
            ra=str(cat.RA - 0.0001), dec=str(cat.DEC + 0.0002), ra_pmra_corr="-0.3"
        )
        v = cat.event()
        self.assertEqual(
            d.project(row, c.year(), v["pa_deg"], 1.59726),
            c.linear_result(row, 1.59726),
        )
        for a, b in [
            ((359.9, 12), (0.1, 20)),
            ((0, 0), (180, 0)),
            ((99, 21.003), (99.0002, 21)),
        ]:
            self.assertAlmostEqual(c.angle(a, b), d.separation(a, b), places=7)

    def test_stellar(self):
        r = dict(
            fixture(),
            source_id="25",
            astrometry_origin="A",
            unreliable_astrometry="",
            unreliable_g_photometry="f",
        )
        s = dict(
            r, source_id="26", ra=str(cat.RA + 0.0001), unreliable_g_photometry="t"
        )
        t = p.stellar([s, r], [25, 26])
        self.assertEqual(t["other_star_light_fraction"], 0.5)
        self.assertTrue(t["quality"][1]["unreliable_g"])
        y = t["catalog_epoch"]
        self.assertAlmostEqual(
            y["separation_mas"], hypot(*c.tangent(c.point(s))), places=3
        )
        self.assertAlmostEqual(
            hypot(y["cross_km"], 14.5 * y["absolute_seconds"]),
            1.5972642 * y["separation_mas"],
            places=2,
        )
        with self.assertRaises(ValueError):
            p.stellar([r, dict(s, ref_epoch="2020")], [25, 26])
        with self.assertRaises(ValueError):
            p.summarize_match(dict(source_id=35, source_id_secondary=32), [25, 26])

    def test_first_study(self):
        self.assertFalse(c.load()["complete_cone"])
        self.assertEqual(
            cat.digest((cat.HERE / "pair-files.json").read_bytes()), p.PINS
        )
        self.assertEqual(cat.digest((cat.HERE / "pair-plan.md").read_bytes()), p.PLAN)


class Tables(unittest.TestCase):
    def test_parquet(self):
        import duckdb

        with tempfile.TemporaryDirectory() as path, duckdb.connect(":memory:") as db:
            root = Path(path)

            def build(name, sql):
                dst = root / (name + ".parquet")
                db.execute("COPY (" + sql + ") TO ? (FORMAT PARQUET)", [str(dst)])
                return dst

            ns = build(
                "nss",
                "SELECT 2 source_id,1 number_of_pairs,[6::BIGINT] related_sources",
            )
            self.assertTrue(p.related(db, ns, [2, 6])[0]["other_candidate_in_list"])
            op = build(
                "optical",
                "SELECT * FROM (VALUES (6,2,300.0,0),(7,6,1000,0),(7,4,2,0)) AS t(source_id,source_id_secondary,separation,acceleration_flag)",
            )
            q = p.matches(db, op, "OpticalPair", [2, 6])
            self.assertEqual((q["total"], len(q["records"])), (3, 2))
            self.assertEqual(
                [r["both_candidates"] for r in q["records"]], [True, False]
            )
            with self.assertRaisesRegex(ValueError, "schema"):
                p.matches(db, op, "NssResolvedPair", [2, 6])
            dr4 = build(
                "stars",
                f'SELECT * FROM (VALUES (25,{cat.RA},{cat.DEC}),(26,{cat.RA + 130},{cat.DEC})) AS t(source_id,ra,"dec")',
            )
            dr3 = root / "old.gz"
            with gzip.open(dr3, "wt") as f:
                f.write("# Comment\nsource_id,ra,dec\n")
                csv.writer(f).writerows(
                    [(25, cat.RA, cat.DEC), (26, cat.RA + 130, cat.DEC)]
                )
            t = c.counts({"dr3": [dr3], "dr4": [dr4]}, db)
            self.assertEqual(t["dr3"], t["dr4"])
            self.assertEqual(t["dr3"], (2, ["25"]))


if __name__ == "__main__":
    unittest.main()
