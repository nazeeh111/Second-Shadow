import unittest

from . import labels as src
from . import opus


class Mirror(unittest.TestCase):
    def test_whitelist(self):
        def catalogue(url):
            return {"count": 1, "available": 1, "data": {"observation": [{"xml": url}]}}

        for base in src.MIRRORS:
            root = (
                base
                + "uranus_occ_u11_ctio_400cm/data/global/u11_ctio_400cm_2200nm_counts-v-time_occult."
            )
            for extension in ("xml", "tab"):
                self.assertEqual(opus.select(catalogue(root + extension)), base)
            for invalid in [
                root + "tab?x=1",
                root.replace("org/", "org.other.example/") + "xml",
                root.replace("2200", "0880") + "tab",
                root.replace("/data/", "/data/../") + "xml",
            ]:
                with self.assertRaises(ValueError):
                    opus.select(catalogue(invalid))
        changed = catalogue(root + "xml")
        changed["available"] = 2
        with self.assertRaises(ValueError):
            opus.select(changed)
        with self.assertRaises(ValueError):
            src.download("https://example.org/x.tab", 120, "https://example.org/")
