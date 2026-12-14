"""Exact conditional mask calculations for synthetic stations, before and after loss."""

import argparse
import csv
import io
import json
from fractions import Fraction as F
from hashlib import sha256
from math import comb, prod

from . import check

BASE = F(1, 25)
TARGET = F(1, 20)
ALLOWANCE = (TARGET - BASE) / (1 - BASE)
NOTE = "963ba07674554afcf584324e0c92c5bccf654a44fb37401fe9ec350963fca89c"
WEB = check.ROOT / "docs" / "moving-data.js"


def forecast(profile, p, rho):
    check.need(
        len(profile) == 11 and all(type(n) is int and 0 <= n <= 2 for n in profile),
        "pair roster",
    )
    check.need(
        all(isinstance(v, F) and 0 <= v <= 1 for v in (p, rho)),
        "need fractions in [0,1]",
    )
    twice = p * p + rho * p * (1 - p)
    q = [(F(1), p, twice)[n] for n in profile]
    worst = max(q)
    return {
        "pair": twice,
        "no_hit": worst,
        "miss": BASE + (1 - BASE) * worst,
        "min_active": 11 if p <= ALLOWANCE else (22 if twice <= ALLOWANCE else None),
        "family_gap": [worst, min(F(1), sum(q))],
        "independent_gap": 1 - prod(1 - v for v in q),
    }


def after(profile):
    check.need(
        len(profile) == 11 and all(type(n) is int and 0 <= n <= 2 for n in profile),
        "unregistered layout",
    )
    return BASE if min(profile) else F(1)


def census():
    # Multiply (2x+x^2) once per pair. Empty pairs cannot pass.
    counts = [1]
    for _ in range(11):
        new = [0] * (len(counts) + 2)
        for k, n in enumerate(counts):
            new[k + 1] += 2 * n
            new[k + 2] += n
        counts = new
    check.need(
        counts == [0] * 11 + [comb(11, i) * 2 ** (11 - i) for i in range(12)]
        and sum(counts) == 3**11,
        "mask count",
    )
    return counts


def inputs():
    check.need(
        sha256((check.HERE / "reliability.md").read_bytes()).hexdigest() == NOTE,
        "changed model",
    )
    event, doc, sites = check.read()
    proof = check.analyze(event, doc, sites)
    check.need(
        proof == json.loads((check.HERE / "proof.json").read_bytes())
        and proof["one_per_pair_masks"] == 2048
        and proof["observations"] == 0,
        "unverified assignments",
    )
    rows = {r["ID"]: r for r in csv.DictReader(io.StringIO(sites.decode()))}
    pairs = []
    for h, pair in zip(doc["lower_bound_witnesses_km"], doc["columns"], strict=True):
        check.need(proof["witnesses"][str(h)] == pair, "unknown witness")
        pairs.append(
            {
                "witness": h,
                "band": rows[pair[0]]["band"],
                "members": [
                    {
                        "key": k,
                        "time": rows[k]["nominal_UTC"][11:-1],
                        "normal": rows[k]["nominal_normal_km"],
                    }
                    for k in pair
                ],
            }
        )
    return {
        "field": "ABSTAIN",
        "status": "SIMULATED",
        "pairs": pairs,
        "mask_counts": census(),
    }


def assets():
    # Cross-check the browser at both exact boundaries, all possible roster
    # count profiles and the two deterministic endpoints of the marginal.
    cases = []
    for p, rho in [
        (F(0), F(1)),
        (F(1, 100), F(1)),
        (F(1, 20), F(0)),
        (F(1, 20), F(1, 6)),
        (F(1, 20), F(17, 100)),
        (F(1, 10), F(1, 216)),
        (F(1), F(0)),
    ]:
        for k in range(12):
            for singles in range(12 - k):
                n = [2] * k + [1] * singles + [0] * (11 - k - singles)
                v = forecast(n, p, rho)
                encode = lambda v: [v.numerator, v.denominator]
                cases.append(
                    [
                        k,
                        singles,
                        *encode(p),
                        *encode(rho),
                        v["min_active"],
                        float(v["miss"]),
                        *[float(z) for z in v["family_gap"]],
                        float(v["independent_gap"]),
                        float(after(n)),
                    ]
                )
    return inputs(), cases


def bundle():
    data, _ = assets()
    return (
        "const crossingRoster = " + json.dumps(data, indent=2, sort_keys=True) + ";\n"
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--cases", action="store_true")
    args = p.parse_args()
    if args.cases:
        print(json.dumps(assets()[1], separators=(",", ":")))
    else:
        body = bundle()
        if args.write:
            with WEB.open("xb") as f:
                f.write(body)
        check.need(WEB.read_bytes() == body, "different demonstration")
        print(
            "Conditional geometry only.",
            sum(census()),
            "complete masks of",
            4**11,
            "ABSTAIN",
        )
