"""Independent literal search on simulated rosters. Run this file from any directory."""

import argparse
import hashlib
import json
import random
import subprocess
from collections import Counter
from fractions import Fraction as Q
from functools import cache
from itertools import combinations
from pathlib import Path

import check

HERE = Path(__file__).resolve().parent
PLAN = "f31f445b143928c24ff5caa07c4d0aee60c4df293e492171543435f388427e76"
M = 1_000_000


def number(x):
    return ("-" if x < 0 else "") + "0." + str(abs(x)).zfill(6)


def cases():
    source = (HERE / "plan.md").read_bytes()
    if hashlib.sha256(source).hexdigest() != PLAN:
        raise ValueError("wrong plan")
    rng = random.Random(int(PLAN, 16))
    for k in range(192):
        n = 2 + k % 6
        names = [f"T{x}" for x in range(n)]
        targets = [
            (
                f"B{j}",
                rng.randint(-10, -2),
                rng.randint(1, 11),
                rng.choice([0, 0, 1000, 20000]),
            )
            for j in range(1 + (k // 5) % 3)
        ]
        if k % 10 == 0:
            name, l, _, c = targets[-1]
            targets[-1] = name, l, l, c
        if k % 31 == 0:
            name, l, h, _ = targets[0]
            targets[0] = name, l, h, 50001
        states = {}
        coords = []
        for i, name in enumerate(names):
            group = rng.choice(["R", "S", ""]) if k % 4 else ""
            kind = rng.choice(["free"] * 6 + ["lost", "fixed", "spare"])
            states[name] = (kind, group, rng.randint(0, 12))
            start = len(coords)
            for j, (b, lo, hi, _) in enumerate(targets):
                if j and rng.randrange(3) == 0:
                    continue
                for _ in range(1 + rng.randrange(2)):
                    cut = rng.randint(lo, hi)
                    left, right = rng.choice(
                        [(lo, cut), (cut, hi), (lo, hi), (lo - 1, hi + 1), (cut, cut)]
                    )
                    if i < 2 and k % 8 in [3, 5]:
                        left, right = lo, hi
                    m = rng.choice(
                        [1000, 5000, 10000, 30612, 30613, 40000, 50000, 50001, 90000]
                    )
                    coords.append((name, b, left, right, m))
            if len(coords) == start:
                raise ValueError("empty station")
        loss = ["one", "group", "none", "one", "group"][k % 5]
        spares = rng.randrange(4)
        warning = rng.randrange(14)
        usable = (
            [name for name in names if states[name][0] != "lost" and rng.randrange(2)]
            if k % 3
            else None
        )
        text = "site,band,left_km,right_km,miss_ppm,ready_s,group,state\n"
        for b, a, z, common in targets:
            text += f"*,{b},{number(a)},{number(z)},{common},,,target\n"
        for name, b, l, h, m in coords:
            kind, g, t = states[name]
            text += f"{name},{b},{number(l)},{number(h)},{m},{t},{g},{kind}\n"
        query = {
            "text": text,
            "loss": loss,
            "spares": spares,
            "warning": warning,
            "usable": usable,
        }
        yield query, targets, states, coords


def literal(q, targets, states, coords):
    # Probe every point on the half-mm lattice of each tiny test. This
    # includes every integer endpoint and the interior of every mm cell.
    domains = {
        (b, x): Q(u, M) for b, a, z, u in targets for x in range(a * 2, 2 * z + 1)
    }
    prices = {}
    for site in states:
        costs = []
        for (key, x), shared in domains.items():
            m = min(
                (
                    u
                    for name, b, left, right, u in coords
                    if site == name and b == key and left * 2 <= x <= right * 2
                ),
                default=M,
            )
            costs.append(shared + (1 - shared) * Q(m, M))
        prices[site] = costs

    @cache
    def worst(active):
        if not active:
            return Q(1)
        return max(min(prices[i][j] for i in active) for j in range(len(domains)))

    def clear(active):
        return worst(frozenset(active)) <= Q(1, 20)

    ready = {i for i, (kind, _, _) in states.items() if kind == "free"}
    fixed = {i for i, (kind, _, _) in states.items() if kind == "fixed"}
    losses = []
    if q["loss"] != "none":
        losses.extend([{i} for i in states if states[i][0] != "lost"])
    if q["loss"] == "group":
        for group in ("R", "S"):
            losses.append({i for i in states if states[i][1] == group})

    def need(a, r):
        possible = {i for i in states if states[i][0] in ("free", "spare")} - a
        notice = 0
        for fault in losses:
            choices = []
            for k in range(r + 1):
                for extra in combinations(sorted(possible - fault), k):
                    if clear((a - fault) | set(extra)):
                        choices.append(max([0] + [states[i][2] for i in extra]))
            if not choices:
                return None
            notice = max(notice, min(choices))
        return notice

    curve = []
    feasible = []
    for k in range(q["spares"] + 1):
        valid = []
        for n in range(len(ready) + 1):
            for extra in combinations(sorted(ready), n):
                layout = fixed | set(extra)
                if clear(layout):
                    w = need(layout, k)
                    if w is not None and w <= q["warning"]:
                        valid.append(w)
            if valid:
                feasible.append((n + len(fixed) + k, k, min(valid)))
                curve.append([n + len(fixed), len(valid)])
                break
        if not valid:
            curve.append(None)
    score = None
    if q["usable"] is not None:
        v = M * worst(frozenset(q["usable"]))
        score = -(-v.numerator // v.denominator)
    return (curve, min(feasible) if feasible else None, score), min(
        ((x, z, y) for x, y, z in feasible), default=None
    )


def run(queries):
    data = "".join(json.dumps(q) + "\n" for q in queries)
    x = subprocess.run(
        ["node", str(HERE / "batch.cjs")],
        input=data,
        text=True,
        capture_output=True,
        check=True,
        timeout=240,
    )
    results = [
        json.loads(line, object_pairs_hook=check.pairs)
        for line in x.stdout.splitlines()
    ]
    if len(results) != len(queries) or x.stderr:
        raise ValueError("batch read")
    return results


def evaluate():
    examples = list(cases())
    claims = run([q for q, *_ in examples])
    results = []
    tally = Counter()
    for i, (raw, doc) in enumerate(zip(examples, claims, strict=True)):
        q = raw[0]
        try:
            check.verify(**q, claim=doc)
            a, fleet = literal(*raw)
            option = doc.get("flexible")
            if fleet != (
                (option["total"], option["notice"], option["reserves"])
                if option
                else None
            ):
                raise ValueError("fleet warning")
            b = doc.get("best")
            observed = (
                [
                    None if x is None else [x["active"], x["count"]]
                    for x in doc.get("frontier", [None] * (q["spares"] + 1))
                ],
                (b["total"], b["reserves"], b["notice"]) if b else None,
                doc["received"]["upper_ppm"] if doc["received"] else None,
            )
            if a != observed:
                raise ValueError((a, observed))
        except Exception as e:
            print("Failed simulated roster index", i)
            print(q)
            raise ValueError("unfamiliar roster") from e
        tally[doc["status"]] += 1
        tally[q["loss"]] += 1
        tally["returned"] += int(q["usable"] is not None)
        tally["positive_notice"] += int(bool(b and b["notice"] > 0))
        # Preserve the original 192-case result exactly. The separate fleet-level
        # check above was added after the original experiment and is exploratory.
        original = {**doc, "format": "ss-relief-1"}
        original.pop("flexible", None)
        results.append(
            [i, q, a, hashlib.sha256(check.dump(original).encode()).hexdigest()]
        )
    record = {
        "plan": PLAN,
        "artificial": True,
        "n": len(results),
        "discrepancies": 0,
        "cases_and_solutions": hashlib.sha256(check.dump(results).encode()).hexdigest(),
        "counts": dict(tally),
    }
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", action="store_true")
    args = parser.parse_args()
    raw = evaluate()
    dest = HERE / "generated.json"
    if args.first:
        with dest.open("xb") as f:
            f.write(raw)
    if dest.read_bytes() != raw:
        raise ValueError("different results")
    print(raw.decode(), end="")
