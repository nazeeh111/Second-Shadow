import unittest
from copy import deepcopy

from . import match as m


class RegistryMatch(unittest.TestCase):
    def setUp(self):
        rows = m.published()
        self.assertEqual(len(rows), 11)
        self.example = {
            "plan": m.PLAN,
            "photometry": False,
            "manifests": dict.fromkeys(m.src.SITE, "a" * 64),
            "products": {},
        }
        for name, meta in rows.items():
            n = meta["tab"]["bytes"]
            self.example["products"][name] = {
                "tab": meta["tab"]["md5"],
                "xml": meta["xml"]["md5"],
                "band_nm": 2200,
                "xml_sha256": "b" * 64,
                "lid": meta["lidvid"].split("::")[0],
                "version": "1.0",
                "size": 212,
                "rows": (n - 264) // 212,
                "offset": 264,
            }

    def test_inventory(self):
        self.assertEqual(m.match(self.example), 11)

    def test_substitution(self):
        for key, value in [
            ("band_nm", 880),
            ("tab", "0" * 32),
            ("offset", 256),
            ("version", "2.0"),
            ("xml_sha256", "missing"),
        ]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                changed = deepcopy(self.example)
                next(iter(changed["products"].values()))[key] = value
                m.match(changed)
        self.example["products"].popitem()
        with self.assertRaises(ValueError):
            m.match(self.example)
