"""Keep the original numerical result while allowing separately pinned code versions."""

import json
import subprocess
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from . import history as h


class ReaderIdentity(TestCase):
    def test_public_log_digests(self):
        traces = json.loads((h.HERE / "checksums.json").read_bytes())
        h.receipts(traces)
        key = str(h.CHECKED_AGAIN[0][2])
        rows = traces.pop(key)
        with self.assertRaises(ValueError):
            h.receipts(traces)
        for bad in (
            rows[:-1],
            rows + rows[:1],
            ["STELLAR23_DIGEST " + h.SHARED, *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                h.receipts({**traces, key: bad})

    def test_current(self):
        h.successor()
        with self.assertRaises(ValueError):
            h.file_digest((h.HERE / "stellar.py").read_bytes(), h.ORIGINAL)
        for name, pin in h.COMMON.items():
            with self.assertRaises(ValueError):
                h.file_digest((h.HERE / name).read_bytes() + b"change", pin)
        self.assertNotEqual(h.ORIGINAL, h.SHARED)

    def test_archived_reader_is_not_interchangeable(self):
        receipts = json.loads((h.HERE / "history.json").read_bytes())

        def wrong(command, *args):
            if command == "show":
                return (h.HERE / Path(args[0]).name).read_bytes()
            return b""

        with patch.object(h, "git", side_effect=wrong), self.assertRaises(ValueError):
            h.verify(receipts, history=True)

    def test_job_identity(self):
        run, rev, job = h.CHECKED_AGAIN[-1]
        step = {"name": h.STEP, "conclusion": "success"}
        sample = {
            "id": job,
            "run_id": run,
            "head_sha": rev,
            "conclusion": "success",
            "html_url": f"https://github.com/{h.REPO}/actions/runs/{run}/job/{job}",
            "steps": [step],
        }
        h.check_job(sample, run, rev, job)
        for bad in [
            {"id": job + 1},
            {"run_id": run - 1},
            {"head_sha": h.PINS[-1][1]},
            {"conclusion": "failure"},
            {"steps": [step, step]},
            {"steps": [{**step, "conclusion": "skipped"}]},
            {"steps": [{**step, "name": "Check the other field"}]},
        ]:
            with self.subTest(change=bad), self.assertRaises(ValueError):
                h.check_job({**sample, **bad}, run, rev, job)

    def test_different_tree(self):
        data = (h.HERE / "stellar.py").read_bytes()
        for wrong in (b"", data + b" ", data[:-1]):
            with (
                patch.object(h, "git", return_value=wrong),
                self.assertRaises(ValueError),
            ):
                h.snapshot(h.CHECKED_AGAIN[0][1], {"stellar.py": h.SHARED})
        with (
            patch.object(
                h, "git", side_effect=subprocess.CalledProcessError(1, ["git"])
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            h.successor(history=True)
