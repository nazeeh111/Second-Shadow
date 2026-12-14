import json
import unittest
from copy import deepcopy

from . import check as c


class Study(unittest.TestCase):
    def test_alternatives(self):
        a, b, d = (
            c.recheck.load(),
            c.registry.previous(),
            json.loads((c.cat.HERE / "environment.json").read_bytes()),
        )
        self.assertEqual(c.evaluate(a, b, d), 0.019079)
        for i in range(7):
            with self.subTest(fault=i):
                x, y, z = deepcopy((a, b, d))
                if i == 0:
                    z["association"]["same_id"] = False
                if i == 1:
                    z["field_credit"] = True
                if i == 2:
                    y["stellar"]["linear_at_event"]["absolute_seconds"] += 0.0005
                if i == 3:
                    y["stellar"]["g_ratio"] = 0.5
                if i == 4:
                    x["complete_cone"] = True
                if i == 5:
                    z["image_components"][1]["parent"] = "other"
                if i == 6:
                    z["products"].pop(next(iter(z["products"])))
                with self.assertRaises(ValueError):
                    c.evaluate(x, y, z)


if __name__ == "__main__":
    unittest.main()
