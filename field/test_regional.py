import csv
import gzip
from hashlib import md5
from pathlib import Path
import tempfile
import unittest

from . import catalog as cat, regional as r


class Regional(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(sum(len(v["files"]) for v in r.inputs().values()), 5)
        key = r.meta.DEFAULTS[0]
        raw = b"ca110fa1d2028ed3d5515f316712433e  GaiaSource_383946-384257.csv.gz\n"
        allocation = {
            "sha256": cat.digest(raw),
            "rows": 1,
            "files": {raw.decode().split()[1]: raw.decode().split()[0]},
        }
        r.verify_index(key, raw, allocation)
        for data in [raw + b"\n", b"bad"]:
            with self.assertRaises(ValueError):
                r.verify_index(key, data, allocation)
        with self.assertRaises(ValueError):
            r.verify_index(key, raw, dict(allocation, files={}))

    def test_small_archives(self):
        import duckdb

        with tempfile.TemporaryDirectory() as path:
            p = Path(path)
            keys = cat.COMMON + cat.EXTRA["dr3"]
            raw = p / "dr3.gz"
            with gzip.open(raw, "wt", newline="") as f:
                f.write("# synthetic sample\n")
                writer = csv.DictWriter(f, keys)
                writer.writeheader()
                writer.writerow(
                    dict(
                        source_id=str(int(cat.DR3) + 4),
                        ra=(cat.RA + 160) % 360,
                        dec=cat.DEC,
                    )
                )
                for i in range(3):
                    writer.writerow(
                        dict(
                            source_id=str(int(cat.DR3) + i),
                            ra=cat.RA,
                            dec=cat.DEC + i / 30,
                        )
                    )
            r.identify(raw, md5(raw.read_bytes()).hexdigest())
            with self.assertRaises(ValueError):
                r.identify(raw, "0" * 32)
            n, rows = r.dr3(raw)
            self.assertEqual((n, len(rows)), (4, 2))
            links = p / "matches.parquet"
            with duckdb.connect(":memory:", config={"threads": "2"}) as db:
                db.execute(
                    "CREATE TABLE mock AS SELECT 3378935816413954176::BIGINT AS source_id, 1 AS number_of_pairs"
                )
                db.execute("COPY mock TO ? (FORMAT PARQUET)", [str(links)])
                total, hits = r.extract(
                    db, "nss", [links], "WHERE source_id IN (?)", [int(cat.DR3)]
                )
                self.assertEqual(
                    (total, hits), (1, [dict(source_id=cat.DR3, number_of_pairs="1")])
                )
                with self.assertRaisesRegex(ValueError, "schema"):
                    r.extract(db, "dr4", [links], "", [])
