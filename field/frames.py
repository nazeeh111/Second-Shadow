"""Private timing checks for a blinded acquisition log. No signal or location export."""

import argparse
import csv
import io
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

import planner
from comparison.matched import floor_depth

HERE = Path(__file__).resolve().parent
FORECAST = "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7"
PLAN = "158d821407d751a00bf87d853c4c3a31511496561a7ea854ff19d96b7537a5f1"
SITES = "3260bac62b907c78b4bbbb2127da01a47373bb81704e7e265984d6fea4a1f943"
COLUMNS = [
    "ID",
    "frame",
    "mid_utc",
    "exp_min_us",
    "exp_max_us",
    "shared_us",
    "jitter_us",
    "quality",
]
UTC = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z"
)
US = timedelta(microseconds=1)
SECOND = Decimal("0.000001")
FLAGS = {"ok", "cloud", "gap", "saturated", "unknown", "clock", "dropped", "missing"}


def require(ok, text):
    if not ok:
        raise planner.ReturnError(text)


def pins():
    fp = (HERE.parent / "forecast.json").read_bytes()
    sites = (HERE.parent / "sites.csv").read_bytes()
    require(
        sha256(fp).hexdigest() == FORECAST
        and sha256(sites).hexdigest() == SITES
        and sha256((HERE / "frame-plan.md").read_bytes()).hexdigest() == PLAN,
        "Check the frozen public inputs.",
    )
    start, end = map(datetime.fromisoformat, json.loads(fp)["record_utc"])
    ids = {r["ID"] for r in csv.DictReader(sites.decode().splitlines())}
    require(
        len(ids) == 56 and (end - start) // US == 241_000_000, "Unexpected campaign."
    )
    return start, ids


@dataclass(frozen=True, slots=True)
class Frame:
    seq: int
    mid: int
    lo: int
    hi: int
    shared: int
    residual: int

    @property
    def error(self):
        return self.shared + self.residual


