"""Replay relative CTIO peak locations on the native half-sample grid."""

import argparse
import base64
from collections import Counter
from hashlib import sha256
import json
import math
import struct
from check import (
    CONTROL,
    RESULT,
    ROOT,
    WORK,
    check,
    controls,
    pin,
    published,
    replay,
    schedule,
    verify,
)

PROTOCOL = "94ff963cca6b73cef093d1c33c3e61f0164358d60c9a4962bfb7d852377bca65"
SCANS = "6532a91b1388284087fab363a30e91a537144dd3626fc5acbf548f7a7b7ebdde"
SUMMARY = "de2741a574a7faba17606f02cc0dbabe4a75afea429a6432133cee009b77a1cf"
SILENT = 65535
STEP = 0.005
TOL = 1.0e-9
OUTCOMES = ("hit", "off_center", "silent")


def encode(value):
    return (
        json.dumps(value, allow_nan=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def tick(t):
    if t is None:
        return SILENT
    check(
        type(t) in (int, float) and math.isfinite(t) and 0 <= t <= 241, "invalid center"
    )
    steps = round(t / STEP)
    check(abs(steps * STEP - t) <= TOL, "off the 5 ms grid")
    return steps


def pack(rows, replies, independent):
    raw = bytearray()
    for row, (key, a), b in zip(rows, replies, independent, strict=True):
        check(row == key, "reordered detector output")
        q = tick(a)
        check(
            q == tick(b) and (a is None or abs(a - b) <= TOL),
            "independent center changed",
        )
        raw.extend(struct.pack(">H", q))
    return bytes(raw)


def close(q, x):
    if q == SILENT:
        return False
    dt = abs(q * STEP - x)
    # Retain the original inclusive rule. Halt if storage precision could matter.
    check(abs(dt - 0.100) > TOL, "replay needs unrounded times")
    return dt <= 0.100


def classify(q, control, x):
    hit = close(q, x)
    accidental = close(control, x)
    label = "hit" if hit else "silent" if q == SILENT else "off_center"
    both = control != SILENT and q != SILENT
    return label, both and q == control, both and abs(q - control) <= 20, accidental


def summarize(r, raw):
    masks = verify(r)
    rows = schedule()
    check(len(raw) == 2 * len(rows), "wrong number of detector answers")
    ticks = [n for (n,) in struct.iter_unpack(">H", raw)]
    check(all(n == SILENT or 0 <= n <= 48200 for n in ticks), "outside time span")
    ctrl = {i: q for (i, x, _, _), q in zip(rows, ticks, strict=True) if x is None}
    check(
        sorted(k for k, v in ctrl.items() if v != SILENT) == r["alarms"],
        "wrong controls",
    )
    cells = []
    for f in (1, 0.5):
        for i in CONTROL:
            totals = Counter()
            for (block, x, light, j), q in zip(rows, ticks, strict=True):
                if i != block or f != light:
                    continue
                label, same, near, ambiguous = classify(q, ctrl[i], x)
                check((label == "hit") == bool(masks[f][j]), "changed localization")
                totals[label] += 1
                totals[label, "same"] += same
                totals[label, "near"] += near
                totals["possible"] += ambiguous
                totals["clear"] += label == "hit" and not ambiguous
            outcomes = {
                label: dict(
                    count=totals[label],
                    same=totals[label, "same"],
                    within100ms=totals[label, "near"],
                )
                for label in OUTCOMES
            }
            cells.append(
                dict(
                    window=i,
                    fraction=f,
                    control_would_hit=totals["possible"],
                    hits_outside_control=totals["clear"],
                    outcomes=outcomes,
                )
            )
    return dict(
        protocol_sha256=PROTOCOL,
        mask_sha256=RESULT,
        peaks_sha256=sha256(raw).hexdigest(),
        action="ABSTAIN",
        field_credit=False,
        blocks=cells,
    )


def recover(r):
    import trial

    rows = schedule()
    check(trial.draws() == rows, "different schedules")
    reference = replay(controls(), verify(r), r["alarms"])
    samples = trial.blocks(False)
    replies = trial.infer(trial.stream(samples, trial.read(2)[1][1.0], rows))
    return pack(rows, replies, reference)


def verify_published(r, data):
    check(sha256(data).hexdigest() == SCANS, "different centers or order")
    summary = encode(summarize(r, data))
    check(sha256(summary).hexdigest() == SUMMARY, "different coincidences")
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", action="store_true")
    opts = cli.parse_args()
    check(pin(ROOT / "centers.md") == PROTOCOL, "different plan")
    r = published((ROOT / "result.json").read_bytes())
    file = ROOT / "peaks.b64"
    if opts.raw:
        check(published((WORK / "result.json").read_bytes()) == r, "fresh run changed")
        data = recover(r)
    else:
        data = base64.b64decode(file.read_bytes().rstrip(b"\n"), validate=True)
    summary = verify_published(r, data)
    check(
        file.read_bytes() == base64.b64encode(data) + b"\n",
        "changed relative peak times",
    )
    check((ROOT / "centers.json").read_bytes() == summary, "changed coincidence table")
    print("PASS all control and injection centers, field ABSTAIN")


if __name__ == "__main__":
    main()
