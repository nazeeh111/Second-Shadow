"""Private, baseline-only screening for a camera rehearsal. Never assigns field credit."""

import argparse
import csv
import io
import itertools
import json
import math
import random
import re
import sys
from bisect import bisect_left, bisect_right
from hashlib import sha256
from pathlib import Path
from statistics import median

from optics import DEPTH, IMPACTS, build, read
from recovery import HASH, infer, lower

COLUMNS = ["mid_us", "exposure_us", "clock_bound_us", "flux", "sigma", "quality"]
DURATION = 241_000_000
GATES = {"field": "ABSTAIN", "field_credit": False, "injection_attestation": False}


class Ineligible(ValueError):
    """Privacy-safe reason for withholding a recording."""


def need(condition, reason):
    if not condition:
        raise Ineligible(reason)


def prepare(rows):
    """Time zero is a rehearsal start. Accept only a complete, quiet sequence."""
    need(next(rows, None) == COLUMNS, "header mismatch")
    t, e, y = [], [], []
    worst_clock = 0
    min_snr = math.inf
    for record in rows:
        need(
            len(record) == 6 and record[5] == "ok",
            "quality flag, empty value or malformed row",
        )
        need(
            all(re.fullmatch(r"-?[0-9]{1,12}", x) for x in record[:3]),
            "invalid integer timing",
        )
        s, d, c = map(int, record[:3])
        try:
            flux, sigma = map(float, record[3:5])
        except ValueError:
            raise Ineligible("photometry is not numeric") from None
        need(
            all(math.isfinite(v) and v > 0 for v in (flux, sigma))
            and math.isfinite(flux / sigma),
            "invalid flux or uncertainty",
        )
        need(flux / sigma >= 10, "S/N below 10")
        need(
            20_000 <= d <= 25_000 and 0 <= c <= 5_000,
            "exposure or clock outside limits",
        )
        if t:
            step = s - t[-1]
            need(0 < step <= 25_000, "nonmonotonic time, gap or low cadence")
            need(2 * step >= d + e[-1], "overlapping exposures")
            need(
                10 * min(d, e[-1]) >= 9 * step, "open-shutter fraction below 90 percent"
            )
        min_snr = min(min_snr, flux / sigma)
        worst_clock = max(worst_clock, c)
        t.append(s)
        e.append(d)
        y.append(flux)
    need(
        len(t) > 1
        and 2 * t[0] - e[0] + 2 * worst_clock <= 0
        and 2 * t[-1] + e[-1] - 2 * worst_clock >= 2 * DURATION,
        "short baseline after clock allowance",
    )
    lo = bisect_left(t, 0)
    hi = bisect_right(t, DURATION)
    t, e, y = t[lo:hi], e[lo:hi], y[lo:hi]
    need(len(t) >= 9640, "too few valid samples")
    level = median(y)
    y = [v / level for v in y]
    need(all(math.isfinite(v) and 0 < v < 1e6 for v in y), "photometric scale unstable")
    gaps = [b - a for a, b in itertools.pairwise(t)]
    result = {
        "frames": len(t),
        "max_interval_us": max(gaps),
        "max_clock_bound_us": worst_clock,
        "min_declared_snr": math.floor(min(min_snr, 1e6) * 1000) / 1000,
        "min_duty_ppm": min(10**6 * min(a, b) // g for a, b, g in zip(e, e[1:], gaps)),
    }
    return result, [x / 1e6 for x in t], [d / 1e6 for d in e], y


def study(t, e, y, curves, count, seed, multiplicity):
    # Every trace is searched in full. No truth, flag, location, file name or
    # candidate mask is sent to the detector. Offset signs share injection times.
    rng = random.Random(seed)
    labels = [
        (b, q, drift) for b in IMPACTS for q in (1, 0.5) for drift in (-5000, 5000)
    ]
    hits = dict.fromkeys(labels, 0)
    jobs = [(None, None)]
    for b in IMPACTS:
        for _ in range(count):
            x = rng.uniform(3, DURATION / 1e6 - 3)
            for q in (1, 0.5):
                for drift in (-5000, 5000):
                    jobs.append(((b, q, drift), x))
    rng.shuffle(jobs)

    def produce():
        for key, x in jobs:
            if key is None:
                yield (key, x), t, y
                continue
            b, q, drift = key
            center = x + drift / 1e6
            flux = y.copy()
            for i in range(bisect_left(t, center - 2.1), bisect_right(t, center + 2.1)):
                flux[i] -= DEPTH * q * curves[b](t[i] - center, e[i])
            yield (key, x), t, flux

    alarm = None
    total = 0
    for (key, x), guess in infer(produce()):
        total += 1
        if key is None:
            alarm = guess is not None
        else:
            hits[key] += int(guess is not None and abs(guess - x) <= 0.1)
    need(total == 1 + 12 * count and alarm is not None, "missing trial")
    return {
        "blank_alarm": alarm,
        "review": "REVIEW BLANK" if alarm else "REHEARSAL ONLY",
        "trials_per_cell": count,
        "seed": seed,
        "bonferroni_cells": 12 * multiplicity,
        "rates": [
            {
                "impact_km": b,
                "fraction": q,
                "offset_us": drift,
                "hits": k,
                "lower_ppm": lower(k, count, 12 * multiplicity),
            }
            for (b, q, drift), k in hits.items()
        ],
    }


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "input", type=Path, help="one rehearsal CSV, never the occultation itself"
    )
    p.add_argument(
        "--trials", type=int, default=0, help="per cell, zero checks sampling only"
    )
    p.add_argument("--seed", type=int, default=39620261222)
    p.add_argument(
        "--sessions",
        type=int,
        default=1,
        help="predeclared total sessions for multiplicity",
    )
    a = p.parse_args()
    if not (0 <= a.trials <= 4096 and 1 <= a.sessions <= 100000):
        p.error("expected 0–4096 trials and 1–100000 sessions")
    try:
        raw = a.input.read_bytes()
        result, t, e, y = prepare(
            csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        )
    except (csv.Error, UnicodeError, OSError, Ineligible) as exc:
        reason = (
            str(exc) if isinstance(exc, Ineligible) else "file unreadable or malformed"
        )
        print(json.dumps(dict(**GATES, status="WITHHOLD", reason=reason)))
        return 2
    report = dict(
        **GATES,
        status="SAMPLING ONLY",
        screen=result,
        recording_sha256=sha256(raw).hexdigest(),
        detector_sha256=HASH,
    )
    if a.trials:
        build()
        report.update(
            status="REHEARSAL ONLY",
            diagnostics=study(t, e, y, read(2)[1], a.trials, a.seed, a.sessions),
        )
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(run())
