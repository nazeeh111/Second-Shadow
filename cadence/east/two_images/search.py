"""Find two-image affine rules and short upper certificates. See check.py for proof."""

import argparse
import csv
import json
from math import cos, floor, hypot, pi, sin
from pathlib import Path

from ..resolution.solve import cases, fixed

HERE = Path(__file__).resolve().parent
PLAN = "18d86e9f7e201ab8097d88c9bdd22838e87d6922"
EVIDENCE = HERE / "planes.json"
P = 900
Z = 10**12
PARAM = 10**15
BUD = 10**8


def model_data():
    current = cases(fixed(), True)
    return {
        "restricted": [("restricted", 126, 50400, 54000)],
        "expanded": [
            (k, float(r[1] * a), float(p), float(q))
            for k, (r, _, a, p, q) in sorted(current.items())
        ],
    }


def terms(models, q):
    # Equal endpoints need only one supporting plane. The checker retains all labels.
    out = {}
    for i, (name, r, p0, p1) in enumerate(models):
        for j, p in enumerate((p0, p1)):
            w = 2 * pi / p
            a = w * P
            b = w * q
            v = (
                r,
                (cos(a) - cos(b)) * 0.5,
                (cos(a) + cos(b)) * 0.5,
                (sin(b) - sin(a)) * 0.5,
                -(sin(a) + sin(b)) * 0.5,
            )
            out.setdefault(v, 2 * i + j)
    return [(*row, key) for row, key in out.items()]


def plane(rows, W, lam, d):
    """Evaluate the lower envelope, then majorize it by a support of one norm."""
    worst = -1
    for r, h, k, a, b, index in rows:
        x = lam - h - k * d
        y = a + b * d
        n = hypot(x, y)
        if r * n > worst:
            worst = r * n
            which = (x, y, n, r, h, k, a, b, index)
    x, y, n, r, h, k, a, b, index = which
    fx = int(r * ((1 - 2.0e-14) * Z) * (x / n))
    fy = int(r * ((1 - 2.0e-14) * Z) * (y / n))
    u = fx / Z
    v = fy / Z
    cut = W - u, u * k - v * b - 0.25, u * h - v * a
    return W * lam - 0.25 * d - worst, cut, (index, fx, fy)


def clip(poly, p, q, h, label):
    # Each vertex carries the constraint that supplied its incoming edge.
    result = []
    x, y, _ = poly[-1]
    a = p * x + q * y + h
    for X, Y, J in poly:
        b = p * X + q * Y + h
        if (a < 0) != (b < 0):
            ratio = a / (a - b)
            result.append(
                (x + ratio * (X - x), y + ratio * (Y - y), label if a < 0 else J)
            )
        if b >= 0:
            result.append((X, Y, J))
        x, y, a = X, Y, b
    return result


BOX = [(0, 0, -1), (2, 0, -2), (2, 1, -3), (0, 1, -4)]


def replay(sets, threshold):
    poly = BOX
    for i, (p, q, h) in sets.items():
        old = poly
        poly = clip(old, p, q, h - threshold, i)
        if not poly:
            return set([i] + [j for _, _, j in old if j in sets])
    return None


def solve(rows, W):
    """Cut away a corner that cannot improve on the best feasible point."""
    poly = BOX
    sets = {}
    best = -1e12
    for i in range(155):
        lam = sum(x for x, _, _ in poly) / len(poly)
        d = sum(y for _, y, _ in poly) / len(poly)
        v, (p, q, h), label = plane(rows, W, lam, d)
        if v > best:
            best = v
            candidate = (round(lam * PARAM), round(d * PARAM))
        sets[label] = (p, q, h)
        # Each older cut remains safe at any increase of the current lower bound.
        poly = clip(poly, p, q, h - best - 3.0e-10, label)
        if not poly:
            break
    else:
        raise ValueError(("convergence", poly, best))
    low = floor((best - 1e-10) * BUD)
    high = low + 2
    ids = replay(sets, (high - 0.01) / BUD)
    if not ids:
        raise ValueError("candidate support planes did not resolve the upper bound")
    small = {i: c for i, c in sets.items() if i in ids}
    for key in list(small):
        if replay({i: c for i, c in small.items() if i != key}, (high - 0.01) / BUD):
            del small[key]
    if not (1 <= len(small) <= 3 and replay(small, (high - 0.01) / BUD)):
        raise ValueError("no small upper certificate")
    return (low, *candidate, list(small)), len(sets)


