"""Read the disclosed byte codes independently of the detector and its caller."""

import argparse
import base64
import hashlib
import json
import random
import re
from collections import Counter

from dips.nights import recount

from . import binding, cohort, intervals, timegate
from .source import HERE, need, package, save_or_check, seal

SIZE = 1024
CELLS = 46 * 3 * 3 * 3
DENOMS = (1, 2, 4)
POLICIES = ("local", "one", "two")
SPAN = 235000000


def placements(key, ids, size=SIZE):
    seed = hashlib.sha256(("ss-241-center-v1|" + key).encode()).hexdigest()
    rng = random.Random(int(seed, 16))
    tasks = [[i, None, 0, None, None, None] for i in ids]
    for j in range(size):
        block = ids[rng.randrange(len(ids))]
        t = 3000000 + rng.randrange(SPAN)
        p = ["linux", "macos"][rng.randrange(2)]
        shift = 10000 * rng.randrange(2) - 5000
        for d in DENOMS:
            tasks.append([block, j, d, t, p, shift])
    shuffle = list(range(len(tasks)))
    for z in range(len(tasks) - 1, 0, -1):
        k = rng.randrange(z + 1)
        shuffle[k], shuffle[z] = shuffle[z], shuffle[k]
    return tasks, shuffle


def unravel(code):
    labels = []
    for _ in range(4):
        code, d = divmod(code, 3)
        labels.append(d)
    local, one, two, band = labels
    need(
        code in (0, 1) and (one == 0) == (two == 0) and one <= two,
        "impossible peak record",
    )
    need((band != 2 or local == 2) and (band != 0 or local != 2), "failed coverage")
    return (local, one, two), band, code


def reported(counts, n):
    m = counts["match"]
    stripped = m - counts["coincidence"]
    silence = counts["silent"]
    need(
        0 <= stripped <= m <= n and n - m == counts["misplaced"] + silence,
        "trial conservation",
    )
    return {
        "n": n,
        "matched": m,
        "away_from_control": stripped,
        "silent": silence,
        "misplaced": counts["misplaced"],
        "wrong_or_absent": n - m,
        "match_lower_ppm": recount.lower(m, n, CELLS),
        "away_lower_ppm": recount.lower(stripped, n, CELLS),
        "silent_upper_ppm": 1000000 - recount.lower(n - silence, n, CELLS),
    }


def check_block(row, span):
    a, b = row["twice_peak_us"]
    need(
        all(type(t) is int and (t == -1 or 0 <= t <= 2 * span) for t in (a, b))
        and (b == -1 or (a >= 0 and abs(a - b) >= 600000)),
        "control peak",
    )
    marks, n, length = row["local"]
    need(
        0 <= n <= marks and 0 <= length <= SPAN and (n != 0 or length == 0),
        "control mask",
    )
    need(length <= marks * 200000, "impossible control length")
    need(re.fullmatch("[0-9a-f]{64}", row["zones_sha256"]), "arrival digest")
    prior = SPAN
    need(len(row["coverage"]) == 3, "light fractions")
    for (i, lo), (j, hi) in row["coverage"]:
        need(
            min(i, j) >= 0
            and 0 <= lo <= hi <= SPAN
            and (i > 0 or lo == 0)
            and (j > 0 or hi == 0)
            and (lo < SPAN or i == 1)
            and (hi < SPAN or j == 1)
            and lo <= prior,
            "impossible interval occupancy",
        )
        prior = lo
    need(re.fullmatch("[0-9a-f]{64}", row["alarm_tags_sha256"]), "alarm tag digest")
    intervals.inspect(row)
    return a, b


