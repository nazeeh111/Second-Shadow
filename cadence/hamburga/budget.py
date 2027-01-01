"""Compute the strict time or direction budget for two circular-orbit windows."""

import argparse
import json
from fractions import Fraction as F
from math import ceil, floor
from pathlib import Path

from . import screen as s


def budget(gap, periods, smin, kmax, cap, half):
    """All durations in seconds. cap includes both epochs' direction errors."""
    gap, cap, half, smin, kmax = map(F, (gap, cap, half, smin, kmax))
    short, long = map(F, periods)
    s.need(
        gap > 0 and 0 < short <= long and 0 <= cap <= 90 and half >= 0,
        "bad time or angle",
    )
    beta = s.shape(smin, kmax)[1]
    theta, where = s.closest(gap, (short, long), half)
    # The intervals touch a multiple of 180 degrees at equality.
    n = floor(2 * gap / long)

    def limit(b):
        w = cap + 2 * b
        return (
            min(
                gap - long * (180 * n + w) / 360,
                short * (180 * (n + 1) - w) / 360 - gap,
            )
            / 2
        )

    low, high = limit(beta[1]), limit(beta[0])
    whole = max(-1, ceil(low) - 1)
    s.need(whole >= 0 or low <= 0, "negative duration")
    if whole >= 0:
        s.need(
            s.closest(gap, (short, long), whole)[0] > cap + 2 * beta[1],
            "time certificate",
        )
    if whole >= 0 and ceil(high) - 1 == whole:
        s.need(
            s.closest(gap, (short, long), whole + 1)[0] <= cap + 2 * beta[0],
            "next second",
        )
    passes = theta > cap + 2 * beta[1]
    s.need(passes == (half < low), "interval mismatch")
    return {
        "half_window_s": str(half),
        "total_ray_cap_deg": str(cap),
        "strict_angular_limit_deg_in_1e-8": s.display(
            (theta - 2 * beta[1], theta - 2 * beta[0])
        ),
        "worst_alignment": where,
        "whole_seconds_certified": whole if whole >= 0 else None,
        "next_second_ruled_out": whole + 1 >= high,
        "geometry": "ONE WHOLE WINDOW CLEAR" if passes else "UNRESOLVED",
        "deployment": "ABSTAIN",
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pair", default="AB")
    cli.add_argument(
        "--cap", type=F, default=5, help="total bound between rays in degrees"
    )
    cli.add_argument("--half", type=F, default=240)
    cli.add_argument(
        "--custom",
        type=F,
        nargs=5,
        metavar=("GAP", "PERIOD_MIN", "PERIOD_MAX", "S_MIN", "K_MAX"),
    )
    opt = cli.parse_args()
    if opt.custom:
        gap, low, high, a, k = opt.custom
    else:
        doc = json.loads((Path(__file__).with_name("screen.json")).read_bytes())
        report = s.target_result(doc["hypotheses"])
        s.need(opt.pair in report["pair"], "choose an ordered pair from A through E")
        gap = report["pair"][opt.pair]["gap_seconds"]
        low, high = s.period_intervals(doc["hypotheses"]["signal"])["wide"]
        _, _, a, k, _ = max(
            s.cases(doc["hypotheses"]).values(), key=lambda x: (1 + x[3]) / x[2]
        )
    print(json.dumps(budget(gap, (low, high), a, k, opt.cap, opt.half), indent=2))


if __name__ == "__main__":
    main()
