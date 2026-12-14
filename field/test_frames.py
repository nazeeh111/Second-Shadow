"""Differential timestamp bounds and private ingestion tests. Only synthetic positions are used."""

import csv
import json
import subprocess
import sys
import unittest
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from attrition import simulated

from . import frames as f
from .replay_frames import pretend

ROOT = f.HERE.parent


def direct(a, b):
    """Enumerate joint corners. The absolute offset is shared even at opposite jitter extremes."""
    failure = set()
    intervals = []
    for theta, j1, j2, d1, d2 in product(
        (-a.shared, a.shared),
        (-a.residual, a.residual),
        (-b.residual, b.residual),
        (a.lo, a.hi),
        (b.lo, b.hi),
    ):
        first = a.mid + theta + j1
        second = b.mid + theta + j2
        step = second - first
        intervals.append(step)
        if not 0 < step <= 25_000:
            failure.add("cadence")
        if first + F(d1, 2) > second - F(d2, 2):
            failure.add("overlap")
        if min(d1, d2) < F(9, 10) * step:
            failure.add("duty")
    return max(intervals), failure


def make(first=0, step=25000, d=22500, common=3000, jitter=0):
    clip = f.Clip()
    for i in range(9641):
        clip.add(f.Frame(i, first + i * step, d, d, common, jitter))
    return clip


def log(handle):
    origin = f.pins()[0]
    w = csv.writer(handle)
    w.writerow(f.COLUMNS)
    for i in range(9641):
        utc = (origin + timedelta(microseconds=25_000 * i)).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        )
        w.writerow(["A-89", i, utc, 22500, 22500, 3000, 0, "ok"])


class Edges(unittest.TestCase):
    def test_adversarial_pairs(self):
        rng = Random(20261221)
        for i in range(1800):
            common = rng.randint(0, 5000)
            exposures = sorted(rng.sample(range(20_000, 25_001), 4))
            a = f.Frame(i, 0, exposures[0], exposures[2], common, rng.randint(0, 3000))
            b = f.Frame(
                i + 1,
                rng.randint(-1250, 29_000),
                exposures[1],
                exposures[3],
                common,
                rng.randint(0, 3000),
            )
            self.assertEqual(f.pair(a, b), direct(a, b))

    def test_absolute_and_relative(self):
        self.assertEqual(make(6250, common=5000).reasons(), set())
        self.assertEqual(make(6251, common=5000).reasons(), {"start"})
        self.assertEqual(make(-6250, common=5000).reasons(), set())
        self.assertEqual(make(-6251, common=5000).reasons(), {"end"})
        self.assertEqual(make(common=5001).reasons(), {"clock"})
        self.assertEqual(make(common=4999, jitter=1).reasons(), {"cadence", "duty"})
        self.assertEqual(make(d=22499).reasons(), {"duty"})
        self.assertEqual(make(d=25000, jitter=1).reasons(), {"cadence", "overlap"})
        self.assertEqual(make(d=25001).reasons(), {"exposure", "overlap"})
        self.assertEqual(make(d=19999).reasons(), {"exposure", "duty"})

    def test_spacing_extremes(self):
        a = f.Frame(1, 100, 21690, 23900, 500, 50)
        b = replace(a, seq=2, mid=24100)
        self.assertEqual(f.pair(a, b), (24100, set()))
        self.assertEqual(
            f.pair(a, replace(b, seq=3, shared=499))[1], {"counter", "shared_offset"}
        )
        self.assertEqual(f.pair(a, replace(b, hi=23901))[1], {"overlap"})
        self.assertEqual(f.pair(a, replace(b, lo=21689))[1], {"duty"})

    def test_short_by_clock_padding(self):
        edge = f.Clip()
        for n in range(9640):
            edge.add(f.Frame(n, 12500 + 25000 * n, 25000, 25000, 0, 0))
        self.assertFalse(edge.reasons())
        edge.first = replace(edge.first, shared=1)
        edge.last = replace(edge.last, shared=1)
        self.assertEqual(edge.reasons(), {"start", "end"})

    def test_clock_claim_does_not_round_up(self):
        a = make()
        self.assertTrue(a.matches(D(".025"), D(".003")))
        self.assertFalse(a.matches(D(".0249999999999999999"), D(".003")))
        self.assertFalse(a.matches(D(".025"), D(".0029999999999999999")))


