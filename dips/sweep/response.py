"""Replay the separate sensitivity test on detector memory."""

import argparse
import json

from dips.nights import opus

from . import (
    audit,
    binding,
    causal,
    cohort,
    experiment,
    filters,
    overlap,
    source,
    timegate,
)
from .source import HERE, need, package, seal

U102 = "u102a_irtf_320cm_2200nm_counts-v-time_occult"
CASES = {
    "u14_ctio_150cm_2200nm_counts-v-time_occult": 153500,
    U102: 125000,
    "u137_irtf_320cm_2200nm_counts-v-time_occult": 30000,
}
FORECAST = "83d155da067e6bc571638749f7b1c6be48197f59"
PLAN = "b1e391a92eb5ffe67f3d422aa5133b672d20f4f3efe56cd07ea256d7c877a5ed"
EQUAL = "1c383b9e07216e4ae7da7027d87d8e957ad1e80fec270700e431310816828ed5"
CELLS = ((0, 0), (1, 0), (1, 1), (2, 0), (2, 1))


def scope():
    need(
        seal((HERE / "response.md").read_bytes()) == PLAN
        and binding.verify() == audit.SOURCE,
        "method",
    )
    raw = (HERE / "overlap.json").read_bytes()
    need(seal(raw) == EQUAL, "changed comparison group")
    check = json.loads(raw)
    overlap.check(check)
    other = U102.replace("102a", "102b")
    need(
        [U102, other] in check["comparison"]["matching_printed_files"]
        and check["records"][U102] == check["records"][other],
        "different U102 observations",
    )
    return cohort.census()


def summarize(parts):
    missing = audit.gaps(parts)
    longest = max(
        ((b - a, a, b, left, right) for a, b, left, right in missing), default=None
    )
    return [
        len(parts),
        sum(b - a for a, b in parts),
        len(missing),
        list(longest) if longest else None,
    ]


def evaluate(window, tau):
    rows = causal.windows(window.t, window.values)
    need(
        [t for t, c, n, s, m in rows if s > 0 and 100 * m * c <= 82 * n * s]
        == window.alarms,
        "original blank",
    )
    coverage = []
    hashes = []
    for count, flag in CELLS:
        sets = causal.sets(rows, window.median, tau, count, tau * count * flag)
        hashes.append(seal(package(sets)))
        coverage.append([[summarize(q) for q in pair] for pair in sets])
    return {
        "coverage": coverage,
        "interval_sha256": seal(package(hashes)),
        "blank_tags": len(window.alarms),
    }


def calculate(records):
    target = records[U102]
    need(len(target) == 3, "U102 population")
    totals = [sum(v["coverage"][j][1][0][1] for v in target.values()) for j in range(5)]
    possible = sum(v["coverage"][3][1][1][1] for v in target.values())
    return {
        "u102_half_guaranteed_us": totals,
        "two_pole_gap": totals[3] < 3 * audit.FULL,
        "two_pole_impossible_interval": possible < 3 * audit.FULL,
        "two_pole_corrected_gain": totals[4] > totals[3],
        "two_pole_upper_us": possible,
    }


def check_gap(span):
    count, total, gaps, largest = span
    need(
        type(count) is type(total) is type(gaps) is int
        and count >= 0
        and (count or not total)
        and count - 1 <= gaps <= count + 1
        and ((total == audit.FULL) == (largest is None) == (gaps == 0)),
        "arrival summary",
    )
    if largest is not None:
        n, a, b, first, last = largest
        need(
            audit.LO <= a < b <= audit.HI
            and b - a == n
            and n <= audit.FULL - total <= gaps * n
            and (not first or a == audit.LO)
            and (not last or b == audit.HI),
            "gap witness",
        )


def validate(doc):
    data = scope()
    need(
        doc["decision"] == "ABSTAIN"
        and doc["field_credit"] is False
        and doc["post_hoc"] is True
        and doc["revision"] == FORECAST
        and doc["plan"] == PLAN
        and doc["time_constants_us"] == CASES
        and doc["methods"] == list(map(list, CELLS))
        and doc["overlap"] == EQUAL
        and doc["profiles_checked"] == 1200000,
        "study definition",
    )
    records = doc["blocks"]
    need(
        set(records) == set(CASES) and doc["predictions"] == calculate(records), "claim"
    )
    before = {}
    for g in "abcd":
        before.update(
            json.loads((HERE / ("answer-" + g + ".json")).read_bytes())["recordings"]
        )
    for key, blocks in records.items():
        need(
            set(blocks) == {str(r[0]) for r in cohort.chosen(data[key])},
            "omitted block",
        )
        for idx, row in blocks.items():
            need(
                row["blank_tags"] == before[key]["controls"][idx]["local"][0]
                and len(row["coverage"]) == 5
                and len(bytes.fromhex(row["interval_sha256"])) == 32,
                "control mismatch",
            )
            for levels in row["coverage"]:
                need(len(levels) == 3, "light levels")
                for pair in levels:
                    need(
                        len(pair) == 2 and 0 <= pair[0][1] <= pair[1][1] <= audit.FULL,
                        "union ordering",
                    )
                    for span in pair:
                        check_gap(span)


def run(fetch):
    data = scope()
    base = opus.resolve() if fetch else timegate.labels.rms.NASA
    records = {}
    cases = 0
    for key, tau in CASES.items():
        for port in filters.veto.PORTS:
            cases += filters.decimal_check(port, tau)
        windows, errors = experiment.acquire(key, data[key], base, fetch)
        need(not errors, "signal changed")
        records[key] = {str(i): evaluate(w, tau) for i, w in windows.items()}
        print("Recomputed", key, len(windows), flush=True)
    report = {
        "revision": FORECAST,
        "plan": PLAN,
        "overlap": EQUAL,
        "profiles_checked": cases,
        "blocks": records,
        "predictions": calculate(records),
        "time_constants_us": CASES,
        "methods": list(map(list, CELLS)),
        "decision": "ABSTAIN",
        "field_credit": False,
        "post_hoc": True,
    }
    validate(report)
    source.expose("response", report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    if args.fetch or args.raw:
        run(args.fetch)
    else:
        report = json.loads((HERE / "response.json").read_bytes())
        validate(report)
        print(report["predictions"], "ABSTAIN")
