"""Sealed experiment on archived noise. No detector is given an injection time."""

import argparse
import base64
import hashlib
import json
import random
import struct
import sys
from array import array
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from itertools import pairwise

from dips.gaps import peaks
from dips.nights import blind as previous
from dips.nights import maskcheck, opus

from . import cohort, independent, inject, scan, timegate, veto
from .source import HERE, need, package, seal

N = 1024
TAGS = ("linux", "macos")
ARM = (1, 2, 4)
COHORT = "3df5afe655e37743f33944c36811301d7fb6bdc5fa3b08c13cec9af6ee37ea91"
BEFORE = "fd4ddb9b8604d5b07ce090cb329351e5184fd499"
LABEL = b"ss-241-center-v1|"


class Unusable(ValueError):
    """A fixed eligibility decision survives a subsequently unusable signal."""


def parse(raw, banned):
    """Exact decimal rescaling. Do not estimate noise from an injected series."""
    if not 3 <= len(raw) <= 2_000_000:
        raise Unusable("sample_count")
    power = 0
    values = []
    for item in raw:
        try:
            x = Decimal(item.decode("ascii"))
        except (UnicodeError, InvalidOperation) as exc:
            raise Unusable("unreadable") from exc
        if not x.is_finite() or x in banned:
            raise Unusable("invalid_value")
        if abs(x.as_tuple().exponent) > 18:
            raise Unusable("decimal_scale")
        power = max(power, -x.as_tuple().exponent)
        values.append(x)
    # The printed field is ten bytes. Convert each value without Decimal
    # context rounding, even when the exponent notation differs across rows.
    scaled = []
    for v in values:
        a, b = v.as_integer_ratio()
        x, remainder = divmod(a * 10**power, b)
        need(remainder == 0, "decimal conversion")
        scaled.append(x * veto.SIGNAL)
    median = sorted(scaled)[(len(scaled) - 1) // 2]
    if median <= 0:
        raise Unusable("median")
    if max(map(abs, scaled)) > min(2**61, median * 10**11):
        raise Unusable("scale")
    return array("q", scaled), median


@dataclass
class Window:
    t: tuple
    values: array
    median: int
    exposure: int
    frame: bytes
    normalized: array
    alarms: list
    control: list
    bounds: dict


def prepare(t, x, m, exposure):
    need(
        t[0] == 0
        and len(t) == len(x)
        and exposure == min(b - a for a, b in pairwise(t)),
        "shutter rule",
    )
    need(m == sorted(x)[(len(x) - 1) // 2] and m > 0, "normalization")
    original = veto.outcomes(t, x, m)
    check = independent.audit(t, x)
    need(original == check, "different coverage readers")
    return Window(
        t, x, m, exposure, peaks.header(t), array("d", (k / m for k in x)), *original
    )


def acquire(key, record, base, fetch):
    windows = {}
    failed = {}
    with timegate.staging() as root:
        xml, data, _ = timegate.streams(key, root, base, fetch)
        need(seal(data) == record["tab_sha256"], "changed original")
        a, b, forbidden = previous.column(xml)
        need((a, b) == (54, 64), "signal bounds")
        field = maskcheck.formats(xml)[1]
        n = record["block_rows"]
        for entry in cohort.chosen(record):
            i = entry[0]
            start = 264 + i * n * 212
            positions = range(start, start + n * 212, 212)
            t = previous.timestamps(data, positions, field, entry)
            try:
                x, m = parse([data[q + a : q + b] for q in positions], forbidden)
            except Unusable as exc:
                failed[str(i)] = str(exc)
                continue
            windows[i] = prepare(t, x, m, entry[1])
    need(
        len(windows) + len(failed) == len(cohort.chosen(record)) > 0,
        "missing fast block",
    )
    return windows, failed


def schedule(key, ids, n=N):
    need(
        sys.version_info[:2] == (3, 14) and ids == sorted(set(ids)) and ids,
        "random frame",
    )
    rng = random.Random(
        int.from_bytes(hashlib.sha256(LABEL + key.encode("ascii")).digest(), "big")
    )
    plan = [(i, None, 0, None, None, None) for i in ids]
    for j in range(n):
        i = rng.choice(ids)
        center = rng.randrange(veto.LEFT, veto.RIGHT)
        port = rng.choice(TAGS)
        dt = rng.choice((-5000, 5000))
        plan.extend((i, j, d, center, port, dt) for d in ARM)
    order = list(range(len(plan)))
    rng.shuffle(order)
    need(sorted(order) == list(range(len(plan))), "dispatch")
    return plan, order


def samples(w, d, center, port, dt):
    if center is None:
        return w.values, w.normalized
    y = inject.inject(w.t, w.values, w.median, port, d, center, dt, w.exposure)
    z = w.normalized[:]
    first = bisect_left(w.t, center - 2_050_000)
    end = bisect_right(w.t, center + 2_050_000)
    for j in range(first, end):
        z[j] = y[j] / w.median
    return y, z


def digest_motion(values):
    return seal(package(values))


def blind(windows, plan, order, inspect, detect):
    """Finish all responses before matching indices to the planted times."""
    answers = [None] * len(plan)
    audit = hashlib.sha256()
    refs = 0
    for idx in order:
        ident, j, denom, center, port, dt = plan[idx]
        w = windows[ident]
        y, z = samples(w, denom, center, port, dt)
        mask = inspect(w.t, y, w.frame)
        pair = detect(w.t, z, w.frame)
        if j is None or j % 256 == 0:
            need(pair == peaks.oracle(w.t, z), "alternate peak finder")
            marks = [w.t[k] for k in scan.unpack(mask, len(w.t))]
            truth = (
                w.alarms
                if j is None
                else [u for u, gap in independent.gaps(w.t, y) if gap <= 0]
            )
            need(marks == truth, "different local marks")
            refs += 1
        first, second = peaks.centers(w.t, pair)
        a = -1 if first is None else first
        b = -1 if second is None else second
        audit.update(struct.pack("<IIIqq", idx, len(w.t), len(mask), a, b))
        audit.update(mask)
        answers[idx] = mask, a, b
    need(all(r is not None for r in answers), "undispatched trace")
    return answers, audit.hexdigest(), refs


def peakstate(a, b, center):
    if a < 0:
        need(b < 0, "invalid second candidate")
        return 0, 0
    one = 2 if abs(a - 2 * center) <= 200000 else 1
    two = 2 if b >= 0 and abs(b - 2 * center) <= 200000 else one
    return one, two


def classify(w, center, d, answer):
    mask, a, b = answer
    low, high = w.bounds[d]
    zone = 2 if veto.inside(low, center) else int(veto.inside(high, center))
    start = bisect_left(w.t, center - veto.BAND)
    stop = bisect_right(w.t, center + veto.BAND)
    hit = scan.within(mask, start, stop)
    local = 2 if hit else int(scan.alarm(mask))
    need((zone != 2 or hit) and (zone != 0 or not hit), "falsified arrival certificate")
    one, two = peakstate(a, b, center)
    return (
        local + 3 * one + 9 * two + 27 * zone + 81 * int(veto.inside(w.control, center))
    )


def summarize(spans):
    return [len(spans), veto.measure(spans)]


def solve(key, windows, inspect, detect, n=N):
    ids = sorted(windows)
    plan, order = schedule(key, ids, n)
    answers, mark, refs = blind(windows, plan, order, inspect, detect)
    baseline = {}
    for idx, i in enumerate(ids):
        w = windows[i]
        mask, a, b = answers[idx]
        need(
            [w.t[k] for k in scan.unpack(mask, len(w.t))] == w.alarms,
            "baseline detector",
        )
        # Preserve interval endpoints and singleton components in a form the
        # reader can use without the archived signal or the injection engine.
        zones = json.loads(package([w.control, [w.bounds[d] for d in ARM]]))
        baseline[str(i)] = {
            "twice_peak_us": [a, b],
            "local": [len(w.alarms), *summarize(w.control)],
            "coverage": [[summarize(q) for q in w.bounds[d]] for d in ARM],
            "alarm_tags_sha256": digest_motion(w.alarms),
            "sets_us": zones,
            "zones_sha256": digest_motion(zones),
        }
    trials = bytearray()
    for task, answer in zip(plan[len(ids) :], answers[len(ids) :], strict=True):
        i, j, d, c, _, _ = task
        need(j == len(trials) // 3 and d == ARM[len(trials) % 3], "trial order")
        trials.append(classify(windows[i], c, d, answer))
    return {
        "controls": baseline,
        "trial_bytes": base64.b64encode(trials).decode("ascii"),
        "trials_sha256": seal(trials),
        "manifest_sha256": digest_motion([plan, order]),
        "scans_sha256": mark,
        "draws": n,
        "independent_scans": refs,
    }


def tag(data):
    return seal(b"arrival-coverage-v1\0" + package(data))


def measure(group, fetch):
    from .binding import verify

    pin = verify()
    records = cohort.census()
    base = opus.resolve() if fetch else timegate.labels.rms.NASA
    selected = [k for k in timegate.groups()[group] if cohort.chosen(records[k])]
    need(selected, "empty fast group")
    outcomes = {}
    with scan.scanner() as inspect, peaks.scanner() as detect:
        for key in selected:
            windows, failed = acquire(key, records[key], base, fetch)
            if failed:
                record = {"withheld": failed}
            else:
                record = solve(key, windows, inspect, detect)
            del windows
            outcomes[key] = record
            print("Processed", key, flush=True)
    return {
        "binding": pin,
        "clock_revision": BEFORE,
        "cohort": COHORT,
        "group": group,
        "flux_source": "archived infrared measurements with simulated optical deficits",
        "decision": "ABSTAIN",
        "field_credit": False,
        "recordings": outcomes,
    }


def finish(report, how, first=None):
    need(
        report["field_credit"] is False and report["decision"] == "ABSTAIN",
        "outside study",
    )
    group = report["group"]
    need(
        group in timegate.GROUPS and how in ("commit", "confirm", "check"),
        "unknown stage",
    )
    commitment = tag(report)
    if how == "commit":
        need(first is None, "unexpected result pin")
        print("::notice title=Arrival commitment::", group, commitment, flush=True)
        return
    if how == "confirm":
        need(first == commitment, "different from first commitment")
    else:
        names = json.loads((HERE / "disclosure.json").read_bytes())
        need(
            names[group]["commitment"] == commitment
            and (HERE / ("answer-" + group + ".json")).read_bytes() == package(report),
            "response drift",
        )
    from . import source

    source.expose("answer-" + group, report)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=timegate.GROUPS)
    cli.add_argument("mode", choices=("commit", "confirm", "check"))
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--first")
    opt = cli.parse_args()
    need(
        (opt.mode == "confirm") == bool(opt.first),
        "only the confirmation uses a prior commitment",
    )
    finish(measure(opt.group, opt.fetch), opt.mode, opt.first)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ArithmeticError, OSError, KeyError, TypeError) as exc:
        issue = str(exc) if type(exc) is ValueError else type(exc).__name__
        print("::error title=Arrival replay::No certificate.", issue[:125], flush=True)
        raise SystemExit(2) from None
