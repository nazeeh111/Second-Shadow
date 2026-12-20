"""After disclosure, test which registered blocks actually use distinct data."""

import argparse
import hashlib
import json
import math
import struct
from collections import defaultdict
from functools import reduce

from dips.nights import blind, maskcheck, opus

from . import cohort, experiment, source, timegate
from .source import HERE, need, seal

REGISTERED = "4b0ded071e483de5461deb4a245607554e3d6687"
ANSWER = "ddc88a8021eac544f6d45284a50e57c5694c5e27c41de027b0ec67353964010e"


def exact_pattern(tags, x):
    """Exact time intervals and signal ratios independent of a positive unit."""
    factor = reduce(math.gcd, x, 0)
    need(
        factor > 0 and tags[0] == 0 and len(tags) == len(x) > 0, "unidentified profile"
    )
    pack = struct.Struct("<qq")
    data = bytearray(len(x) * pack.size)
    for i, (t, u) in enumerate(zip(tags, x, strict=True)):
        pack.pack_into(data, i * pack.size, t, u // factor)
    return data


def complete(data, rows):
    need(len(data) == 264 + rows * 212 and rows > 0, "wrong data extent")
    time = hashlib.sha256()
    value = hashlib.sha256()
    for pos in range(264, len(data), 212):
        time.update(data[pos : pos + 16])
        value.update(data[pos + 54 : pos + 64])
    return time.hexdigest(), value.hexdigest()


def compute(key, mask, base, fetch):
    with timegate.staging() as root:
        xml, data, _ = timegate.streams(key, root, base, fetch)
        need(seal(data) == mask["tab_sha256"], "wrong frozen table")
        a, b, invalid = blind.column(xml)
        need((a, b) == (54, 64), "unexpected value field")
        field = maskcheck.formats(xml)[1]
        need(field[:2] == (0, 16), "unexpected tag field")
        times, values = complete(data, mask["rows"])
        step = mask["block_rows"] * 212
        fast = {}
        for entry in cohort.chosen(mask):
            idx = entry[0]
            begin = 264 + step * idx
            positions = range(begin, begin + step, 212)
            t = blind.timestamps(data, positions, field, entry)
            raw = [data[j + a : j + b] for j in positions]
            x, _ = experiment.parse(raw, invalid)
            fast[str(idx)] = {
                "relative_scaled": seal(exact_pattern(t, x)),
                "printed_signal": seal(b"".join(raw)),
                "printed_time": seal(b"".join(data[j : j + 16] for j in positions)),
            }
    return {"all_time": times, "all_signal": values, "blocks": fast}


def repeat(frame):
    files = defaultdict(list)
    times = defaultdict(list)
    units = defaultdict(list)
    signals = defaultdict(list)
    for key, info in sorted(frame.items()):
        files[info["all_time"], info["all_signal"]].append(key)
        signals[info["all_signal"]].append(key)
        for number, row in sorted(info["blocks"].items()):
            block = [key, int(number)]
            times[row["printed_time"], row["printed_signal"]].append(block)
            units[row["relative_scaled"]].append(block)

    def groups(data):
        return [v for v in data.values() if len(v) > 1]

    return {
        "matching_printed_files": groups(files),
        "matching_printed_signals": groups(signals),
        "matching_printed_blocks": groups(times),
        "matching_normalized_blocks": groups(units),
        "distinct_normalized_blocks": len(units),
    }


def check(doc):
    need(seal((HERE / "decisions.json").read_bytes()) == ANSWER, "different disclosure")
    masks = cohort.census()
    frame = doc["records"]
    need(
        doc["origin"] == REGISTERED
        and doc["answer_sha256"] == ANSWER
        and doc["field_credit"] is False
        and doc["post_hoc"] is True,
        "changed status",
    )
    need(
        set(frame) == {k for k, v in masks.items() if cohort.chosen(v)}
        and len(frame) == 15,
        "missing file",
    )
    for k, row in frame.items():
        ids = [str(v[0]) for v in cohort.chosen(masks[k])]
        need(set(row["blocks"]) == set(ids), "missing fast block")
        for item in row["blocks"].values():
            need(
                set(item) == {"printed_signal", "printed_time", "relative_scaled"}
                and all(len(bytes.fromhex(x)) == 32 for x in item.values()),
                "bad fingerprints",
            )
        need(
            len(bytes.fromhex(row["all_signal"]))
            == len(bytes.fromhex(row["all_time"]))
            == 32,
            "bad full columns",
        )
    need(doc["comparison"] == repeat(frame), "different collision groups")


def run(fetch):
    initial = (HERE / "decisions.json").read_bytes()
    need(seal(initial) == ANSWER, "different trial result")
    rows = cohort.census()
    keys = sorted(json.loads(initial)["records"])
    base = opus.resolve() if fetch else timegate.labels.rms.NASA
    frame = {}
    for key in keys:
        frame[key] = compute(key, rows[key], base, fetch)
        print("Rechecked", key, flush=True)
    doc = {
        "origin": REGISTERED,
        "answer_sha256": ANSWER,
        "field_credit": False,
        "post_hoc": True,
        "records": frame,
        "comparison": repeat(frame),
    }
    check(doc)
    source.expose("overlap", doc)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--raw", action="store_true")
    opt = cli.parse_args()
    if opt.raw or opt.fetch:
        run(opt.fetch)
    else:
        data = json.loads((HERE / "overlap.json").read_bytes())
        check(data)
        print(json.dumps(data["comparison"], indent=2))
        print("ABSTAIN")
