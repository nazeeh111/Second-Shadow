"""Inspect a return mask on the paired simulations. No field observations."""

import argparse
import json
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
from math import comb

from transit.earth import need

from . import check

PIN = "8eb4e34445abb465c5c11f403fbd33620e50103fe94e7e3f0a0a1a039d05c48f"
TAGS = {"full": "K", "density": "R"}


def verified():
    check.inputs()
    raw = (check.HERE / "proof.json").read_bytes()
    doc = json.loads(raw)
    need(
        sha256(raw).hexdigest() == PIN
        and doc["certificate"] == check.LOCK
        and doc["observations"] == 0
        and doc["field"] == "ABSTAIN",
        "different proof",
    )
    for key in TAGS:
        v = doc["domains"][key]
        need(
            v["coverage"]["passes"] is True
            and v["unique_pair_margin_mm"] > 0
            and v["pairs_required"] == v["pairs_sufficient"] == v["critical_pairs"],
            "no pair criterion",
        )
    return {k: doc["domains"][k]["pairs_required"] for k in TAGS}


def options(name, n):
    return [(f"{TAGS[name]}A{i:03d}", f"{TAGS[name]}B{i:03d}") for i in range(1, n + 1)]


def inspect(lost, pairs):
    missing = set(lost)
    need(
        len(lost) == len(missing)
        and all(x in {v for pair in pairs for v in pair} for x in missing),
        "wrong or duplicate simulated ID",
    )
    empty = [pair for pair in pairs if set(pair) <= missing]
    return {
        "evidence": "SIMULATED ONLY",
        "field": "ABSTAIN",
        "actual_observations": 0,
        "simulated_recordings": 2 * len(pairs) - len(lost),
        "empty_pairs": empty,
        "conditional_upper": "1" if empty else "1/25",
        "fewest_pre_event_repairs": len(empty),
        "one_possible_repair": [a for a, b in empty],
    }


def any_hole(n, p):
    need(type(n) is int and n > 0 and type(p) is Q and 0 <= p <= 1, "invalid marginal")
    return 1 - (1 - p * p) ** n


def fixed(q):
    need(type(q) is Q and 0 <= q <= 1, "invalid pair loss")
    return Q(1, 25) + Q(24, 25) * q


def summary(name, n):
    pairs = options(name, n)
    ids = [k for row in pairs for k in row]
    bad = []
    total = 0
    for a, b in combinations(ids, 2):
        row = inspect([a, b], pairs)
        total += 1
        if row["empty_pairs"]:
            bad.append((a, b))
        need((row["conditional_upper"] == "1") == (a[2:] == b[2:]), "mask drift")
    need(bad == pairs and total == comb(2 * n, 2), "critical losses")
    p = Q(1, 20)
    need(fixed(Q(1, 96)) == p, "joint budget")
    risk = any_hole(n, p)
    # Count the valid masks with j losses in a different way.
    valid = [comb(n, j) * 2**j for j in range(n + 1)]
    need(
        sum(valid) == 3**n
        and sum(c * p**j * (1 - p) ** (2 * n - j) for j, c in enumerate(valid))
        == 1 - risk,
        "mask polynomial",
    )
    return {
        "field": "ABSTAIN",
        "actual_observations": 0,
        "pairs": n,
        "two_losses": total,
        "critical": len(bad),
        "minimum_survivors": n,
        "minimum_masks": 2**n,
        "sufficient_masks": 3**n,
        "independent_loss": str(p),
        "fixed_state_upper": str(fixed(p * p)),
        "joint_limit": "1/96",
        "any_hole_probability": str(risk),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=tuple(TAGS))
    parser.add_argument("--missing", nargs="*")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    counts = verified()
    if args.family:
        need(not args.write, "no partial export")
        doc = inspect(args.missing or [], options(args.family, counts[args.family]))
    else:
        need(args.missing is None, "declare simulated family")
        doc = {k: summary(k, n) for k, n in counts.items()}
        dest = check.HERE / "returns.json"
        buf = check.encoded(doc)
        if args.write and not dest.exists():
            with dest.open("xb") as f:
                f.write(buf)
        need(buf == dest.read_bytes(), "different loss audit")
    print(json.dumps(doc, indent=2, sort_keys=True))
