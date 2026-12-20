"""Data-only census and tail verification. No detector or scorer imports."""

import argparse
import base64
import json
import math
import random
from bisect import bisect_right
from collections import Counter
from functools import cache
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = 1_000_000
N = 1_024
LO, HI = 3 * F, 238 * F
FULL = HI - LO
ALPHA_DEN = 20 * 46 * 3 * 3 * 3
RULES = ("local", "one", "two")
BRIGHT = ("1", "2", "4")
ORIGINAL = "ddc88a8021eac544f6d45284a50e57c5694c5e27c41de027b0ec67353964010e"
SOURCE = "8284e24e458a91aedbaef41c856cac30d45efa2e957aebc18679740843fd22d1"
CHOOSE = [math.comb(N, i) for i in range(N + 1)]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def packed(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode("ascii")


def digest(b):
    return sha256(b).hexdigest()


@cache
def tail(p, k):
    """Numerator of P_p(X>=k) at probability p/10^6 by direct polynomial evaluation."""
    require(type(p) is type(k) is int and 0 <= p <= F and 0 <= k <= N, "tail arguments")
    if k == 0:
        return F**N
    # Choose the shorter polynomial. No geometric tail truncation and no
    # binomial mass recursion from the main scoring procedure.
    complement = k <= N // 2
    x = p if not complement else F - p
    start = k if not complement else N + 1 - k
    y = F - x
    value = CHOOSE[start]
    power = 1
    for c in CHOOSE[start + 1 :]:
        power *= x
        value = value * y + c * power
    num = value * x**start
    return F**N - num if complement else num


def endpoint(k, value):
    require(type(value) is int and 0 <= value < F, "probability")
    if not k:
        require(value == 0, "positive lower limit on zero matches")
        return
    require(
        tail(value, k) * ALPHA_DEN <= F**N < tail(value + 1, k) * ALPHA_DEN,
        "incorrect simultaneous binomial limit",
    )


def labels(code):
    require(0 <= code <= 161, "invalid trial")
    near = code // 81
    zone = code // 27 % 3
    cases = [code // s % 3 for s in (1, 3, 9)]
    require(
        cases[1] <= cases[2] and (cases[1] == 0) == (cases[2] == 0),
        "peak inconsistency",
    )
    return near, zone, cases


def gaps(ranges):
    """Return intervals missing from the union, with endpoint flags."""
    q = LO
    parts = []
    for i, (a, b) in enumerate(ranges):
        require(
            type(a) is type(b) is int and LO <= a <= b <= HI and (not i or q < a),
            "component order",
        )
        if q < a:
            parts.append([q, a, i == 0, False])
        q = b
    if q < HI:
        parts.append([q, HI, not ranges, True])
    return parts


def size(ranges):
    missing = gaps(ranges)
    return FULL - sum(b - a for a, b, *_ in missing)


def contains(ranges, left, right):
    i = bisect_right(ranges, left, key=lambda item: item[0])
    return bool(i and ranges[i - 1][1] >= right)


def check_sets(block):
    control, levels = block["sets_us"]
    require(
        digest(packed([control, levels])) == block["zones_sha256"], "altered intervals"
    )
    count, parts, length = block["local"]
    require(
        0 <= parts == len(control) <= count
        and size(control) == length <= count * 200000,
        "control measure",
    )
    top = bottom = [[LO, HI]]
    require(len(levels) == 3, "light assignment")
    for (low, up), row in zip(levels, block["coverage"], strict=True):
        require(
            [[len(p), size(p)] for p in (low, up)] == row, "changed localization extent"
        )
        for a, b in low:
            require(contains(up, a, b) and contains(bottom, a, b), "lower containment")
        for a, b in up:
            require(contains(top, a, b), "upper containment")
        bottom, top = low, up
    for a, b in control:
        require(contains(bottom, a, b), "blank missing from guarantee")


def schedule(key, ids):
    """A fixed rejection sampler for CPython's seeded integer draws."""
    rng = random.Random(
        int.from_bytes(
            sha256(("ss-241-center-v1|" + key).encode("ascii")).digest(), "big"
        )
    )

    def draw(n):
        v = n
        while v >= n:
            v = rng.getrandbits(n.bit_length())
        return v

    tasks = [[b, None, 0, None, None, None] for b in ids]
    for i in range(N):
        b = ids[draw(len(ids))]
        t = LO + draw(FULL)
        port = ("linux", "macos")[draw(2)]
        shift = (2 * draw(2) - 1) * 5000
        for den in (1, 2, 4):
            tasks.append([b, i, den, t, port, shift])
    order = list(range(len(tasks)))
    for n in range(len(tasks), 1, -1):
        at = draw(n)
        order[at], order[n - 1] = order[n - 1], order[at]
    return tasks, order


def inspect(key, source, cells, record):
    ids = sorted(int(x) for x in source["controls"])
    require(
        ids == [r[0] for r in cells["eligible"] if r[4] == "fast"]
        and ids
        and record["n_blocks"] == len(ids),
        "selection changed",
    )
    tasks, order = schedule(key, ids)
    require(
        digest(packed([tasks, order])) == source["manifest_sha256"], "wrong placements"
    )
    evidence = base64.b64decode(source["trial_bytes"], validate=True)
    require(
        len(evidence) == 3 * N
        and digest(evidence) == source["trials_sha256"]
        and source["independent_scans"] == len(ids) + 12
        and source["draws"] == N,
        "missing trials",
    )
    blank = Counter()
    info = source["controls"]
    local_count = extent = 0
    for row in info.values():
        check_sets(row)
        local_count += row["local"][0]
        extent += row["local"][2]
        blank["local"] += int(row["local"][0] > 0)
        blank["one"] += int(row["twice_peak_us"][0] >= 0)
        blank["two"] += int(max(row["twice_peak_us"]) >= 0)
    require(
        record["local_tags"] == local_count
        and record["blank_match_us"] == extent
        and record["blank_alarms"] == dict(blank),
        "blank alarms",
    )
    passes = local_count == 0
    answer = {}
    silent_failures = []
    for j, frac in enumerate(BRIGHT):
        policy = [Counter() for _ in RULES]
        n_ok = n_impossible = local_only = two_only = 0
        for at in range(j, len(evidence), 3):
            block, idx, den, tc, port, shift = tasks[len(ids) + at]
            require((idx, den) == (at // 3, int(frac)), "wrong trial order")
            control = info[str(block)]
            signal, cert = control["sets_us"]
            near, zone, result = labels(evidence[at])
            low, high = cert[j]
            require(
                near == contains(signal, tc, tc)
                and zone == int(contains(low, tc, tc)) + int(contains(high, tc, tc)),
                "registration mismatch",
            )
            require(
                not (zone == 2 and result[0] != 2)
                and not (zone == 0 and result[0] == 2),
                "timing contradiction",
            )
            if j:
                compare = labels(evidence[at - 1])
                require(
                    compare[0] == near
                    and zone <= compare[1]
                    and (result[0] != 2 or compare[2][0] == 2),
                    "nonnested challenge",
                )
            n_ok += zone == 2
            n_impossible += zone == 0
            a, b = control["twice_peak_us"]

            def counterfactual(z, t=tc):
                return z >= 0 and abs(z - 2 * t) <= 200000

            for seq, outcome, on_blank in zip(
                policy,
                result,
                (near, counterfactual(a), counterfactual(a) or counterfactual(b)),
                strict=True,
            ):
                seq[outcome] += 1
                seq["away"] += outcome == 2 and not on_blank
            local_only += result[0] == 2 and result[2] != 2
            two_only += result[0] != 2 and result[2] == 2
            if frac != "4" and result[0] == 0:
                silent_failures.append(
                    {
                        "block": block,
                        "fraction_denominator": den,
                        "trial": idx,
                        "center_us": tc,
                        "profile": port,
                        "timing_us": shift,
                        "zone": zone,
                    }
                )
        proved = possible = 0
        voids = []
        for ix, row in info.items():
            low, high = row["sets_us"][1][j]
            proved += size(low)
            possible += size(high)
            voids.extend((b - a, int(ix), a, b, x, y) for a, b, x, y in gaps(low))
        expected = {
            "lower_us": proved,
            "upper_us": possible,
            "guaranteed_draws": n_ok,
            "impossible_draws": n_impossible,
            "all_centers": not voids,
            "local_only": local_only,
            "two_only": two_only,
        }
        if j < 2:
            passes = passes and not voids
        orig = record["cells"][frac]
        require(
            {k: v for k, v in orig.items() if k != "tests"} == expected,
            "coverage summary",
        )
        values = {}
        for rule, counts in zip(RULES, policy, strict=True):
            shown = orig["tests"][rule]
            row = {
                "matched": counts[2],
                "away_from_control": counts["away"],
                "silent": counts[0],
                "misplaced": counts[1],
                "wrong_or_absent": N - counts[2],
                "n": N,
            }
            require(
                all(shown[k] == v for k, v in row.items())
                and sum(counts[i] for i in range(3)) == N,
                "changed outcomes",
            )
            endpoint(row["matched"], shown["match_lower_ppm"])
            endpoint(row["away_from_control"], shown["away_lower_ppm"])
            endpoint(N - row["silent"], F - shown["silent_upper_ppm"])
            values[rule] = row
        answer[frac] = {
            **expected,
            "tests": values,
            "longest_gap": list(max(voids)) if voids else None,
        }
    require(passes is record["passes"], "different recording decision")
    return {
        "blocks": len(ids),
        "passes": passes,
        "alarms": dict(blank),
        "arm": answer,
        "silent_cases": silent_failures,
    }


def aggregate(table):
    total = {
        "files": len(table),
        "windows": sum(k["blocks"] for k in table.values()),
        "passed": sorted(k for k, v in table.items() if v["passes"]),
        "blank_alarms": dict(
            sum((Counter(v["alarms"]) for v in table.values()), Counter())
        ),
        "cells": {},
    }
    for f in BRIGHT:
        group = [v["arm"][f] for v in table.values()]
        sums = {
            field: sum(row[field] for row in group)
            for field in (
                "lower_us",
                "upper_us",
                "guaranteed_draws",
                "impossible_draws",
                "local_only",
                "two_only",
            )
        }
        sums["all_center_files"] = sum(row["all_centers"] for row in group)
        sums["tests"] = {
            rule: {
                col: sum(row["tests"][rule][col] for row in group)
                for col in group[0]["tests"][rule]
            }
            for rule in RULES
        }
        total["cells"][f] = sums
    return total


def check_totals(report, rows, masks, old):
    for arm in ("all", "primary", "repeat"):

        def chosen(key, scope=arm):
            return scope == "all" or (key.split("_")[0] in old) == (scope == "repeat")

        selected = {k: v for k, v in rows.items() if chosen(k)}
        truth = aggregate(selected)
        ref = report["summary"][arm]
        successful = truth["passed"]
        require(
            truth["cells"] == ref["cells"]
            and truth["blank_alarms"] == ref["alarms_on_blank"]
            and ref["files"] == truth["files"]
            and ref["withheld"] == 0
            and ref["eligible_blocks"] == ref["complete_blocks"] == truth["windows"]
            and ref["blank_veto_files"]
            == sum(v["alarms"]["local"] > 0 for v in selected.values())
            and successful == sorted(ref["successes"])
            and sorted({k.split("_", 1)[0] for k in successful}) == ref["success_ids"]
            and sorted({k.split("_", 1)[0] for k in selected}) == ref["event_ids"]
            and sorted({"_".join(k.split("_")[:3]) for k in successful})
            == ref["success_observations"],
            "wrong global totals",
        )
        status = {
            k: ("passed" if rows[k]["passes"] else "failed")
            if k in rows
            else "not_fast"
            for k in masks
            if chosen(k)
        }

        def count(states):
            return {
                "scheduled": len(states),
                "fast": len(states) - states.count("not_fast"),
                "passed": states.count("passed"),
                "failed": states.count("failed"),
                "not_fast": states.count("not_fast"),
                "withheld": 0,
            }

        require(ref["outcomes"]["files"] == count(list(status.values())), "file totals")
        for unit, split in (("identifiers", 1), ("observations", 3)):
            by = {}
            for name, value in status.items():
                by.setdefault("_".join(name.split("_")[:split]), {})[name] = value
            states = []
            grid = ref["outcomes"][unit]
            require(set(grid["detail"]) == set(by), "unexpected identifiers")
            for key, parts in by.items():
                st = (
                    "passed"
                    if "passed" in parts.values()
                    else "failed"
                    if "failed" in parts.values()
                    else "not_fast"
                )
                states.append(st)
                require(
                    grid["detail"][key]
                    == {
                        "files": parts,
                        "counts": count(list(parts.values())),
                        "status": st,
                    },
                    "wrong mixed observation",
                )
            require(grid["counts"] == count(states), "wrong grouped counts")
    require(
        report["summary"]["primary_forecast"]
        == (
            "met"
            if any(v["passes"] for k, v in rows.items() if k.split("_")[0] not in old)
            else "failed"
        ),
        "changed prediction",
    )


def audit():
    raw = (HERE / "decisions.json").read_bytes()
    doc = json.loads(raw)
    require(
        digest(raw) == ORIGINAL
        and doc["binding"] == SOURCE == digest((HERE / "binding.json").read_bytes())
        and doc["target_exclusions"] == 0
        and doc["measured_field_false_exclusion_rate"] is None
        and doc["target_decision"] == "ABSTAIN"
        and doc["family_cells"] * 20 == ALPHA_DEN
        and doc["draws_per_file_and_fraction"] == N
        and doc["threshold_pct"] == 18,
        "damaged disclosure",
    )
    frame = json.loads((HERE / "frame.json").read_bytes())
    book = (HERE / "disclosure.json").read_bytes()
    require(digest(book) == doc["disclosure_sha256"], "different trial book")
    records = {}
    masks = {}
    for g in "abcd":
        parts = json.loads((HERE / ("times-" + g + ".json")).read_bytes())["tables"]
        require(not masks.keys() & parts.keys(), "overlapping files")
        masks.update(parts)
        b = (HERE / ("answer-" + g + ".json")).read_bytes()
        require(
            digest(b"arrival-coverage-v1\0" + b) == json.loads(book)[g]["commitment"],
            "different trial bytes",
        )
        block = json.loads(b)
        require(
            block["group"] == g
            and block["binding"] == SOURCE
            and block["decision"] == "ABSTAIN"
            and block["field_credit"] is False,
            "different study",
        )
        names = {
            k for k, v in parts.items() if any(r[-1] == "fast" for r in v["eligible"])
        }
        require(set(block["recordings"]) == names, "selection")
        for k, v in block["recordings"].items():
            records[k] = inspect(k, v, parts[k], doc["records"][k])
    require(
        len(masks) == 46
        and len(records) == 15
        and set(doc["records"]) == set(records)
        and sum(v["blocks"] for v in records.values()) == 72,
        "population",
    )
    old = frame["overlap"]
    check_totals(doc, records, masks, old)
    primary = {k: v for k, v in records.items() if k.split("_")[0] not in old}
    subsets = {
        "omit_u102_pair": {
            k: v for k, v in primary.items() if not k.startswith(("u102a_", "u102b_"))
        },
        "omit_u102b": {k: v for k, v in primary.items() if not k.startswith("u102b_")},
        "omit_u102a": {k: v for k, v in primary.items() if not k.startswith("u102a_")},
    }
    return {
        "decision": "ABSTAIN",
        "input": ORIGINAL,
        "field_exclusion_rate": None,
        "tests_recounted": N * len(records) * 9,
        "bounds_checked": len(records) * 27,
        "post_hoc_primary_subsets": {k: aggregate(v) for k, v in subsets.items()},
        "longest_missing_intervals": {
            k: {f: d["longest_gap"] for f, d in v["arm"].items()}
            for k, v in records.items()
        },
        "silent_full_or_half_cases": {
            k: v["silent_cases"] for k, v in records.items() if v["silent_cases"]
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    opt = cli.parse_args()
    observation = audit()
    result = packed(observation)
    p = HERE / "audit.json"
    if opt.save and not p.exists():
        with p.open("xb") as f:
            f.write(result)
    require(p.read_bytes() == result, "different independent result")
    print(
        digest(result),
        observation["tests_recounted"],
        observation["bounds_checked"],
        "ABSTAIN",
    )
