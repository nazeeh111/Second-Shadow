"""Offline field-sheet tests, including explicit bundle selection."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .typeset import command


class TeXArguments(unittest.TestCase):
    def test_no_override(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                command("tectonic"), ["tectonic", "--keep-logs", "--only-cached"]
            )
            self.assertEqual(
                command("tectonic", offline=False), ["tectonic", "--keep-logs"]
            )

    def test_bundle(self):
        with tempfile.TemporaryDirectory(prefix="local TeX ") as directory:
            path = Path(directory)
            # Keep a single argument even with spaces or a relative path.
            with patch.dict(
                os.environ, {"SECOND_SHADOW_TEX_BUNDLE": os.path.relpath(path)}
            ):
                for offline in (True, False):
                    args = command("tectonic", offline=offline)
                    self.assertEqual(args[-2:], ["--bundle", str(path.resolve())])
                    self.assertEqual("--only-cached" in args, offline)
            with patch.dict(
                os.environ, {"SECOND_SHADOW_TEX_BUNDLE": str(path / "absent")}
            ):
                with self.assertRaises(FileNotFoundError):
                    command("tectonic")
                self.assertNotIn("--bundle", command("pdflatex"))
                self.assertIn("-no-shell-escape", command("pdflatex"))