class Ingestion(unittest.TestCase):
    def setUp(self):
        temp = ROOT / ".work"
        temp.mkdir(exist_ok=True)
        self.case = TemporaryDirectory(dir=temp, ignore_cleanup_errors=True)
        self.addCleanup(self.case.cleanup)
        self.path = Path(self.case.name) / "private-example.csv"
        self.returns = self.path.with_name("practice-return.csv")

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "field.frames", *args],
            capture_output=True,
            cwd=ROOT,
            text=True,
            timeout=30,
            check=False,
        )

    def test_blinded_clock_and_digest(self):
        with self.path.open("w", newline="") as out:
            log(out)
        b = self.path.read_bytes()
        stamp = sha256(
            b"second-shadow/frame-log/v1\x00"
            + bytes.fromhex(f.FORECAST + f.PLAN + f.SITES)
            + b
        ).hexdigest()
        self.assertEqual(f.load(self.path)[0], stamp)
        good = json.loads(self.run_cli("seal", self.path).stdout)
        self.assertEqual(good["log_commitment"], stamp)
        self.assertEqual(good["timing_pass"], 1)
        with (ROOT / "sites.csv").open() as src:
            sites = {r["ID"]: r for r in csv.DictReader(src)}
        simulated(sites, ["A-89"], self.returns)
        args = ["check", self.path, self.returns, "--expect", stamp]
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["usable_count"], 1)
        self.assertNotIn("A-89", result.stdout)
        self.assertNotIn(sites["A-89"]["lat_N"], result.stdout)
        self.returns.write_bytes(
            self.returns.read_bytes().replace(b"0.003", b"0.00299999")
        )
        self.assertEqual(
            json.loads(self.run_cli(*args).stdout)["without_supporting_frames"], 1
        )
        self.path.write_bytes(b.replace(b",ok", b",cloud", 1))
        self.assertEqual(self.run_cli(*args).returncode, 2)
        self.assertEqual(
            json.loads(self.run_cli("seal", self.path).stdout)["timing_pass"], 0
        )
        self.path.write_bytes(b.replace(b"A-89,404,", b"A-89,405,", 1))
        self.assertIn("counter", f.load(self.path)[1]["A-89"].reasons())
        self.path.write_bytes(b.replace(b"2026-12-21", b"2026-12-20"))
        self.assertIn("end", f.load(self.path)[1]["A-89"].reasons())

    def test_no_private_output(self):
        header = (f.HERE / "frames.csv").read_bytes()
        for row in (
            b"PRIVATE-IDENTIFIER,1,2026-12-21T00:37:53Z,1,2,3,4,ok\n",
            b"A-89,123,private-time,0,0,0,0,ok\n",
            b"A-89,1,2026-12-21T00:37:53Z,22000,23000,5_001,0,ok\n",
            b"A-89,1,2026-12-21T00:37:53.1254567Z,22000,23000,1,1,ok\n",
            b"A-89,1,2026-02-30T00:36:01Z,1,2,3,4,ok\n",
            b"\x80bad",
            b'"A-89,2',
        ):
            self.path.write_bytes(header + row)
            bad = self.run_cli("seal", self.path)
            self.assertEqual(bad.returncode, 2)
            self.assertFalse(bad.stdout)
            for value in (
                str(self.path),
                "A-89",
                "PRIVATE-IDENTIFIER",
                "private-time",
                "Traceback",
            ):
                self.assertNotIn(value, bad.stderr)
            self.assertEqual(self.path.read_bytes(), header + row)

    def test_ledger_only_subtracts(self):
        with (ROOT / "sites.csv").open() as src:
            sites = {r["ID"]: r for r in csv.DictReader(src)}
        team = {f"A{i:+d}" for i in [*range(-92, -83), *range(64, 75)]}
        team.add("B-89")
        simulated(sites, team, self.returns)
        good = make()
        masks = dict.fromkeys(team, good)

        def audit(assumed=True):
            ids = {x for x in masks if not masks[x].reasons()}
            r = (
                pretend("0" * 64, masks, self.returns, ids)
                if assumed
                else f.apply(masks, self.returns, "0" * 64)
            )
            self.assertEqual(r["field"], "ABSTAIN")
            self.assertFalse(r["field_credit"])
            return r

        self.assertEqual(audit(False)["hypothetical_upper_percent"]["1"], 100)
        self.assertEqual(audit()["hypothetical_upper_percent"]["1"], 4)
        masks.pop("A-89")
        self.assertEqual(audit()["hypothetical_upper_percent"]["1"], 4)
        masks.pop("B-89")
        self.assertEqual(audit()["hypothetical_upper_percent"]["1"], 100)
        self.assertEqual(audit()["without_supporting_frames"], 2)
        masks["A-89"] = make(common=0, jitter=1)
        self.assertEqual(audit()["usable_count"], 19)
        masks["B-89"] = good
        self.assertEqual(audit()["hypothetical_upper_percent"]["1"], 4)
        self.returns.write_bytes(
            self.returns.read_bytes().replace(b"A-89,null,", b"A-89,candidate,", 1)
        )
        self.assertEqual(audit()["action"], "REFER FOR INDEPENDENT REDUCTION")
        self.assertEqual(audit()["hypothetical_upper_percent"]["1"], 100)

    def test_no_real_event_returns(self):
        stamp, clips = f.load(f.HERE / "frames.csv")
        self.assertEqual(clips, {})
        raw = f.apply(clips, ROOT / "coverage.csv", stamp)
        self.assertEqual(
            (raw["field"], raw["usable_count"], raw["hypothetical_upper_percent"]["1"]),
            ("ABSTAIN", 0, 100),
        )
        self.assertEqual(
            stamp, "603731fe6ba64a6a64df755de87f61184bd3440d03cff087d700ae4226631e91"
        )

    def test_matching_count_cannot_substitute_a_camera(self):
        with (ROOT / "sites.csv").open() as stream:
            sites = {r["ID"]: r for r in csv.DictReader(stream)}
        selected = {f"A{x:+d}" for x in (*range(-92, -83), *range(64, 75))}
        substitute = (selected - {"A-88"}) | {"B-88"}
        masks = dict.fromkeys(selected | substitute, make())
        seal = "1" * 64
        simulated(sites, selected, self.returns)
        initial = pretend(seal, masks, self.returns, selected)
        audit = self.returns.with_name("simulated-budget.csv")
        self.assertTrue(initial["survivor_bounds_attested"])
        self.assertEqual(initial["hypothetical_upper_percent"]["1"], 4)
        content = audit.read_bytes()
        for old, new in (
            (b"10000,20000", b"10001,20000"),
            (b"20000", b"20001"),
            (b"20000,10000", b"20000,10001"),
            (b"A-88", b"B-88"),
        ):
            audit.write_bytes(content.replace(old, new))
            r = f.apply(masks, self.returns, seal, audit)
            self.assertFalse(r["survivor_bounds_attested"])
            self.assertEqual(r["hypothetical_upper_percent"]["1"], 100)
        audit.write_bytes(content)
        simulated(sites, substitute, self.returns)
        final = f.apply(masks, self.returns, seal, audit)
        self.assertEqual(final["usable_count"], initial["usable_count"])
        self.assertEqual(
            final["minimum_simultaneous_coverage"],
            initial["minimum_simultaneous_coverage"],
        )
        self.assertNotEqual(final["review_sha256"], initial["review_sha256"])
        self.assertFalse(final["survivor_bounds_attested"])
        self.assertEqual(final["hypothetical_upper_percent"]["1"], 100)
        self.assertTrue(
            pretend(seal, masks, self.returns, substitute)["survivor_bounds_attested"]
        )

    def test_partial_flagged_rows_still_validate_populated_fields(self):
        base = (f.HERE / "frames.csv").read_bytes()
        self.path.write_bytes(base + b"A-89,11,,22500,22500,,0,cloud\n")
        self.assertIn("flagged", f.load(self.path)[1]["A-89"].reasons())
        for row in (
            b"A-89,nonnumeric,not-utc,22500,22500,,0,cloud\n",
            b"A-89,11,2026-04-31T00:00:00Z,22500,22500,,0,cloud\n",
            b"A-89,12,,,22500,,1.5,cloud\n",
        ):
            self.path.write_bytes(base + row)
            with self.assertRaises(f.planner.ReturnError):
                f.load(self.path)
