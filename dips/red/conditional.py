"""Exploratory window-specific sensitivity after unblinding the five CTIO masks."""

import argparse
import json
from math import comb
from check import ROOT, pin, verify

RESULT = "4c8e68ad57b6929af7e9b31a20ee7244ae678da9b9b37f0dec38a7fc5941058d"


def upper_tail(limit, n, k):
    """Compare P[X>=k] with 1/400, using exact integers at a ppm grid point."""
    scale = 10**6
    a, b = limit, scale - limit
    return (
        400 * sum(comb(n, i) * a**i * b ** (n - i) for i in range(k, n + 1)) <= scale**n
    )


def floor(n, k):
    if not 0 <= k <= n or not n:
        raise ValueError("empty or impossible cell")
    if k == 0:
        return 0
    lo, hi = 0, 1_000_000
    while hi - lo > 1:
        m = (hi + lo) // 2
        if upper_tail(m, n, k):
            lo = m
        else:
            hi = m
    return lo


def table():
    path = ROOT / "result.json"
    if pin(path) != RESULT:
        raise ValueError("wrong injection masks")
    data = json.loads(path.read_bytes())
    verify(data)
    rows = []
    for c in data["cells"]:
        for i, k, n in c["by_window"]:
            rows.append(
                dict(
                    window=i,
                    control_trigger=i in data["alarms"],
                    fraction=c["fraction"],
                    hits=k,
                    draws=n,
                    lower_ppm=floor(n, k),
                    upper_ppm=1_000_000 - floor(n, n - k),
                )
            )
    if len(rows) != 10:
        raise ValueError("changed population")
    return dict(
        description="Exploratory conditional on placement counts within five disclosed blocks",
        tails=20,
        simultaneous_confidence=0.95,
        masks_sha256=RESULT,
        field_credit=False,
        blocks=rows,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    v = table()
    raw = (json.dumps(v, sort_keys=True, indent=2) + "\n").encode()
    file = ROOT / "conditional.json"
    if cli.parse_args().write:
        with file.open("xb") as fp:
            fp.write(raw)
    if raw != file.read_bytes():
        raise ValueError("different block limits")
    for r in v["blocks"]:
        print(
            r["window"],
            r["fraction"],
            r["hits"],
            r["draws"],
            r["lower_ppm"],
            r["upper_ppm"],
        )
