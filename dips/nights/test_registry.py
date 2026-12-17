import unittest

from . import registry as r


class Registered(unittest.TestCase):
    def setUp(self):
        self.site = r.src.SITE[0]
        self.key = self.site + "_2200nm_counts-v-time_occult"
        self.data = {
            "id": r.PREFIX + self.site + ":data:2200nm_counts-v-time_occult::1.0",
            "properties": {},
        }
        for tag, ext in [("Data", "tab"), ("Label", "xml")]:
            name = self.key + "." + ext
            values = {
                "file_ref": r.src.NASA
                + "uranus_occ_"
                + self.site
                + "/data/global/"
                + name,
                "file_name": name,
                "file_size": 512,
                "md5_checksum": "c" * 32,
            }
            for k, v in values.items():
                self.data["properties"]["ops:" + tag + "_File_Info.ops:" + k] = [v]

    def test_complete(self):
        name, item = r.product(self.site, self.data)
        self.assertEqual(name, self.key)
        self.assertEqual(item["xml"]["bytes"], 512)

    def test_false_descriptor(self):
        for k, v in (
            ("file_ref", "https://example.com/test.xml"),
            ("file_size", -1),
            ("md5_checksum", "arbitrary"),
            ("file_name", self.key.replace("2200", "2150") + ".xml"),
        ):
            with self.subTest(k=k), self.assertRaises(ValueError):
                row = {
                    **self.data,
                    "properties": {
                        **self.data["properties"],
                        "ops:Label_File_Info.ops:" + k: [v],
                    },
                }
                r.product(self.site, row)

    def test_none(self):
        self.data["properties"].pop("ops:Data_File_Info.ops:file_size")
        with self.assertRaises(ValueError):
            r.product(self.site, self.data)
