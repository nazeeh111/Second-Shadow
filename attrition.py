"""Post-freeze sensitivity analysis, using simulated sites only.

Verify the optimum against a collection of forced points. Replay every loss
through the actual CSV ingestion path. Never silently assign a standby.
"""

import csv
import json
from tempfile import NamedTemporaryFile

from checker import require, verify
from geometry import base, local
from optimality import objective, regular
from planner import replay, uncovered


def simulated(sites, keep, path):
    with path.open("w", newline="") as stream:
        stream.write((base / "coverage.csv").read_text())
        writer = csv.writer(stream)
        for name in sorted(keep):
            row = sites[name]
            require(row["status"] == "SIMULATED", "recorded site in simulation")
            writer.writerow(
                [
                    name,
                    "null",
                    row["lat_N"],
                    row["lon_E"],
                    0,
                    -137,
                    105,
                    0.025,
                    0.003,
                    12,
                    "yes",
                    "yes",
                    "yes",
                    "yes",
                ]
            )
    r = replay(path)
    require(
        len(r["usable_offsets"]) == len(keep) and r["field"] == "ABSTAIN", "bad replay"
    )
    return r


def run():
    h = json.loads((base / "certificate.json").read_text())["hypothetical"]
    ideal = h["layout"]
    require(len(ideal) == 9 and not uncovered(ideal, 1), "ideal cover")
    lost = {}
    for y in ideal:
        gap = uncovered(set(ideal) - {y}, 1)
        require(gap == [[y - 1, y + 1]], "ideal deletion")
        lost[f"A{y:+d}"] = {"gap_km": gap[0], "conditional_bound": 1}
    require(
        all(
            not uncovered((ideal + ideal)[:i] + (ideal + ideal)[i + 1 :], 1)
            for i in range(18)
        ),
        "duplicate cover",
    )
    with (base / "sites.csv").open() as f:
        sites = {r["ID"]: r for r in csv.DictReader(f)}
    centers = {
        n: local(float(s["lat_N"]), float(s["lon_E"]))[1] for n, s in sites.items()
    }
    targets = [*range(-92, -83), *range(64, 75)]
    anchors = {f"A{y:+d}" for y in targets}
    both = anchors | {f"B{y:+d}" for y in targets}
    for y in targets:
        require(
            {n for n, z in centers.items() if abs(z - y) <= 0.95}
            == {f"A{y:+d}", f"B{y:+d}"},
            "forced node",
        )
    gaps = {}
    with NamedTemporaryFile(dir=base, suffix=".csv") as d:

        def check(team, bound):
            r = simulated(sites, team, base / d.name)
            require(r["conditional_bound"] == bound, "unexpected conditional bound")
            return r["conditional_uncovered"]

        check(anchors, 0.04)
        check(both, 0.04)
        check({f"A{y:+d}" for y in ideal}, 1)
        for n in sorted(anchors):
            mate = "B" + n[1:]
            gap = check(anchors - {n}, 1)
            gaps[n] = {
                "uncovered_km": round(sum(b - a for a, b in gap), 5),
                "conditional_bound": 1,
                "replace_with": mate,
                "restored_bound": 0.04,
            }
            check((anchors - {n}) | {mate}, 0.04)
            check(both - {n, mate}, 1)
        for n in both:
            check(both - {n}, 0.04)
    # The literal half-step variant forces starts one half-pitch apart.
    literal = {}
    for n in [6, 9]:
        arrays = [u for u, _ in regular(h["grid"], n)]
        arrays += [
            l + r
            for l, p in regular(h["grid"], n // 2)
            for r, q in regular(h["grid"], n - n // 2)
            if p == q == 2 * abs(l[0] - r[0])
        ]
        literal[n] = max(objective(u)[1] for u in arrays) / 192
    return dict(
        evidence="SIMULATED ONLY",
        field="ABSTAIN",
        ideal_core_km=1,
        ideal_minimum=9,
        ideal_one_loss_minimum=18,
        ideal_before=0.04,
        ideal_after=lost,
        printed_core_km=0.95,
        printed_minimum=20,
        printed_one_loss_minimum=40,
        printed_before=0.04,
        printed_after=gaps,
        double_team_surviving_single_deletions=40,
        failed_paired_deletions=20,
        literal_half_pitch_or_regular_mean_hit=literal,
    )


if __name__ == "__main__":
    import sys
    from contextlib import redirect_stdout

    with redirect_stdout(sys.stderr):
        verify(base / "certificate.json")
    result = run()
    print(json.dumps(result, indent=2))