def parse(row, start, *, flagged=False):
    seq, utc, *values = row
    require(
        (UTC.fullmatch(utc) or (flagged and not utc))
        and all(
            re.fullmatch(r"[0-9]{1,18}", s) or (flagged and not s)
            for s in [seq, *values]
        ),
        "Use UTC with Z and unsigned integer counts and durations.",
    )
    try:
        dt = datetime.fromisoformat(utc) if utc else None
    except ValueError:
        raise planner.ReturnError("Invalid UTC in the frame log.") from None
    if flagged and not all(row):
        return None
    return Frame(int(seq), (dt - start) // US, *map(int, values))


def pair(a, b):
    """All durations in integer us. The shared offset cancels in the gap."""
    err = a.residual + b.residual
    step = b.mid - a.mid
    low, high = step - err, step + err
    reasons = set()
    if a.seq + 1 != b.seq:
        reasons.add("counter")
    if a.shared != b.shared:
        reasons.add("shared_offset")
    if high > 25_000 or low <= 0:
        reasons.add("cadence")
    if low * 2 < a.hi + b.hi:
        reasons.add("overlap")
    if 10 * min(a.lo, b.lo) < 9 * high:
        reasons.add("duty")
    return high, reasons


@dataclass(slots=True)
class Clip:
    first: Frame | None = None
    last: Frame | None = None
    n: int = 0
    max_step: int = 0
    max_clock: int = 0
    faults: set[str] = field(default_factory=set)

    def add(self, item):
        self.n += 1
        if not 20_000 <= item.lo <= item.hi <= 25_000:
            self.faults.add("exposure")
        self.max_clock = max(self.max_clock, item.error)
        if item.error > 5_000:
            self.faults.add("clock")
        if self.last is not None:
            high, issues = pair(self.last, item)
            self.max_step = max(self.max_step, high)
            self.faults.update(issues)
        else:
            self.first = item
        self.last = item

    def reasons(self):
        bad = set(self.faults)
        if self.n < 9_640:
            bad.add("short")
        if (
            self.first is None
            or 2 * (self.first.mid + self.first.error) > self.first.lo
        ):
            bad.add("start")
        if (
            self.last is None
            or 2 * (self.last.mid - self.last.error) + self.last.lo < 482_000_000
        ):
            bad.add("end")
        return bad

    def matches(self, frame, clock):
        return (
            not self.reasons()
            and self.max_step * SECOND <= frame
            and self.max_clock * SECOND <= clock
        )


def load(path):
    """Hash the exact same bytes being checked, including blank lines and flags."""
    start, sites = pins()
    seal = sha256(
        b"second-shadow/frame-log/v1\0" + bytes.fromhex(FORECAST + PLAN + SITES)
    )
    clips = {}
    with path.open("rb") as raw:

        def lines():
            for i, line in enumerate(raw):
                seal.update(line)
                yield line.decode("utf-8-sig" if i == 0 else "utf-8")

        rows = csv.reader(lines(), strict=True)
        require(next(rows, None) == COLUMNS, "Use the exact field/frames.csv header.")
        for record in rows:
            require(
                len(record) == 8 and record[0] in sites and record[-1] in FLAGS,
                "Unknown station, quality or malformed frame record.",
            )
            name, *values, quality = record
            clip = clips.setdefault(name, Clip())
            if quality != "ok":
                clip.faults.add("flagged")
                # Preserve measured timestamps even on bad frames. Otherwise a
                # cloud flag would also look like a skipped hardware sequence.
            item = parse(values, start, flagged=quality != "ok")
            if item is not None:
                clip.add(item)
    return seal.hexdigest(), clips


def summary(clips):
    counts = Counter()
    for clip in clips.values():
        counts.update(clip.reasons())
    return {
        "field": "ABSTAIN",
        "field_credit": False,
        "logged": len(clips),
        "timing_pass": sum(not v.reasons() for v in clips.values()),
        "timing_failures": dict(sorted(counts.items())),
    }


AUDIT = ["review_sha256", "ID", "path_ppm", "regional_ppm", "miss_ppm"]


def approved(path, fingerprint, ids):
    """Require an explicit, per-camera witness of the externally audited masks."""
    if path is None:
        return False
    seen = set()
    consistent = True
    with path.open(newline="", encoding="utf-8-sig") as stream:
        records = csv.reader(stream, strict=True)
        require(
            next(records, None) == AUDIT, "Use the exact field/survivors.csv header."
        )
        for row in records:
            require(
                len(row) == 5
                and re.fullmatch(r"[0-9a-f]{64}", row[0])
                and row[1] not in seen
                and all(re.fullmatch(r"[0-9]{1,7}", value) for value in row[2:]),
                "Malformed or duplicate audit entry.",
            )
            seen.add(row[1])
            a, b, c = map(int, row[2:])
            consistent &= (
                row[0] == fingerprint and a <= 10_000 and b <= 20_000 and c <= 10_000
            )
    return bool(ids and consistent and seen == ids)


def apply(clips, reports, stamp, audit=None):
    """A candidate or ambiguous row bypasses all timing filters for human review."""

    def gate(k, frame, clock):
        return k in clips and clips[k].matches(frame, clock)

    require(re.fullmatch(r"[0-9a-f]{64}", stamp), "Missing frame commitment.")
    blob = reports.read_bytes()
    result = planner.review_stream(
        io.StringIO(blob.decode("utf-8-sig"), newline=""), frame_gate=gate
    )
    ids = {r["id"] for r in result["station_checks"] if r["status"] == "credited"}
    material = (
        b"second-shadow/review/v1\0"
        + bytes.fromhex(stamp)
        + sha256(blob).digest()
        + ("\n".join(sorted(ids))).encode("ascii")
    )
    fingerprint = sha256(material).hexdigest()
    positions = [Fraction(str(x)) for x in result["projected_km"]]
    radius = Fraction(19, 20)
    depth = floor_depth([(y - radius, y + radius) for y in positions])
    veto = bool(result["vetoes"])
    audited = approved(audit, fingerprint, ids) if not veto else False
    safe = audited and not veto
    return {
        **summary(clips),
        "review_sha256": fingerprint,
        "action": result["action"],
        "review_required": veto,
        "usable_count": len(positions),
        "minimum_simultaneous_coverage": depth,
        "without_supporting_frames": sum(
            "independent frame check" in r["reasons"] for r in result["station_checks"]
        ),
        "survivor_bounds_attested": audited,
        "hypothetical_upper_percent": {
            str(n): 3 + n if safe and depth >= n else 100 for n in (1, 2)
        },
    }


def run(args):
    stamp, clips = load(args.log)
    if args.mode == "seal":
        return {**summary(clips), "log_commitment": stamp, "scope": "timing only"}
    require(
        args.expect == stamp,
        "Timing log differs from the supplied commitment. Preserve both copies for review.",
    )
    return apply(clips, args.reports, stamp, args.mask_audited)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    command = p.add_subparsers(dest="mode", required=True)
    for name in ("seal", "check"):
        sub = command.add_parser(name)
        sub.add_argument("log", type=Path)
        if name == "check":
            sub.add_argument("reports", type=Path)
            sub.add_argument(
                "--expect", required=True, help="Digest retained before inspection"
            )
            sub.add_argument(
                "--mask-audited",
                type=Path,
                metavar="PRIVATE_CSV",
                help="Private record of an external audit on this exact surviving set",
            )
    print(
        json.dumps(
            planner.return_cli(p, run, p.parse_args()), indent=2, allow_nan=False
        )
    )


if __name__ == "__main__":
    main()
