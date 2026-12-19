"""A byte-level control for the raw acquisition boundary."""

import unittest
from pathlib import Path

from . import timegate as t


def build(n, flag_at=None):
    cols = zip(
        (1, 4, 7, 8, 14, 15),
        (
            "Observed Event Time",
            "Normalized Signal",
            "Sky-plane Radius",
            "Ring Radius",
            "Number Of Samples Per Bin",
            "Note Flag",
        ),
        t.COLUMNS,
        strict=True,
    )
    fields = "".join(
        f"<Field_Character><name>{title}</name><field_number>{k}</field_number>"
        f"<field_location>{a + 1}</field_location><field_length>{b - a}</field_length>"
        "</Field_Character>"
        for k, title, (a, b, _, _) in cols
    )
    xml = (
        f"<Root><File><file_name>demo.tab</file_name></File><Table_Character>"
        f"<records>{n}</records><offset>264</offset><Record_Character>"
        f"<record_length>212</record_length>{fields}</Record_Character></Table_Character></Root>"
    ).encode()
    data = bytearray(b" " * 264)
    for i in range(n):
        row = bytearray(b" " * 212)
        row[:16] = f"{i // 40:09d}.{(i % 40) * 25000:06d}".encode()
        row[54:64] = b"\xff" * 10
        row[96:109] = b"31999".rjust(13)
        row[111:123] = b"56000".rjust(12)
        row[200:204] = b"   1"
        row[206:210] = b"   1" if i == flag_at else b"   0"
        data.extend(row)
    return xml, bytes(data)


class Rules(unittest.TestCase):
    def test_nominal_and_flagged(self):
        for corruption in (None, 6581):
            xml, tab = build(9651, corruption)
            a = t.scan(xml, "demo", tab)
            self.assertEqual(a["tail"], 10)
            self.assertEqual(
                a["eligible"],
                [] if corruption else [[0, 25000, 25000, 241000000, "fast"]],
            )
            self.assertEqual(a["failures"], {"flag": 1} if corruption else {})
            settings = {
                "rows": 9651,
                "xml_sha256": t.seal(xml),
                "tab": t.source.digest_md5(tab),
            }
            previous = t.maskcheck.WORK
            t.WORK.mkdir(exist_ok=True, parents=True)
            with t.staging() as folder:
                root = Path(folder)
                (root / "demo.tab").write_bytes(tab)
                (root / "demo.xml").write_bytes(xml)
                self.assertEqual(a, t.second(root, "demo", settings))
                with self.assertRaises(ValueError):
                    t.second(root, "demo", {**settings, "tab": "0" * 32})
            self.assertEqual(t.maskcheck.WORK, previous)

    def test_reject_column_alias(self):
        xml, tab = build(4)
        self.assertRaises(
            ValueError, t.scan, xml.replace(b">97</", b">55</"), "demo", tab
        )

    def test_four_partitions(self):
        raw = t.read_labels()["products"]
        sets = t.groups()
        combined = [k for v in sets.values() for k in v]
        self.assertEqual(len(combined), 46)
        self.assertEqual(set(combined), set(raw))
        self.assertEqual(sum(x["rows"] for x in raw.values()), 49953973)
        self.assertEqual(sorted(len(x) for x in sets.values()), [11, 11, 12, 12])


if __name__ == "__main__":
    unittest.main()
