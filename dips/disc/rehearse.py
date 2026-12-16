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
from decimal import Decimal, InvalidOperation
from fractions import Fraction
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


def photometry(f, s):
    """Use the recorded decimal values for eligibility before normalizing flux."""
    try:
        # Limit field sizes and numerical range before constructing rationals.
        need(all(len(x) <= 128 for x in (f, s)), "invalid photometry")
        flux, sigma = map(Decimal, (f, s))
        need(
            all(
                x.is_finite() and x > 0 and -300 <= x.adjusted() <= 300
                for x in (flux, sigma)
            ),
            "invalid flux or uncertainty",
        )
    except InvalidOperation:
        raise Ineligible("photometry is not numeric") from None
    ratio = Fraction(flux) / Fraction(sigma)
    need(ratio >= 10, "S/N below 10")
    return float(flux), min(10**9, ratio.numerator * 1000 // ratio.denominator)


def spacing(step, previous_d, d, previous_jitter, jitter):
    """Test both extrema after cancellation of one proven constant offset."""
    error = previous_jitter + jitter
    low, high = step - error, step + error
    need(0 < low and high <= 25_000, "nonmonotonic time, gap or low cadence")
    need(2 * low >= d + previous_d, "overlapping exposures")
    duty = 10**6 * min(d, previous_d) // high
    need(duty >= 900_000, "open-shutter fraction below 90 percent")
    return high, duty


def window_open(t, e, errors, shared_us, duration=DURATION):
    """Minimum total open time in half-microseconds for nonoverlapping shutters.

    Each frame's overlap as a function of its center is trapezoidal. For
    fixed common displacement its minimum over the jitter interval occurs
    at an endpoint. On the left of the window only the earliest position
    matters, on the right only the latest. Interior frames contribute their
    full length. The aggregate is piecewise linear in the common offset.
    """
    size, limit = 2 * duration, 2 * shared_us
    fixed, ramps, cuts = 0, [], {-limit, limit}
    for mid, d, total in zip(t, e, errors, strict=True):
        if 2 * (mid - total) >= d and 2 * (mid + total) <= size - d:
            fixed += 2 * d
            continue
        sign, distance = (1, mid) if 2 * mid <= duration else (-1, duration - mid)
        value = 2 * (distance - (total - shared_us)) + d
        ramps.append((sign, value, 2 * d))
        for y in (0, 2 * d):
            x = sign * (y - value)
            if abs(x) <= limit:
                cuts.add(x)
    return fixed + min(
        sum(max(0, min(cap, b + sign * x)) for sign, b, cap in ramps) for x in cuts
    )


def prepare(rows, shared_us=0):
    """Time zero is a rehearsal start. Accept only a complete, quiet sequence."""
    need(next(rows, None) == COLUMNS, "header mismatch")
    need(type(shared_us) is int and 0 <= shared_us <= 5000, "invalid common offset")
    t, e, y, errors = [], [], [], []
    worst_clock = previous_jitter = worst_jitter = max_gap = 0
    min_duty = 10**6
    min_snr_milli = 10**9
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
        flux, snr_milli = photometry(record[3], record[4])
        need(
            20_000 <= d <= 25_000 and 0 <= c <= 5_000,
            "exposure or clock outside limits",
        )
        need(c >= shared_us, "common offset exceeds clock bound")
        jitter = c - shared_us
        if t:
            high, duty = spacing(s - t[-1], e[-1], d, previous_jitter, jitter)
            max_gap, min_duty = max(max_gap, high), min(min_duty, duty)
        previous_jitter = jitter
        worst_jitter = max(worst_jitter, jitter)
        min_snr_milli = min(min_snr_milli, snr_milli)
        worst_clock = max(worst_clock, c)
        errors.append(c)
        t.append(s)
        e.append(d)
        y.append(flux)
    need(
        len(t) > 1
        and 2 * t[0] - e[0] + 2 * errors[0] <= 0
        and 2 * t[-1] + e[-1] - 2 * errors[-1] >= 2 * DURATION,
        "short baseline after clock allowance",
    )
    # Keep every exposure that can touch the closed interval, including
    # observations nominally centered outside it. Normalize and scan the same set.
    opened = window_open(t, e, errors, shared_us)
    keep = [
        i
        for i, (mid, duration, error) in enumerate(zip(t, e, errors, strict=True))
        if 2 * (mid + error) + duration >= 0
        and 2 * (mid - error) - duration <= 2 * DURATION
    ]
    n_recorded = len(t)
    t, e, y = ([v[i] for i in keep] for v in (t, e, y))
    need(len(t) >= 9640, "too few valid samples")
    level = median(y)
    y = [v / level for v in y]
    need(all(math.isfinite(v) and 0 < v < 1e6 for v in y), "photometric scale unstable")
    gaps = [b - a for a, b in itertools.pairwise(t)]
    result = {
        "frames": len(t),
        "recorded_frames": n_recorded,
        "outside_midpoints_retained": sum(x < 0 or x > DURATION for x in t),
        "window_open_half_us_min": opened,
        "window_duty_min_ppm": 10**6 * opened // (2 * DURATION),
        "duty_gate": "per_neighbor",
        "max_interval_us": max_gap,
        "max_nominal_interval_us": max(gaps),
        "shared_us": shared_us,
        "max_jitter_us": worst_jitter,
        "max_clock_bound_us": worst_clock,
        "min_declared_snr": min_snr_milli / 1000,
        "min_duty_ppm": min_duty,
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
        "--shared-us",
        type=int,
        default=0,
        help="independently justified constant component of each absolute timing bound, in microseconds",
    )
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
            csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True),
            a.shared_us,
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
        screen_sha256=sha256(
            b"second-shadow/rehearsal/v2\0" + a.shared_us.to_bytes(2, "big") + raw
        ).hexdigest(),
        expected_detector_sha256=HASH,
    )
    if a.trials:
        build()
        report.update(
            status="REHEARSAL ONLY",
            detector_sha256=HASH,
            diagnostics=study(t, e, y, read(2)[1], a.trials, a.seed, a.sessions),
        )
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(run())
