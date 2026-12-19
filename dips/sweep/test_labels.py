"""Negative and accounting controls for the separate manifest and label reader."""

import unittest
from unittest.mock import patch

from . import labels as lab


def manifest(site, source):
    return "".join(
        row[ext]["md5"]
        + " *uranus_occ_"
        + site
        + "/data/global/"
        + name
        + "."
        + ext
        + "\n"
        for name, row in source.items()
        if name.startswith(site + "_")
        for ext in ("tab", "xml")
    ).encode()


class Sources(unittest.TestCase):
    def test_public_frame(self):
        meta = lab.catalog()
        self.assertEqual(len(meta), 46)
        for site in lab.s.design()["sites"]:
            raw = manifest(site, meta)
            lab.agree(site, meta, raw)
            lab.agree(site, meta, raw + raw.replace(b"data/", b"browse/"))
            self.assertRaises(ValueError, lab.agree, site, meta, raw + raw)
            self.assertRaises(
                ValueError, lab.agree, site, meta, raw.replace(b"/data/", b"data/")
            )
            self.assertRaises(ValueError, lab.agree, site, meta, b"0" * 32 + raw[32:])
            self.assertRaises(ValueError, lab.agree, site, meta, raw.splitlines()[0])

    def test_disputed_entry(self):
        site = "u144_caha_123cm"
        meta = lab.catalog()
        rows = lab.products(manifest(site, meta), site)
        self.assertEqual(len(rows), 2)
        for key in rows:
            self.assertEqual(set(meta[key]["registry_path_mismatch"]), {"tab", "xml"})
            with (
                patch.object(lab.rms, "download", return_value=b"test") as read,
                patch.object(type(lab.WORK), "is_file", return_value=False),
            ):
                lab.get(lab.rms.MIRRORS[0], site, key + ".xml", 30000, True)
                self.assertIn(
                    "123cm/data/global/" + key + ".xml", read.call_args.args[0]
                )
                self.assertRaises(
                    ValueError,
                    lab.get,
                    lab.rms.MIRRORS[0],
                    site,
                    key + ".tab",
                    100,
                    True,
                )
                self.assertRaises(
                    ValueError,
                    lab.get,
                    "https://example.invalid/",
                    site,
                    key + ".xml",
                    100,
                    True,
                )
            self.assertRaises(ValueError, lab.detach, b"wrong version", key, meta[key])


if __name__ == "__main__":
    unittest.main()
