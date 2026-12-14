import unittest
from random import Random
from xml.etree import ElementTree as ET

from . import finder


def fixture():
    rng = Random(91)

    def row(i, x, y, g):
        return {
            "source_id": str(100000001 + i),
            "ra": str(107 + x / 3600),
            "dec": str(14 + y / 3600),
            "phot_g_mean_mag": str(g),
            "ref_epoch": "2017.5",
        }

    return [row(0, 0, 0, 13), row(1, -0.34, 0.21, 17), row(2, 1.82, 2.39, 16)] + [
        row(n, rng.uniform(-120, 120), rng.uniform(-120, 120), rng.uniform(10, 22))
        for n in range(3, 110)
    ]


class Finder(unittest.TestCase):
    def test_chart(self):
        ids = [100000001, 100000002]
        data = fixture()
        body = finder.render(data, ids, synthetic=True)
        self.assertNotIn("100000001", body)
        doc = ET.fromstring(body)
        self.assertGreater(len(doc.findall(".//{*}circle")), 90)
        self.assertEqual(finder.point(1000, 2000, 5), (-48, -96))
        for bad in (
            data[1:],
            data + [data[-1]],
            data + [dict(data[-1], source_id="4", ref_epoch="2020")],
        ):
            with self.assertRaises(ValueError):
                finder.render(bad, ids)


if __name__ == "__main__":
    unittest.main()