def analyze(key, mask, record, size=SIZE):
    selection = cohort.chosen(mask)
    ids = [v[0] for v in selection]
    if "withheld" in record:
        late = record["withheld"]
        need(
            set(record) == {"withheld"}
            and late
            and set(late) <= set(map(str, ids))
            and set(late.values())
            <= {
                "sample_count",
                "decimal_scale",
                "invalid_value",
                "unreadable",
                "median",
                "scale",
            },
            "invalid withholding",
        )
        return {"n_blocks": len(ids), "withheld": late, "passes": False}
    tasks, order = placements(key, ids, size)
    need(
        record["manifest_sha256"] == seal(package([tasks, order]))
        and record["draws"] == size
        and record["independent_scans"] == len(ids) + 3 * ((size + 255) // 256)
        and re.fullmatch("[a-f0-9]{64}", record["scans_sha256"]),
        "placement frame",
    )
    buf = base64.b64decode(record["trial_bytes"], validate=True)
    need(len(buf) == size * 3 and seal(buf) == record["trials_sha256"], "answer frame")
    controls = record["controls"]
    need(set(controls) == set(map(str, ids)), "incomplete control frame")
    blank = [0, 0, 0]
    for i, _, _, span, _ in selection:
        row = controls[str(i)]
        a, b = check_block(row, span)
        blank[0] += int(row["local"][0] > 0)
        blank[1] += int(a >= 0)
        blank[2] += int(a >= 0 or b >= 0)
    tallies = {(d, w): Counter() for d in DENOMS for w in POLICIES}
    seen = {d: Counter() for d in DENOMS}
    improved = {d: Counter() for d in DENOMS}
    prior = None
    for z, (i, _, d, t, _, _) in zip(buf, tasks[len(ids) :], strict=True):
        labels, zone, near = unravel(z)
        control = controls[str(i)]
        a, b = control["twice_peak_us"]
        match_a = a >= 0 and abs(a - 2 * t) <= 200000
        match_b = b >= 0 and abs(b - 2 * t) <= 200000
        intervals.match(control, DENOMS.index(d), t, zone, near)
        prior = intervals.paired(labels[0], near, zone, None if d == 1 else prior)
        seen[d][zone] += 1
        for name, val, same in zip(
            POLICIES, labels, (near, match_a, match_a or match_b), strict=True
        ):
            stat = tallies[d, name]
            stat[("silent", "misplaced", "match")[val]] += 1
            stat["coincidence"] += int(val == 2 and same)
        improved[d]["local_only"] += int(labels[0] == 2 and labels[2] != 2)
        improved[d]["two_only"] += int(labels[0] != 2 and labels[2] == 2)
    cells = {}
    for j, d in enumerate(DENOMS):
        band = [
            sum(row["coverage"][j][i][1] for row in controls.values()) for i in (0, 1)
        ]
        cells[str(d)] = {
            "lower_us": band[0],
            "upper_us": band[1],
            "all_centers": band[0] == SPAN * len(ids),
            "guaranteed_draws": seen[d][2],
            "impossible_draws": seen[d][0],
            "local_only": improved[d]["local_only"],
            "two_only": improved[d]["two_only"],
            "tests": {w: reported(tallies[d, w], size) for w in POLICIES},
        }
    return {
        "n_blocks": len(ids),
        "blank_alarms": dict(zip(POLICIES, blank, strict=True)),
        "local_tags": sum(row["local"][0] for row in controls.values()),
        "blank_match_us": sum(row["local"][2] for row in controls.values()),
        "cells": cells,
        "passes": blank[0] == 0
        and cells["1"]["all_centers"]
        and cells["2"]["all_centers"],
    }


def outcomes(frame, all_files):
    """Keep every file. Count any pass even in a mixed observation or event."""
    need(set(frame) <= set(all_files), "outside scheduled files")

    def state(v):
        if v is None:
            return "not_fast"
        if "withheld" in v:
            return "withheld"
        return "passed" if v["passes"] else "failed"

    outcomes = {k: state(frame.get(k)) for k in sorted(all_files)}
    rank = ("passed", "failed", "withheld", "not_fast")

    def count(items):
        tally = Counter(items)
        return {
            "scheduled": len(items),
            "fast": len(items) - tally["not_fast"],
            **{k: tally[k] for k in rank},
        }

    result = {"files": count(list(outcomes.values()))}
    for level, name in (
        ("observations", lambda k: cohort.s.KEY.fullmatch(k)[1]),
        ("identifiers", lambda k: k.split("_", 1)[0]),
    ):
        groups = {}
        for k, v in outcomes.items():
            groups.setdefault(name(k), {})[k] = v
        by_id = {}
        for group, files in groups.items():
            statuses = list(files.values())
            by_id[group] = {
                "status": min(statuses, key=rank.index),
                "counts": count(statuses),
                "files": files,
            }
        result[level] = {
            "counts": count([v["status"] for v in by_id.values()]),
            "detail": by_id,
        }
    return result


def summarize(found, membership=None):
    if membership is None:
        membership = found
    totals = {}
    for arm in ("primary", "repeat", "all"):
        frame = {
            k: v for k, v in found.items() if arm == "all" or cohort.stratum(k) == arm
        }
        completed = [v for v in frame.values() if "withheld" not in v]
        successful = [k for k, v in frame.items() if v["passes"]]
        overall = {
            "files": len(frame),
            "outcomes": outcomes(
                frame,
                [k for k in membership if arm == "all" or cohort.stratum(k) == arm],
            ),
            "withheld": len(frame) - len(completed),
            "eligible_blocks": sum(v["n_blocks"] for v in frame.values()),
            "complete_blocks": sum(v["n_blocks"] for v in completed),
            "event_ids": sorted({k.split("_", 1)[0] for k in frame}),
            "successes": successful,
            "success_ids": sorted({k.split("_", 1)[0] for k in successful}),
            "success_observations": sorted(
                {cohort.s.KEY.fullmatch(k)[1] for k in successful}
            ),
            "alarms_on_blank": {
                m: sum(v["blank_alarms"][m] for v in completed) for m in POLICIES
            },
            "blank_veto_files": sum(v["blank_alarms"]["local"] > 0 for v in completed),
            "cells": {},
        }
        for d in map(str, DENOMS):
            rows = [v["cells"][d] for v in completed]
            cases = {
                m: {
                    field: sum(v["tests"][m][field] for v in rows)
                    for field in (
                        "n",
                        "matched",
                        "away_from_control",
                        "misplaced",
                        "silent",
                        "wrong_or_absent",
                    )
                }
                for m in POLICIES
            }
            total = {
                k: sum(v[k] for v in rows)
                for k in (
                    "lower_us",
                    "upper_us",
                    "guaranteed_draws",
                    "impossible_draws",
                    "local_only",
                    "two_only",
                )
            }
            total["all_center_files"] = sum(v["all_centers"] for v in rows)
            need(
                cases["local"]["matched"] - cases["two"]["matched"]
                == total["local_only"] - total["two_only"],
                "unpaired totals",
            )
            overall["cells"][d] = {"tests": cases, **total}
        totals[arm] = overall
    primary = totals["primary"]
    totals["primary_forecast"] = (
        "untestable"
        if primary["files"] == 0
        else "met"
        if primary["successes"]
        else "failed"
    )
    return totals


def reconstruct():
    current = binding.verify()
    raw = (HERE / "disclosure.json").read_bytes()
    log = json.loads(raw)
    need(set(log) == set(timegate.GROUPS), "missing group")
    data = cohort.census()
    results = {}
    runs = set()
    for g, keys in timegate.groups().items():
        entries = log[g]
        body = (HERE / ("answer-" + g + ".json")).read_bytes()
        doc = json.loads(body)
        header = b"arrival-coverage-v1\x00"
        need(
            package(doc) == body
            and doc["binding"] == current
            and doc["group"] == g
            and doc["decision"] == "ABSTAIN"
            and not doc["field_credit"]
            and doc["cohort"] == seal((HERE / "cohort.json").read_bytes())
            and doc["clock_revision"] == binding.FRAME
            and entries["commitment"] == seal(header + body),
            "replay commitment",
        )
        need(
            entries["first_run"] < entries["confirm_run"]
            and re.fullmatch("[a-f0-9]{40}", entries["revision"]),
            "unordered phases",
        )
        runs.update([entries["first_run"], entries["confirm_run"]])
        rows = doc["recordings"]
        need(
            set(rows) == {k for k in keys if cohort.chosen(data[k])}
            and not results.keys() & rows.keys(),
            "changed recording selection",
        )
        for key, v in rows.items():
            results[key] = analyze(key, data[key], v)
    need(
        len(runs) == 8
        and len(results) == 15
        and sum(k["n_blocks"] for k in results.values()) == 72,
        "wrong trial frame",
    )
    return {
        "disclosure_sha256": seal(raw),
        "threshold_pct": 18,
        "binding": current,
        "family_cells": CELLS,
        "draws_per_file_and_fraction": SIZE,
        "records": results,
        "summary": summarize(results, data),
        "target_exclusions": 0,
        "measured_field_false_exclusion_rate": None,
        "target_decision": "ABSTAIN",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    opts = parser.parse_args()
    report = reconstruct()
    path = HERE / "decisions.json"
    if opts.save:
        save_or_check(path, package(report))
    need(path.read_bytes() == package(report), "different census")
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    print(seal(path.read_bytes()), "ABSTAIN")
