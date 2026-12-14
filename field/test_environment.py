import tempfile
import unittest
from pathlib import Path

from . import catalog as c
from . import environment as e


class Matching(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(len(e.inventory()), 3)
        self.assertEqual(e.ix.previous()["action"], "ABSTAIN")

    def test_distinct_related(self):
        import duckdb

        with tempfile.TemporaryDirectory() as path, duckdb.connect(":memory:") as db:
            root = Path(path)

            def make(name, text):
                f = root / (name + ".parquet")
                db.execute("COPY (" + text + ") TO ? (FORMAT PARQUET)", [str(f)])
                return f

            n = make("n", "SELECT 17 source_id,[22] related_sources")
            optical = make(
                "o",
                "SELECT 17 source_id,22 source_id_secondary,3600.0::DOUBLE separation",
            )
            field = [
                {
                    "source_id": str(v),
                    "ra": str(c.RA),
                    "dec": str(c.DEC + i / 1000),
                    "phot_g_mean_mag": "12",
                    "pmra": "2",
                    "pmdec": "3",
                    "ref_epoch": "2017",
                }
                for i, v in enumerate((17, 22, 18))
            ]
            result, extra = e.additional(
                db, {"nss": [n]}, {"OpticalPair": optical}, [17, 18], field
            )
            self.assertTrue(result["same_id"] and result["optical_same_nearest_mas"])
            self.assertEqual(extra, [22])
            other = make("a", "SELECT 17 source_id,[23] related_sources")
            result, extra = e.additional(
                db, {"nss": [other]}, {"OpticalPair": optical}, [17, 18], field
            )
            self.assertEqual(extra, [22, 23])
            self.assertFalse(result["same_id"] or result["both_in_dr4_tile"])
            view = (
                f'2017 ref_epoch,{c.RA}::DOUBLE ra,{c.DEC}::DOUBLE "dec",2 pmra,3 pmdec'
            )
            tables = {
                "AllSourceMatch": "SELECT 17 source_id, 33 sea_source_id, NULL cf_source_id",
                "AllSourceAstrometry": "SELECT 17 source_id,1 quality_flag,0 spurious_class,False unreliable_astrometry,True in_gaia_source,"
                + view,
                "GaiaSourceEnvironment": "SELECT 33 source_id, 17 parent_source_id, True AS matched,1 matched_to_parent,1 parent_env_flag, NULL astrometric_duplicate_source_id,12 phot_g_mean_mag,"
                + view,
            }
            files = {k: [make(k, v)] for k, v in tables.items()}
            report = e.analyze(db, files, field, [17, 18], [22])
            self.assertEqual(report["image_components"][0]["component"], "probable_sea")
            self.assertEqual(
                report["image_components"][0]["comparison"]["linear_disagreement_mas"],
                0,
            )
            self.assertEqual(report["astrometry"][0]["source"], "probable")
            self.assertFalse(report["joins"][0]["crowded_match"])


if __name__ == "__main__":
    unittest.main()
