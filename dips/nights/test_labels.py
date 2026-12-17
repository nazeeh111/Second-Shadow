"""Artificial PDS manifest controls. No brightness, paths or external calls."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import labels as L


class Origin(unittest.TestCase):
    def test_site_frame(self):
        self.assertEqual(len(set(L.SITE)), 10)
        self.assertEqual(len({k.split("_")[0] for k in L.SITE}), 9)
        self.assertFalse(any(s.startswith(("u14_", "u0201_")) for s in L.SITE))
        self.assertEqual(sum("ctio" in x for x in L.SITE), 6)

    def test_pairs(self):
        site = L.SITE[0]
        key = site + "_2200nm_counts-v-time_occult"
        a = "a" * 32 + "  data/global/" + key + ".tab"
        b = "b" * 32 + "  data/global/" + key + ".xml"
        self.assertEqual(
            L.names(a + "\n" + b, site), {key: {"tab": "a" * 32, "xml": "b" * 32}}
        )
        mirror = (
            a
            + "\n"
            + b
            + "\n"
            + b.replace("data/global/", "browse/global/").replace("b" * 32, "d" * 32)
        )
        self.assertEqual(
            L.names(mirror, site), {key: {"tab": "a" * 32, "xml": "b" * 32}}
        )
        for forged in (
            b + "\n" + a.replace("data/global/", "browse/global/"),
            mirror + "\n" + b,
            a.replace("data/global/", "uranus_occ_u12_ctio_400cm/data/global/")
            + "\n"
            + b,
            a,
            b,
            a + "\n" + a + "\n" + b,
            a[1:] + "\n" + b,
            a.replace("2200", "2220") + "\n" + b,
            a.replace("global", "atmosphere") + "\n" + b,
        ):
            with self.assertRaises(ValueError):
                L.names(forged, site)
        with self.assertRaises(ValueError):
            L.names(a + "\n" + b, L.SITE[1])

    def test_wrong_table(self):
        key = L.SITE[1] + "_2200nm_counts-v-time_occult"
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(L, "WORK", Path(folder)),
        ):
            (Path(folder) / (key + ".tab")).write_bytes(b"000")
            for n in (2, 3):
                with self.assertRaises(ValueError):
                    L.get(key, "tab", "0" * 32, False, n)
            for malicious in (
                "../" + key,
                "u0201_palomar_508cm_2200nm_counts-v-time_occult",
            ):
                with self.assertRaises(ValueError):
                    L.get(malicious, "tab", "0" * 32, False, 3)
            with self.assertRaises(ValueError):
                L.get(key, "xml", "0" * 32, False)
