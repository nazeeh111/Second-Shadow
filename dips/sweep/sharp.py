"""Sharpen the U102 response intervals without changing the scoring rule."""

import argparse
import hashlib
import json

from dips.nights import opus

from . import audit, causal, experiment, filters, source, timegate, veto
from . import response as r
from . import shutter as s
from .source import HERE, need, package, seal

REVISION = "b89be93ee91e04fa9c664d473e4e00188bb32b46"
PLAN = "fe7ec6086ad6f5755c4c5e726aafc2f11f73d6fdf85b7ad7310fa159c8bf107d"
PARENT = "796a669dad4c969b89b8ca41f174647a8f792e86f2d3039cd34c9c8e15b7f3de"


def source_record():
    original = (HERE / "response.json").read_bytes()
    need(
        seal(original) == PARENT and seal((HERE / "sharp.md").read_bytes()) == PLAN,
        "changed protocol",
    )
    data = json.loads(original)
    r.validate(data)
    return data["blocks"][r.U102]


def check_row(vector, before):
    (al, ah, pl, ph), counts, both, mixed, unclassified = vector
    need(
        before[0][1] <= al <= min(ah, pl) and max(ah, pl) <= ph <= before[1][1],
        "failed enclosure",
    )
    need(
        len(counts) == 4 and all(type(z) is int and z >= 0 for z in counts),
        "component lengths",
    )
    for z, n in zip((al, ah, pl, ph), counts, strict=True):
        need((n > 0 or z == 0) and (z < audit.FULL or n == 1), "bad union")
    need(
        0 <= both <= mixed
        and max(0, pl - ah) <= mixed <= min(pl - al, ph - ah)
        and unclassified >= 0
        and al + mixed + unclassified == ph,
        "arrival partition",
    )


def outcome(w, tau, known):
    need(not w.alarms and tau == s.TAU, "unexpected blank or response")
    observations = s.observations(w)
    windows = causal.windows(w.t, w.values)
    target = []
    marks = hashlib.sha256()
    original = []
    checked = 0
    for j, (p, offset) in enumerate(r.CELLS):
        shift = p * tau * offset
        prior = causal.sets(windows, w.median, tau, p, shift)
        original.append(seal(package(prior)))
        need(
            [[r.summarize(q) for q in pair] for pair in prior] == known["coverage"][j],
            "previous bands",
        )
        by_port = []
        for name in veto.PORTS:
            profile = filters.trace(name, tau)[p]
            scores = s.window_sums(profile, shift)
            tables = [s.selectors(cell) for cell in scores]
            arms = []
            for d, interval in zip((1, 2, 4), prior, strict=True):
                cells = [
                    s.intervals(grid, arr, observations, w.median, shift, d)
                    for grid, arr in zip(tables, scores, strict=True)
                ]
                checked += len(cells) * 3 * s.BINS
                marks.update(package(cells))
                arms.append(s.enclose(cells, interval))
            by_port.append(arms)
        lines = []
        for i, (a, b) in enumerate(zip(*by_port, strict=True)):
            tight, parts = s.collect(a, b)
            marks.update(package(tight))
            row = [[veto.measure(x) for x in tight], [len(x) for x in tight], *parts]
            check_row(row, known["coverage"][j][i])
            lines.append(row)
        target.append(lines)
    need(seal(package(original)) == known["interval_sha256"], "previous response drift")
    return {
        "comparisons": checked,
        "interval_sha256": marks.hexdigest(),
        "coverage": target,
    }


def totals(blocks):
    # Half light, same-curve confidence in a change of timing outcome.
    both = [sum(row["coverage"][i][1][2] for row in blocks.values()) for i in (3, 4)]
    return {
        "uncorrected_us": both[0],
        "corrected_us": both[1],
        "over_half": 2 * both[0] > 571_997_250,
    }


def verify(doc):
    before = source_record()
    blocks = doc["blocks"]
    need(
        doc["revision"] == REVISION
        and doc["plan"] == PLAN
        and doc["prior"] == PARENT
        and doc["post_hoc"] is True
        and doc["field_credit"] is False
        and doc["decision"] == "ABSTAIN"
        and set(blocks) == set(before)
        and len(blocks) == 3,
        "changed selection",
    )
    for i, row in blocks.items():
        need(
            row["comparisons"] == 5 * 3 * 2 * 4 * 3 * 800
            and len(bytes.fromhex(row["interval_sha256"])) == 32,
            "incomplete cross-check",
        )
        for grid, previous in zip(row["coverage"], before[i]["coverage"], strict=True):
            for v, p in zip(grid, previous, strict=True):
                check_row(v, p)
    need(doc["predictions"] == totals(blocks), "different prediction")
    need(
        seal(package(doc))
        == "ae48702116eda73963fa122e86e7e55291eabd675da1c8cd85f14e489dda5c26",
        "changed registered cross-profile witnesses",
    )


def measure(fetch):
    data = r.scope()
    original = source_record()
    base = opus.resolve() if fetch else timegate.labels.rms.NASA
    views, errors = experiment.acquire(r.U102, data[r.U102], base, fetch)
    need(not errors and len(views) == 3, "incomplete data")
    blocks = {}
    for index, w in views.items():
        blocks[str(index)] = outcome(w, s.TAU, original[str(index)])
        print("Compared all settings for block", index, flush=True)
    doc = {
        "revision": REVISION,
        "plan": PLAN,
        "prior": PARENT,
        "post_hoc": True,
        "blocks": blocks,
        "predictions": totals(blocks),
        "decision": "ABSTAIN",
        "field_credit": False,
    }
    verify(doc)
    source.expose("sharp", doc)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    opt = cli.parse_args()
    if opt.fetch or opt.raw:
        measure(opt.fetch)
    else:
        record = json.loads((HERE / "sharp.json").read_bytes())
        verify(record)
        print(record["predictions"], "ABSTAIN")
