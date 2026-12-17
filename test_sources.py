import copy
import io
import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import verify_sources as reader


class Inputs(unittest.TestCase):
    def test_copy_existing_inputs_without_refresh(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(reader, "urlopen") as fetch,
        ):
            root = Path(tmp)
            with patch.object(reader, "ROOT", root):
                src = root / "old"
                src.write_bytes(b"local")
                dest = root / "out"
                reader.obtain(
                    dest,
                    "old",
                    sha256(b"local").hexdigest(),
                    "https://example.invalid/a",
                )
                self.assertEqual((dest / "old").read_bytes(), src.read_bytes())
                with self.assertRaisesRegex(ValueError, "differs"):
                    reader.obtain(dest, "old", "1" * 64, "https://example.invalid/new")
                self.assertEqual(src.read_bytes(), b"local")
                with self.assertRaises(FileNotFoundError):
                    reader.obtain(dest, "missing", "2" * 64, None)
                fetch.assert_not_called()

    def test_bad_remote_never_becomes_local(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(reader, "urlopen") as fetch,
        ):
            root = Path(tmp)
            with patch.object(reader, "ROOT", root):
                value = io.BytesIO(b"incomplete")
                value.url = "https://example.invalid/file"
                value.status = 200
                fetch.return_value = value
                with self.assertRaisesRegex(ValueError, "differs"):
                    reader.obtain(root / "temp", "input", "0" * 64, value.url)
                self.assertFalse((root / "temp/input").exists())
                self.assertFalse((root / "input").exists())

    def test_isolation(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(reader, "verify_pds") as pds,
            patch.object(reader, "verify_gaia") as gaia,
        ):
            root = Path(tmp)
            reader.source(root, False, "pds")
            pds.assert_called_once_with(root, False)
            gaia.assert_not_called()
            reader.source(root, False, "gaia")
            pds.assert_called_once_with(root, False)
            gaia.assert_called_once_with(root, False)
            reader.source(root, False, "both")
            self.assertEqual((pds.call_count, gaia.call_count), (2, 2))

    def test_pds_fit_only(self):
        published, linux = reader.verified_summaries()
        a, b = json.loads(published), json.loads(linux)
        self.assertEqual(reader.require_archive(linux, linux), "Linux reference")
        self.assertEqual(reader.require_archive(published, published), "published")
        self.assertRaises(ValueError, reader.require_archive, published, linux)
        first, second = a.pop("development"), b.pop("development")
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

        def changes(x, y):
            if type(x) is dict:
                self.assertEqual(x.keys(), y.keys())
                for name in x:
                    yield from changes(x[name], y[name])
            elif x != y:
                self.assertIs(type(x), float)
                self.assertIs(type(y), float)
                yield abs(x - y)

        diff = list(changes(first, second))
        self.assertEqual(len(diff), 22)
        self.assertLess(max(diff), 2e-12)

    def test_pds_fit_rejects_new_bytes(self):
        _, linux = reader.verified_summaries()
        with patch("builtins.print"):
            for proposal in ("label", "other_fit", "digest"):
                x = json.loads(linux)
                if proposal == "label":
                    x["holdout"]["flagged_exclusions"] = 1
                if proposal == "other_fit":
                    x["development"]["5"]["linus"]["major_km"] += 1e-13
                if proposal == "digest":
                    x["bundle"] = "a" * 64
                blob = (json.dumps(x, indent=2, sort_keys=True) + "\n").encode()
                self.assertRaises(ValueError, reader.require_archive, blob, blob)

    def test_deletion(self):
        base = json.loads((reader.ROOT / "attrition.json").read_bytes())
        reader.check_removal(base)
        for k, v in (
            ("replace_with", "A-89"),
            ("conditional_bound", 0.04),
            ("restored_bound", 1),
        ):
            item = copy.deepcopy(base)
            item["printed_after"]["A-89"][k] = v
            with self.assertRaises(ValueError):
                reader.check_removal(item)
        with self.assertRaises(ValueError):
            reader.check_removal({**base, "field": "EXCLUDE"})


if __name__ == "__main__":
    unittest.main()
