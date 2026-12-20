"""Rebuild the offline arrival explorer from the already disclosed experiment.

No photometry, observer metadata or new draw enters the publication. The
original detector is never called. Endpoints and query keys use integer us.
"""

import argparse
import base64
import csv
import html
import io
import json
from collections import Counter

from . import cohort, direct, intervals, score
from .source import HERE, ROOT, need, package, seal

VIEW = HERE / "view"
PUBLIC = ROOT / "docs" / "arrivals.html"
PIN = {
    "decisions": "ddc88a8021eac544f6d45284a50e57c5694c5e27c41de027b0ec67353964010e",
    "overlap": "1c383b9e07216e4ae7da7027d87d8e957ad1e80fec270700e431310816828ed5",
    "audit": "936af9a14f4d24d4dcf49a915b288a337ab89c6378139fa369ee141ab6edc279",
    "disclosure": "96ac78143d8733801a22dc161a991e95e3983a19344e9cc453e2165ee5ec45c9",
}
CTIO = "u14_ctio_150cm_2200nm_counts-v-time_occult"
TIMES = (79_312_231, 79_355_335)
U102 = [f"u102{x}_irtf_320cm_2200nm_counts-v-time_occult" for x in "ab"]


def read(name):
    path = HERE / (name + ".json")
    data = path.read_bytes()
    need(
        not path.is_symlink() and seal(data) == PIN[name], "different published record"
    )
    return json.loads(data)


def name_of(key):
    label, telescope, cm, wave, *_ = key.split("_")
    tail = key.split("_occult")[-1].strip("_")
    site = "Maunakea" if telescope == "maunakea" else telescope.upper()
    return (
        f"{label.upper()} · {site} {cm[:-2]} cm"
        + (" · " + tail if tail else "")
        + f" · {wave[:-2]} nm"
    )


def draw_table(key, mask, record, reference):
    chosen = cohort.chosen(mask)
    ids = [v[0] for v in chosen]
    need(len(ids) == len(set(ids)) == reference["n_blocks"], "wrong blocks")
    tasks, order = score.placements(key, ids)
    need(
        record["manifest_sha256"] == seal(package([tasks, order])),
        "wrong placement order",
    )
    buf = base64.b64decode(record["trial_bytes"], validate=True)
    need(
        len(buf) == 3 * score.SIZE and seal(buf) == record["trials_sha256"],
        "changed injections",
    )
    controls = record["controls"]
    need(set(controls) == set(map(str, ids)), "different archive blocks")
    blocks = []
    for i, lo, hi, span, _ in chosen:
        c = controls[str(i)]
        score.check_block(c, span)
        blocks.append(
            {"id": i, "lo": lo, "hi": hi, "alarms": c["local"][0], "sets": c["sets_us"]}
        )
    need(
        sum(b["alarms"] > 0 for b in blocks) == reference["blank_alarms"]["local"],
        "blank count",
    )
    trials = []
    tallies = Counter()
    silent = []
    for j in range(score.SIZE):
        start = 3 * j
        i, _, _, t, p, delta = tasks[len(ids) + start]
        codes = list(buf[start : start + 3])
        trials.append([i, t, int(p == "macos"), delta, *codes])
        for ix, d in enumerate(score.DENOMS):
            need(tasks[len(ids) + start + ix] == [i, j, d, t, p, delta], "unpaired")
            outcome, level, near = score.unravel(codes[ix])
            intervals.match(controls[str(i)], ix, t, level, near)
            for detector, val in zip(score.POLICIES, outcome, strict=True):
                tallies[d, detector, val] += 1
            if outcome[0] == 0 and d != 4:
                silent.append(
                    {
                        "block": i,
                        "center_us": t,
                        "fraction_denominator": d,
                        "profile": p,
                        "timing_us": delta,
                        "trial": j,
                        "zone": level,
                    }
                )
    for ix, d in enumerate(score.DENOMS):
        cell = reference["cells"][str(d)]
        for det, result in cell["tests"].items():
            need(
                [result[k] for k in ("silent", "misplaced", "matched")]
                == [tallies[d, det, v] for v in range(3)],
                "incorrect trial labels",
            )
        for where, side in enumerate(("lower_us", "upper_us")):
            need(
                cell[side]
                == sum(y - x for b in blocks for x, y in b["sets"][1][ix][where]),
                "missing duration",
            )
    return {
        "key": key,
        "label": name_of(key),
        "primary": cohort.stratum(key) == "primary",
        "passes": reference["passes"],
        "blocks": blocks,
        "draws": trials,
    }, silent


