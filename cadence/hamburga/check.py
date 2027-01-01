"""Independently verify the printed catalogue screen and continuous pair test.

The target is checked using rational arithmetic and alternating-series
bounds. With --gaia the transfer counts are rebuilt from a relational
join by a different threshold test. There is no network operation.
"""

import argparse
import hashlib
import itertools
import json
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from math import floor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "55937cb89291fc709f785096f31c4e88fbfa4d60e4b43787de1ebe7bb84b7fac"
PRIOR = "1b7094d9bc3bd8c07f126fab09b8acb93ced3094"
DAYS = {
    "A": (6, 0, 7),
    "B": (6, 5, 40),
    "C": (6, 23, 9),
    "D": (10, 23, 8),
    "E": (26, 13, 48),
}
DEN = 100000000
PL = Q(31415926535897932384626433832795028841971693993, 10**46)
PH = PL + Q(1, 10**46)


def yes(ok, reason):
    if not ok:
        raise ValueError(reason)


def atan(x):
    # Bounds straddle the sum by the alternating series criterion.
    def total(n):
        return sum((-1) ** i * x ** (2 * i + 1) / (2 * i + 1) for i in range(n))

    return total(48), total(49)


def pi():
    a, b = atan(Q(1, 5))
    c, d = atan(Q(1, 239))
    yes(PL < 16 * a - 4 * d <= 16 * b - 4 * c < PH, "Machin enclosure")


def interval(xs, unit=1):
    a, b = xs
    yes(type(a) is type(b) is int and 0 <= b - a <= 6, "inexact interval")
    return Q(a, unit * DEN), Q(b, unit * DEN)


def sin_bound(deg):
    # Exact rational alternating pairs, with segments no larger than 45 deg.
    yes(0 <= deg < 45, "test domain")

    def value(x, n):
        term = x
        running = term
        for i in range(1, n):
            term = -term * x * x / (2 * i * (2 * i + 1))
            running += term
        return running

    return value(deg * PL / 180, 10), value(deg * PH / 180, 11)


def encloses(box, ratio):
    a, b = interval(box)
    yes(sin_bound(a)[1] <= ratio <= sin_bound(b)[0], "inverse sine")


def verify_single(result, params, tag):
    ph = params["physical"]
    s = Q(ph["rel_separation" + tag])
    k = Q(ph["k" + tag])
    small = s - Q(ph["rel_separation" + tag + "_error"])
    big = k + Q(ph["k" + tag + "error"])
    yes(0 < k < big < 1 and 1 + big < small < s, "detached scales")
    encloses(result["nesting_angle"], (1 - k) / s)
    encloses(result["contact_angle"], (1 + k) / s)
    encloses(result["box_contact_angle"], (1 + big) / small)
    p = Q(params["signal"]["wobble_period"])
    for name, drift in [("0", Q(0)), ("1/5", Q(1, 5))]:
        rec = result["nominal"][name]
        a, b = interval(rec["lower_bound_percent"], 100)
        yes(a >= 0, "negative probability")
        need = drift + 24 / p
        ratio = (1 - k) / s
        if a:
            yes(sin_bound(90 * a + need)[1] <= ratio, "claimed lower bound too high")
        yes(sin_bound(90 * b + need)[0] >= ratio, "claimed upper enclosure too low")
        yes(
            rec["class"] == ("obstruction" if a > Q(1, 20) else "undecided")
            and rec["aligned_phase_certain"] == (a > 0),
            "phase class",
        )
    size = result["scale"]
    radius = Q(params["signal"]["radius"])
    for name, mult in [
        ("primary_radius_km", 1),
        ("satellite_diameter_km", 2 * k),
        ("orbital_scale_km", s),
    ]:
        v = Q(size[name])
        yes(
            (v - Q(1, 200000)) ** 2
            <= (radius * mult) ** 2 / (1 + k * k)
            <= (v + Q(1, 200000)) ** 2,
            "physical conversion",
        )


