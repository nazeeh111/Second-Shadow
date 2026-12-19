"""Exercise metadata validation without reading flux."""

import copy
import unittest
from unittest.mock import patch

from . import source as s


def member(site):
    key = site + "_2200nm_counts-v-time_occult"
    row = {
        "id": s.prior.PREFIX + site + ":data:2200nm_counts-v-time_occult::1.0",
        "properties": {},
    }
    for group, ext in [("Label", "xml"), ("Data", "tab")]:
        name = key + "." + ext
        values = {
            "file_name": name,
            "file_ref": s.SOURCE + "uranus_occ_" + site + "/data/global/" + name,
            "file_size": 334,
            "md5_checksum": "f" * 32,
        }
        for k, v in values.items():
            row["properties"]["ops:" + group + "_File_Info.ops:" + k] = [v]
    return row


class Selection(unittest.TestCase):
    def test_event_shape(self):
        d = s.design()
        self.assertEqual(32, len(d["sites"]))
        self.assertEqual(23, len({n.split("_")[0] for n in d["sites"]}))
        with patch.object(s.prior, "page") as fake:
            for k in d["excluded"]:
                self.assertRaises(ValueError, s.site_metadata, k, False)
            fake.assert_not_called()

    def test_constraints(self):
        for site in s.design()["sites"]:
            row = member(site)
            name, info = s.public_row(site, row)
            self.assertTrue(name.startswith(site + "_"))
            self.assertEqual(info["tab"]["md5"], "f" * 32)
            for key, value in [
                ("file_size", "zero"),
                ("md5_checksum", "xyz"),
                ("file_ref", "https://example.org/a.tab"),
                ("file_name", "other.tab"),
            ]:
                corrupt = copy.deepcopy(row)
                corrupt["properties"]["ops:Data_File_Info.ops:" + key] = [value]
                self.assertRaises(ValueError, s.public_row, site, corrupt)

    def test_locator_exception_does_not_generalize(self):
        target = "ops:Data_File_Info.ops:file_ref"
        for site in ("u144_caha_123cm", "u144_saao_188cm"):
            row = member(site)
            value = row["properties"][target][0].replace("cm/data/", "cmdata/")
            row["properties"][target] = [value]
            if site == "u144_caha_123cm":
                _, item = s.public_row(site, row)
                self.assertIn("123cmdata/", item["registry_path_mismatch"]["tab"])
            else:
                self.assertRaises(ValueError, s.public_row, site, row)
            row["properties"][target] = [value.replace("/global/", "/browse/")]
            self.assertRaises(ValueError, s.public_row, site, row)

    def test_registry_count(self):
        site = "u17b_saao_188cm"
        prefix = s.prior.PREFIX + site

        def answers(n):
            return [
                [{"id": prefix + "::1.0"}],
                [{"id": prefix + ":data::1.0"}],
                [member(site)] * n,
            ]

        for n in (0, 1, 2):
            with patch.object(s.prior, "page", side_effect=answers(n)):
                if n == 1:
                    self.assertEqual(s.site_metadata(site, False)["members"], n)
                else:
                    self.assertRaises(ValueError, s.site_metadata, site, False)


if __name__ == "__main__":
    unittest.main()