def coefficients(q, rule):
    if rule == "velocity":
        return ((q - P) / (q + P),) * 2
    angle = 2 * pi / (14.5 * 3600)
    x = sin(q * angle)
    y = sin(P * angle)
    return sin((q - P) * angle) / (x + y), (x - y) / (x + y)


def evaluate(rows, width, lam, d):
    return (
        width * lam
        - d / 4
        - max(r * hypot(lam - h - k * d, a + b * d) for r, h, k, a, b, _ in rows)
    )


def build():
    doc = {
        "plan": PLAN,
        "coordinate_scale": PARAM,
        "normal_scale": Z,
        "budget_scale": BUD,
        "profiles": {},
    }
    for name, models in model_data().items():
        for width in (3, 4):
            profile = name + str(width)
            all_rows = []
            for q in range(1800, 10801, 60):
                rows = terms(models, q)
                (low, lam, d, planes), _ = solve(rows, width)
                # Do not certify with floating point. Store a lower proposal,
                # the affine rule and a small list of candidate separating planes.
                all_rows.append([q, low, lam, d, planes])
            doc["profiles"][profile] = all_rows
            winner = max(all_rows, key=lambda r: r[1])
            print(
                profile,
                winner[0],
                "s, proposed headroom",
                winner[1] / BUD,
                "km",
                flush=True,
            )
    return doc


def compare(proposal, reference, table):
    if (
        proposal.keys() != reference.keys()
        or proposal["plan"] != PLAN
        or reference["plan"] != PLAN
    ):
        raise ValueError("plan or schema changed")
    for name, models in model_data().items():
        for width in (3, 4):
            key = name + str(width)
            for expected, prior, trial, bounds in zip(
                range(1800, 10801, 60),
                reference["profiles"][key],
                proposal["profiles"][key],
                table[key],
                strict=True,
            ):
                rows = terms(models, expected)
                if (
                    prior[0] != trial[0]
                    or prior[0] != expected
                    or bounds[0] != expected
                ):
                    raise ValueError("epoch order")
                for result in (trial, prior):
                    _, low, x, d, _ = result
                    value = evaluate(rows, width, x / PARAM, d / PARAM)
                    if (
                        abs(low - prior[1]) > 1
                        or not prior[1] - 0.001 <= value * BUD <= prior[1] + 2.001
                    ):
                        raise ValueError("fresh optimum outside enclosure")
                for rule, (lo, hi) in zip(
                    ("velocity", "fixed"), (bounds[1:3], bounds[3:]), strict=True
                ):
                    value = evaluate(rows, width, *coefficients(expected, rule))
                    if not lo - 0.001 <= value * BUD <= hi + 0.001:
                        raise ValueError("different comparator " + rule)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--record", action="store_true", help="write the first proposal only"
    )
    args = cli.parse_args()
    result = build()
    if args.record:
        with EVIDENCE.open("x", encoding="utf-8") as f:
            f.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
        print("Unchecked. Run the independent verifier before use.")
        return

    table = {key: [] for key in result["profiles"]}
    with (HERE / "menu.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            table[row["panel"] + row["width_km"]].append(
                [
                    int(row[k])
                    for k in (
                        "earlier_lead_s",
                        "velocity_lo",
                        "velocity_hi",
                        "fixed_lo",
                        "fixed_hi",
                    )
                ]
            )
    compare(result, json.loads(EVIDENCE.read_bytes()), table)
    print(
        "Fresh search and both fixed comparators agree. For rigorous bounds use check.py. ABSTAIN."
    )


if __name__ == "__main__":
    main()