def closest(gap, period, spread):
    # q is a possible number of half cycles. Work in elapsed seconds
    # and bound the distance to that count with a separate minimization.
    left, right = gap - 480, gap + 480
    best = Q(90)
    for n in range(floor(2 * right / (period - spread)) + 2):
        low = n * (period - spread) / 2
        high = n * (period + spread) / 2
        if high >= left and low <= right:
            return Q(0)
        if high < left:
            best = min(best, 360 * (left - high) / (period + spread))
        if low > right:
            best = min(best, 360 * (low - right) / (period - spread))
    return best


def verify(doc):
    pi()
    yes(hashlib.sha256((HERE / "plan.md").read_bytes()).hexdigest() == PLAN, "protocol")
    yes(
        doc["protocol"] == PRIOR
        and doc["half_window_s"] == 240
        and doc["interval_denominator"] == DEN,
        "plan mismatch",
    )
    yes(
        doc["station_deployment"] == "ABSTAIN"
        and doc["measurements"] == 0
        and doc["sky_track"] is None,
        "evidence change",
    )
    info = doc["hypotheses"]
    yes(info["asteroid"] == 449 and int(info["source_id"]) == -4284962806, "target")
    yes(set(doc["single"]) == {"1", "2"}, "lost branch")
    for label, item in doc["single"].items():
        verify_single(item, info, label)
    marks = {}
    for label, (d, h, m) in DAYS.items():
        yes(
            doc["forecast_times"][label] == f"2027-01-{d:02}T{h:02}:{m:02}Z", "calendar"
        )
        marks[label] = 60 * (1440 * d + 60 * h + m)
    yes(
        set(doc["pair"]) == {"".join(t) for t in itertools.combinations(DAYS, 2)}
        and doc["brightest"] == "AE",
        "pair set",
    )
    model = info["physical"]
    scores = {}
    signal = info["signal"]
    p = Q(signal["wobble_period"]) * 3600
    for pair, row in doc["pair"].items():
        i, j = pair
        delta = marks[j] - marks[i]
        yes(delta == row["gap_seconds"], "epoch distance")
        for name, spread in [
            ("nominal", Q(0)),
            ("one", Q(signal["wobble_period_error"]) * 3600),
            ("wide", Q(signal["confidence_interval_period"]) * 3600),
        ]:
            a = closest(delta, p, spread)
            block = row[name]
            yes(a == Q(block["separation_deg"]), "minimum orbital angle")
            rec = block["attained"]
            n = rec["half_turn"]
            yes(type(n) is int and n >= 0 and 0 <= a <= 90, "winding number")
            if rec["type"] == "alias":
                yes(
                    a == 0
                    and n * (p + spread) >= 2 * (delta - 480)
                    and n * (p - spread) <= 2 * (delta + 480),
                    "alias",
                )
            else:
                l = rec["type"] == "short_gap_long_period"
                yes(l or rec["type"] == "long_gap_short_period", "corner")
                x = Q(
                    360 * (delta + (-480 if l else 480)), p + (spread if l else -spread)
                )
                yes(abs(x - 180 * n) == a, "witness")
            for mode, z in [("mean", 0), ("box", 1)]:
                limit = max(
                    (1 + Q(model["k" + t]) + z * Q(model["k" + t + "error"]))
                    / (
                        Q(model["rel_separation" + t])
                        - z * Q(model["rel_separation" + t + "_error"])
                    )
                    for t in ("1", "2")
                )
                bound = block[mode]
                low, high = interval(bound["critical_angle"])
                yes(
                    sin_bound((a - high) / 2)[1]
                    <= limit
                    <= sin_bound((a - low) / 2)[0],
                    "pair enclosure",
                )
                yes(
                    not any(low <= x <= high for x in (5, 30))
                    and bound["sufficient_caps"] == [x for x in (5, 30) if x < low],
                    "angle classification",
                )
        scores[pair] = a
    yes(doc["priority"] == sorted(scores, key=lambda p: (-scores[p], p)), "ranking")
    yes(
        doc["top_pairs"]
        == sorted(k for k, v in scores.items() if v == max(scores.values())),
        "best pair",
    )
    print(
        "Verified both scales, three period ranges, all 10 pairs and the one-date obstruction."
    )


