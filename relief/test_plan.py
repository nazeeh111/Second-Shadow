"""Black-box replay, boundary and failure controls. Invoke this file directly."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import check
import fixtures
import unseen

HERE = Path(__file__).resolve().parent
SMALL = "*,B,0,1,0,,,target\n"
HEADER = check.HEAD + "\n"


def run(text, warning=0, loss="one", spares=2, usable=None):
    q = {
        "text": text,
        "warning": warning,
        "loss": loss,
        "spares": spares,
        "usable": usable,
    }
    (doc,) = unseen.run([q])
    check.verify(**q, claim=doc)
    return q, doc


def saved(name, **kwargs):
    return run((HERE / (name + ".csv")).read_text(), **kwargs)


class Cases(unittest.TestCase):
    def tamper(self, q, d, *changes):
        for keys, value in changes:
            with self.subTest(keys=keys):
                c = deepcopy(d)
                obj = c
                for k in keys[:-1]:
                    obj = obj[k]
                if value is ...:
                    del obj[keys[-1]]
                else:
                    obj[keys[-1]] = value
                with self.assertRaises((ValueError, KeyError, IndexError, TypeError)):
                    check.verify(**q, claim=c)

    def test_published_grid(self):
        for file, data in fixtures.produce().items():
            self.assertEqual((HERE / file).read_bytes(), data.encode("ascii"))
        q, d = saved("grid")
        self.assertEqual(
            [(f["active"], f["count"]) for f in d["frontier"]],
            [(13, 1), (8, 6), (6, 4)],
        )
        self.assertEqual((d["best"]["total"], d["best"]["reserves"]), (8, 2))
        self.assertEqual(len(d["best"]["action"]), 13)
        self.tamper(
            q,
            d,
            (["best", "notice"], 1),
            (["best", "total"], 7),
            (["best", "action", 0], ...),
            (["best", "initial", "sites", 0], "A"),
            (["frontier", 1, "count"], 7),
            (["field"], "CLEARED"),
            (["exclusions"], ["B"]),
            (["warning"], 1),
        )

    def test_returned_subset(self):
        for sample, upper in [
            ("active", 40000),
            ("interrupted", 1000000),
            ("restored", 40000),
        ]:
            names = (HERE / (sample + ".txt")).read_text().strip().splitlines()
            q, d = saved("grid", usable=names)
            self.assertEqual(d["received"]["upper_ppm"], upper)
            if sample == "interrupted":
                self.assertEqual(
                    d["received"]["gaps"],
                    [{"band": "East", "a": 67011784, "b": 68000000}],
                )
                self.tamper(q, d, (["received", "gaps"], []), (["received"], None))
            with self.assertRaises(ValueError):
                check.verify(**{**q, "usable": None}, claim=d)
        self.assertEqual(saved("grid", usable=[])[1]["received"]["upper_ppm"], 1000000)

    def test_notice_boundary(self):
        cases = [(0, 13, 0), (449, 9, 360), (450, 8, 450), (4500, 8, 450)]
        for t, total, limit in cases:
            q, d = saved("notice", warning=t)
            self.assertEqual((d["best"]["total"], d["best"]["notice"]), (total, limit))
            if limit:
                self.tamper(
                    q,
                    d,
                    (["best", "notice"], limit - 1),
                    (["best", "notice"], limit + 1),
                )

    def test_same_fleet_different_allocations(self):
        for warning, total, spare, required, flexible in [
            (299, 10, 1, 120, 120),
            (300, 9, 2, 300, 300),
            (359, 9, 2, 300, 300),
            (360, 9, 1, 360, 300),
            (449, 9, 1, 360, 300),
            (450, 8, 2, 450, 450),
        ]:
            q, d = saved("notice", warning=warning)
            a, b = d["best"], d["flexible"]
            self.assertEqual(
                (a["total"], a["reserves"], a["notice"], b["notice"]),
                (total, spare, required, flexible),
            )
            if warning == 359:
                self.assertEqual(d["frontier"][2]["count"], 2)
            if flexible < required:
                self.assertEqual((b["active"], b["reserves"]), (7, 2))
                self.tamper(
                    q,
                    d,
                    (["flexible"], a),
                    (["flexible", "notice"], 299),
                    (["flexible", "reserves"], 1),
                )

    def test_group_removes_backups(self):
        q, d = saved("notice", loss="group", warning=3600)
        self.assertEqual(d["reason"]["kind"], "geometry")
        self.assertEqual(d["reason"]["out"], ["E67", "E68"])
        self.assertEqual(d["reason"]["all"]["gaps"][0]["a"], 67011784)
        self.tamper(q, d, (["reason", "out"], ["E67"]), (["reason", "all", "gaps"], []))
        with self.assertRaises(ValueError):
            check.verify(**{**q, "loss": "one"}, claim=d)

    def test_standby_and_timing(self):
        q, d = saved("precision", warning=60, loss="group")
        self.assertEqual(d["best"]["notice"], 45)
        self.assertEqual(d["best"]["initial"]["sites"], ["First", "Second"])
        self.assertEqual(d["best"]["initial"]["upper_ppm"], 50000)
        self.tamper(
            q,
            d,
            (["best", "action", 1, "add"], ["Hazy"]),
            (["best", "action", 0, "add"], ["Ineligible"]),
        )
        _, d = saved("precision", warning=44)
        self.assertEqual(d["reason"]["kind"], "notice")
        self.assertIn(
            {"band": "Alternative", "a": 2200000, "b": 2200000},
            d["reason"]["timely"]["gaps"],
        )
        _, d = saved("precision", warning=50, spares=0)
        self.assertEqual(d["reason"]["kind"], "count")

    def test_point_and_millimetre(self):
        point = HEADER + SMALL + "A,B,0.5,0.5,0,0,,free\n"
        _, d = run(point, loss="none", usable=["A"])
        self.assertEqual(len(d["received"]["gaps"]), 2)
        text = HEADER + SMALL + "A,B,0,0.5,0,0,,fixed\nA,B,0.500001,1,0,0,,fixed\n"
        _, d = run(text, loss="none")
        self.assertEqual(
            d["reason"]["all"]["gaps"], [{"band": "B", "a": 500000, "b": 500001}]
        )
        _, d = run(text.replace("0.500001", "0.5"), loss="none")
        self.assertEqual(d["best"]["total"], 1)
        _, d = run(point.replace("*,B,0,1", "*,B,0.5,0.5"), loss="none")
        self.assertEqual(d["best"]["total"], 1)

    def test_compound_limit(self):
        for common, miss, upper in [
            (0, 50000, 50000),
            (50000, 0, 50000),
            (20000, 30612, 50000),
            (20000, 30613, 50001),
            (50001, 0, 50001),
            (1000000, 0, 1000000),
        ]:
            text = (
                HEADER
                + f"*,B,-1,1,{common},,,target\nA,B,-1,1,{miss},0,,free\nB,B,-1,1,{miss},0,,free\n"
            )
            _, doc = run(text, loss="none", usable=["A", "B"])
            self.assertEqual(doc["received"]["upper_ppm"], upper)
            self.assertEqual(doc["status"] == "blocked", upper > 50000)

    def test_twenty_sites(self):
        text = (
            HEADER
            + SMALL
            + "".join(f"T{i},B,0,1,40000,{i + 1},,free\n" for i in range(20))
        )
        _, d = run(text, spares=0, warning=30)
        self.assertEqual((d["best"]["total"], d["frontier"][0]["count"]), (2, 190))
        _, d = run(text, spares=1, warning=30)
        self.assertEqual((d["best"]["reserves"], d["frontier"][1]["count"]), (0, 20))

    def test_invalid_inputs(self):
        ok = HEADER + SMALL + "A,B,0,1,50000,0,,free\n"
        cases = [
            ok.replace("A,B", "=X,B"),
            ok.replace("A,B", "A,C"),
            ok.replace("A,B,0,1", "A,B,0,0.0000001"),
            ok.replace(",0,,free", ",1e2,,free"),
            ok.replace(",50000,", ",1000001,"),
            ok.replace("0,1,50000", "1,0,50000"),
            ok + "A,B,0,1,50000,1,,free\n",
            ok + "a,B,0,1,50000,0,,free\n",
            ok + SMALL,
            ok.replace("free", "absent"),
            ok + "".join(f"S{i},B,0,1,0,0,,free\n" for i in range(20)),
        ]
        requests = [{"text": t} for t in cases] + [
            {"text": ok, **extra}
            for extra in [
                {"loss": "guess"},
                {"spares": 4},
                {"warning": -1},
                {"warning": True},
                {"usable": ["A", "A"]},
                {"usable": ["missing"]},
                {"text": ok.replace("free", "lost"), "usable": ["A"]},
            ]
        ]
        for doc in unseen.run(requests):
            self.assertIn("error", doc)
        for text in cases:
            with self.assertRaises(ValueError):
                check.roster(text)
        _, d = run("\ufeff" + ok.replace(",", "\t").replace("\n", "\r\n"), loss="none")
        self.assertEqual(d["best"]["total"], 1)
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}', object_pairs_hook=check.pairs)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            filename = Path(tmp) / "proof.json"
            cmd = [
                "node",
                str(HERE / "plan.cjs"),
                str(HERE / "grid.csv"),
                "--proof",
                str(filename),
                "--usable",
                str(HERE / "interrupted.txt"),
            ]

            def call(args, code):
                test = subprocess.run(
                    args, timeout=90, capture_output=True, check=False
                )
                self.assertEqual(test.returncode, code, test.stdout + test.stderr)

            call(cmd, 2)
            first = filename.read_bytes()
            call(cmd, 1)
            self.assertEqual(first, filename.read_bytes())
            audit = [
                sys.executable,
                "-IB",
                str(HERE / "check.py"),
                str(HERE / "grid.csv"),
                str(filename),
            ]
            call(audit, 1)
            call(audit + cmd[-2:], 0)
            call(audit + cmd[-2:] + ["--loss", "group", "--loss", "one"], 1)
            call(audit + ["--usable", str(HERE / "restored.txt")], 1)


if __name__ == "__main__":
    unittest.main()
