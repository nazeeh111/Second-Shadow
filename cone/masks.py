"""Classify arbitrary simulated losses and prove the cheapest pre-event repair."""

import argparse
import json
from collections import Counter, deque
from fractions import Fraction as Q
from functools import cache
from hashlib import sha256
from itertools import combinations
from math import comb

from .check import HERE, need

N = 114
PRICE = Q(1, 25)
LIM = Q(1, 20)
P = Q(1, 20)
PIN = "b3c9fb0036de06470b0345ecea55953c3d68e2eba6fbb3de80d7c5b2c632f4a7"


def confirm():
    raw = (HERE / "mixed.json").read_bytes()
    d = json.loads(raw)
    need(
        sha256(raw).hexdigest() == PIN
        and d["field"] == "ABSTAIN"
        and d["actual_observations"] == 0
        and d["critical_pairs"] == 3 * N - 2
        and all(item["certified"] == 2 * (N - 1) for item in d["outcomes"].values()),
        "unverified geometric predicate",
    )


@cache
def cams(n):
    return [f"C{m}{i:03d}" for m in "AB" for i in range(1, n + 1)]


@cache
def conflicts(n):
    return [
        (f"CA{i:03d}", f"CB{j:03d}")
        for i in range(1, n + 1)
        for j in range(max(1, i - 1), min(n, i + 1) + 1)
    ]


def repair(edges):
    """One missing endpoint per uncovered edge. Return a matching lower bound."""
    graph = {}
    for a, b in edges:
        graph.setdefault(a, []).append(b)
    mate = {}

    def augment(x, seen):
        for y in graph[x]:
            if y in seen:
                continue
            seen.add(y)
            if y not in mate or augment(mate[y], seen):
                mate[y] = x
                return True
        return False

    for a in graph:
        augment(a, set())
    left = set(graph) - set(mate.values())
    right = set()
    stack = deque(sorted(left))
    while stack:
        a = stack.popleft()
        for b in graph[a]:
            if mate.get(b) == a or b in right:
                continue
            right.add(b)
            if b in mate and mate[b] not in left:
                left.add(mate[b])
                stack.append(mate[b])
    additions = sorted((set(graph) - left) | right)
    disjoint = sorted([a, b] for b, a in mate.items())
    check_repair(edges, additions, disjoint)
    return additions, disjoint


def check_repair(edges, additions, disjoint):
    """Check a feasible cover and disjoint uncovered pairs of identical size."""
    paid = set(additions)
    graph = set(edges)
    need(
        len(paid) == len(additions) == len(disjoint)
        and all(x in paid or y in paid for x, y in graph)
        and all((x, y) in graph for x, y in disjoint)
        and len({s for x, y in disjoint for s in (x, y)}) == 2 * len(paid),
        "non-optimal repair",
    )


def inspect(unavailable, n=N):
    missed = set(unavailable)
    need(
        len(missed) == len(unavailable) and missed <= set(cams(n)),
        "invalid or duplicate simulated ID",
    )
    uncovered = [(x, y) for x, y in conflicts(n) if x in missed and y in missed]
    add, dual = repair(uncovered)
    return {
        "actual_observations": 0,
        "field": "ABSTAIN",
        "simulated_recordings": 2 * n - len(missed),
        "uncovered_pairs": uncovered,
        "conditional_upper": "1" if uncovered else str(PRICE),
        "simulated_pre_event_repair": add,
        "disjoint_lower_bound": dual,
    }


def polynomial(n):
    """Count sufficient masks by number of losses. A/B refers to the *lost* camera."""
    dp = {("", 0): 1}
    for _ in range(n):
        new = Counter()
        for (prev, d), count in dp.items():
            for miss in ("", "A", "B"):
                if prev and miss and prev != miss:
                    continue
                new[miss, d + bool(miss)] += count
        dp = new
    return [sum(dp[s, k] for s in ("", "A", "B")) for k in range(n + 1)]


def incomplete(coeff, p):
    need(isinstance(p, Q) and 0 <= p <= 1, "invalid marginal")
    n = len(coeff) - 1
    return 1 - sum(v * p**j * (1 - p) ** (2 * n - j) for j, v in enumerate(coeff))


def forecast(max_joint):
    need(isinstance(max_joint, Q) and 0 <= max_joint <= 1, "invalid joint rate")
    return PRICE + (1 - PRICE) * max_joint


def totals(n=N):
    ids = cams(n)
    coeff = polynomial(n)
    failed = 0
    for x, y in combinations(ids, 2):
        # An independent calculation from the ordinal positions and row letters.
        fail = x[1] != y[1] and abs(int(x[2:]) - int(y[2:])) <= 1
        need(
            (inspect([x, y], n)["conditional_upper"] == "1") == fail,
            "pair classification",
        )
        failed += int(fail)
    need(failed == 3 * n - 2 and coeff[2] == comb(2 * n, 2) - failed, "two losses")
    swaps = []
    for j in range(n):
        lost = ids[n : n + j] + ids[n + j + 1 :] + [ids[j]]
        swaps.append(inspect(lost, n)["conditional_upper"])
    need(set(swaps) == {"1"} and coeff[-1] == 2, "substitutes")
    p = incomplete(coeff, P)
    return {
        "observations": 0,
        "field": "ABSTAIN",
        "geometry_sha256": PIN,
        "sufficient_by_losses": coeff,
        "complete": sum(coeff),
        "all": 4**n,
        "one_loss_sufficient": coeff[1],
        "two_losses_tested": comb(2 * n, 2),
        "two_losses_insufficient": failed,
        "two_losses_sufficient": coeff[2],
        "single_substitutions_insufficient": len(swaps),
        "maximum_joint": str((LIM - PRICE) / (1 - PRICE)),
        "independent": {
            "loss_per_camera": str(P),
            "fixed_state_miss": str(forecast(P * P)),
            "any_state_uncovered": str(p),
            "any_state_uncovered_floor_ppm": int(p * 10**6),
        },
        "dependent_neighbor": {
            "loss_per_camera": str(P),
            "same_slot_joint": str(P * P),
            "neighbor_joint": str(P),
            "fixed_state_miss": str(forecast(P)),
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--missing", nargs="*")
    args = cli.parse_args()
    confirm()
    if args.missing is not None:
        print(json.dumps(inspect(args.missing), indent=2))
    else:
        d = totals()
        raw = (json.dumps(d, sort_keys=True, indent=2) + "\n").encode()
        out = HERE / "masks.json"
        if args.write and not out.exists():
            with out.open("xb") as f:
                f.write(raw)
        need(out.read_bytes() == raw, "wrong exact counts")
        print(
            d["complete"],
            "of",
            d["all"],
            "sufficient",
            d["independent"]["any_state_uncovered_floor_ppm"],
            "ppm uncovered, ABSTAIN",
        )