def read_files():
    frame = cohort.census()
    d = read("decisions")
    audit = read("audit")
    same = read("overlap")
    need(
        d["target_decision"] == audit["decision"] == "ABSTAIN"
        and d["target_exclusions"] == 0
        and d["measured_field_false_exclusion_rate"]
        is audit["field_exclusion_rate"]
        is None
        and d["draws_per_file_and_fraction"] == score.SIZE == 1024
        and audit["input"] == PIN["decisions"]
        and audit["tests_recounted"] == 138240
        and audit["bounds_checked"] == 405,
        "incorrect evidence",
    )
    need(
        same["field_credit"] is False
        and same["answer_sha256"] == PIN["decisions"]
        and same["comparison"]["matching_printed_files"] == [U102]
        and same["comparison"]["distinct_normalized_blocks"] == 69,
        "dependence changed",
    )
    answers = {}
    for group, entry in read("disclosure").items():
        raw = (HERE / ("answer-" + group + ".json")).read_bytes()
        need(
            seal(b"arrival-coverage-v1\x00" + raw) == entry["commitment"],
            "unsealed trials",
        )
        doc = json.loads(raw)
        need(
            doc["group"] == group
            and doc["decision"] == "ABSTAIN"
            and doc["field_credit"] is False
            and not answers.keys() & doc["recordings"].keys(),
            "wrong scope",
        )
        answers.update(doc["recordings"])
    need(
        answers.keys()
        == d["records"].keys()
        == {k for k, v in frame.items() if cohort.chosen(v)},
        "missing trials",
    )
    files = []
    quiet = {}
    for key, item in d["records"].items():
        vals, silent = draw_table(key, frame[key], answers[key], item)
        if silent:
            quiet[key] = silent
        files.append(vals)
    files.sort(
        key=lambda v: (
            not v["primary"],
            int(v["key"].split("_")[0][1:].rstrip("ab")),
            v["label"],
        )
    )
    need(
        len(files) == 15
        and sum(len(f["blocks"]) for f in files) == 72
        and len({f["label"] for f in files}) == 15,
        "missing file",
    )
    need(
        quiet == audit["silent_full_or_half_cases"]
        and list(quiet) == [CTIO]
        and tuple(sorted(x["center_us"] for x in quiet[CTIO])) == TIMES,
        "changed silent trials",
    )
    source = next(f for f in files if f["key"] == CTIO)
    part = next(x for x in source["blocks"] if x["id"] == 0)
    need(
        (79_110_000, 79_670_000, False, False) in intervals.gaps(part["sets"][1][1][1]),
        "lost open interval",
    )
    for label, omit, count in (
        ("omit_u102_pair", U102, 3),
        ("omit_u102a", U102[:1], 4),
        ("omit_u102b", U102[1:], 4),
    ):
        z = audit["post_hoc_primary_subsets"][label]
        keeps = [v for v in files if v["primary"] and v["key"] not in omit]
        passed = {v["key"] for v in keeps if v["passes"]}
        need(
            len(keeps) == z["files"] == 8 - len(omit)
            and len(passed) == count
            and passed == set(z["passed"]),
            "duplicate sensitivity",
        )
    return files


def delayed():
    doc = json.loads((HERE / "direct.json").read_bytes())
    direct.validate(doc)
    rows = []
    for i, entry in doc["results"]["25"]["records"].items():
        paths = []
        for (g, _, _, p), _, common, either, unknown in entry:
            parts = [g, score.SPAN - p, either, unknown]
            need(
                common == either and min(parts) >= 0 and sum(parts) == score.SPAN,
                "ambiguous partitions",
            )
            paths.append(parts)
        rows.append({"block": int(i), "paths": paths})
    need([r["block"] for r in rows] == [22, 23, 24], "wrong response blocks")
    return rows


def table(files):
    rows = []
    for i, f in enumerate(files):
        count = len(f["blocks"])
        n = sum(b["alarms"] > 0 for b in f["blocks"])
        y = sum(b - a for block in f["blocks"] for a, b in block["sets"][1][1][0])
        need(y % 50 == 0, "unexpected resolution")
        status = "Pass" if f["passes"] else "Fail"
        need(f["passes"] == (n == 0 and y == count * score.SPAN), "incorrect pass")
        cols = (
            ("New" if f["primary"] else "Earlier"),
            str(count),
            str(n),
            f"{y / 1e6:,.5f}",
            f"{count * 235:,}",
            status,
        )
        rows.append(
            f'<tr data-file="{i}"><th scope="row">{html.escape(f["label"])}</th>'
            + "".join("<td>" + val + "</td>" for val in cols)
            + "</tr>"
        )
    return "\n".join(rows)


def csv_rows(files):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        (
            "recording",
            "archive_block",
            "fraction_denominator",
            "local_alarms_on_blank",
            "duration_us",
            "guaranteed_us",
            "impossible_us",
            "undecided_us",
            "matched",
            "misplaced",
            "silent",
            "field_credit",
        )
    )
    for f in files:
        for block in f["blocks"]:
            for n, den in enumerate(score.DENOMS):
                low, high = [
                    sum(b - a for a, b in parts) for parts in block["sets"][1][n]
                ]
                labels = Counter(
                    row[n + 4] % 3 for row in f["draws"] if row[0] == block["id"]
                )
                writer.writerow(
                    (
                        f["key"],
                        block["id"],
                        den,
                        block["alarms"],
                        score.SPAN,
                        low,
                        score.SPAN - high,
                        high - low,
                        labels[2],
                        labels[1],
                        labels[0],
                        False,
                    )
                )
    return out.getvalue().encode("ascii")


def build():
    records = read_files()
    obj = {
        "files": records,
        "response": delayed(),
        "start": CTIO,
        "centers": TIMES,
        "field_credit": False,
    }
    raw = json.dumps(obj, separators=(",", ":"), sort_keys=True)
    need("<" not in raw and ">" not in raw and "&" not in raw, "unsafe JSON")
    page = (VIEW / "page.html").read_text()
    for key, text in (
        ("STYLE", (VIEW / "style.css").read_text()),
        ("TABLE", table(records)),
        ("SCRIPT", (VIEW / "view.js").read_text()),
        ("RECORDS", raw),
    ):
        token = "@@" + key + "@@"
        need(page.count(token) == 1, "missing page item")
        page = page.replace(token, text.strip())
    return [(PUBLIC, page.encode("utf-8")), (HERE / "blocks.csv", csv_rows(records))]


def publish(write):
    for path, payload in build():
        need(not path.is_symlink(), "linked output")
        if write:
            path.write_bytes(payload)
        need(path.read_bytes() == payload, "different summary " + path.name)
        print(path.name, seal(payload))
    print("72 blocks, 46080 injections, 138240 comparisons. No field credit.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    publish(cli.parse_args().write)