def source_check(doc, base):
    import duckdb

    conn = duckdb.connect(":memory:")
    records = json.loads((HERE.parents[1] / "gaia/scales.json").read_bytes())["sources"]
    for view, kind in [("signals", "Detections"), ("models", "PhysModel")]:
        f = base / ("AstrometricSatellite" + kind + ".parquet")
        raw = f.read_bytes()
        yes(
            hashlib.sha256(raw).hexdigest() == records[kind]["sha256"]
            and hashlib.md5(raw).hexdigest() == records[kind]["md5"],
            "actual data changed",
        )
        conn.read_parquet(str(f)).create_view(view)
        ((count,),) = conn.sql(f"SELECT count(*) FROM {view}").fetchall()
        yes(count == records[kind]["total_rows"], "count")
        parts = doc["hypotheses"]["signal" if kind == "Detections" else "physical"]
        rows = conn.sql("SELECT * FROM " + view + " WHERE number_mp=449")
        (target,) = rows.fetchall()
        d = dict(zip(rows.columns, target, strict=True))
        yes(
            d["source_id"] == -4284962806 and all(d[k] == v for k, v in parts.items()),
            "input drift",
        )
    counts = Counter()
    slots = Counter()
    by = {}
    next_key = None
    worst_gap = Decimal(2)
    with localcontext() as ctx:
        ctx.prec = 60
        for branch in ("1", "2"):
            sql = f"""SELECT m.number_mp, m.model_number, m.source_id, m.k{branch}, m.rel_separation{branch}, s.wobble_period
            FROM models m FULL OUTER JOIN signals s
            ON (m.source_id=s.source_id AND m.number_mp=s.number_mp)
            ORDER BY m.number_mp,m.model_number,s.transit_id"""
            for n, k, src, beta, sep, period in conn.sql(sql).fetchall():
                yes(n and src and k and period and period > 0, "unmatched")
                current = (branch, n, k, src)
                usable = beta is not None and sep is not None
                if next_key != current:
                    slots["tested" if usable else "unpaired"] += 1
                    next_key = current
                seen = by.setdefault(n, set())
                if not usable:
                    counts["unpaired"] += 1
                    continue
                yes(0 < beta <= 1 and sep > 1 + beta, "detached pair")
                # Classify directly by comparing two sines at the 5% boundary.
                # For these inputs 0 < theta < 9 degrees. With 60 decimal
                # places the rounding and Taylor tail are below 1e-37.
                theta = Decimal("4.7") + Decimal(24) / Decimal(period)
                yes(0 < theta < 9, "small argument")
                x = theta * Decimal(PL.numerator) / Decimal(PL.denominator) / 180
                term = y = x
                for i in range(1, 13):
                    term *= -x * x / (2 * i * (2 * i + 1))
                    y += term
                gap = (1 - Decimal(beta)) / Decimal(sep) - y
                worst_gap = min(worst_gap, abs(gap))
                verdict = "obstruction" if gap > 0 else "undecided"
                counts[verdict] += 1
                seen.add(verdict)
    yes(worst_gap > Decimal("1e-20"), "insufficient precision")
    classes = Counter(
        "obstruction"
        if "obstruction" in v
        else "tested_without_obstruction"
        if v
        else "no_resolved_test"
        for v in by.values()
    )
    yes(
        len(by) == 718
        and slots == doc["transfer"]["physical_branch_slots"]
        and counts == doc["transfer"]["signal_by_slot"]
        and classes == doc["transfer"]["objects"],
        "transfer mismatch",
    )
    print(
        "Independent full outer join",
        len(by),
        "objects",
        sum(counts.values()),
        "combinations, nearest sine threshold distance",
        f"{worst_gap:.3g}",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gaia", type=Path)
    args = parser.parse_args()
    result = json.loads((HERE / "screen.json").read_bytes())
    verify(result)
    if args.gaia:
        source_check(result, args.gaia)
    else:
        print("Catalogue counts require --gaia with both verified Parquet files.")
