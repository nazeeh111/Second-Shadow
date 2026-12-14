import unittest
from .manifest import DR3, locate, region


class SourceID(unittest.TestCase):
    def test_levels(self):
        self.assertTrue(region("1827130455533314176").startswith("302231"))
        self.assertEqual(int(DR3) >> 43, 384140)
        self.assertEqual(region(DR3), "5313020302013")

    def test_exact(self):
        q = ["g/GaiaSource_384141-387591.csv.gz", "g/GaiaSource_384140-384140.csv.gz"]
        self.assertEqual(locate("gdr3/gaia_source/", q), [q[1]])
        r = [
            "region=531303/sector_001/GaiaSource_531303_001_001.parquet",
            "region=53130/sector_001/GaiaSource_53130_001_002.parquet",
        ]
        self.assertEqual(locate("gdr4/GaiaSource/", r), [r[1]])
