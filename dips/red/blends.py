"""Run the frozen eight-way dilution test or verify its released relative centers."""

import argparse
import base64
import ctypes as ct
import json
import math
import struct
import subprocess
from collections import Counter
from hashlib import sha256
from random import Random

import centers
from check import (
    CONTROL,
    CTIO,
    ROOT,
    WORK,
    N,
    check,
    controls,
    lower_ok,
    pin,
    selection,
)

SEED = 39620261221
OUTCOME = "253da1cd0e4dfaa6aa861e5beaa05898115829b6f15644a8dc9fcddb73b159bb"
PLAN = "5dd98d69eaaa9af67cc68ec518b907d87f3776b84aa8f1d267c4b26723b1a405"
REGION = "6f77c6c4e3a680206188f26f6a319bb570a297e94098ae04e40c037f4cdfda3f"
PAIR = "32321e131e74f8041bea04cbe818c87bf803fc2393e6f028cc436e0abddd9fa0"
LABELS = (
    "full",
    "bright1",
    "bright3",
    "bright10",
    "extra1",
    "half",
    "faint1",
    "faint3",
)
SEAL = {
    "red/blends.md": PLAN,
    "red/trial.py": "c36997daf2d9a6bc170f1b5cc12e410d95c447fbe7d852e1b1558ef53e8322e4",
    "red/verify.c": "18a5e4cd7783773753526293112d45a6d5081778d036f41e9f725bba25324e38",
    "red/centers.py": "00a7d6c42871928dc83665ff3a4a46f25ca6712f940627808b43366191a7d47a",
    "palomar/boxes.c": "a0fcc6f51986a6f702055ad3e9f23000aafaf4c83156f9aea5a7a0e1ca1ec3b1",
}


def fractions():
    import trial

    trial.proof()
    for name, h in SEAL.items():
        check(pin(ROOT.parent / name) == h, "changed method")
    a = ROOT.parents[1] / "field/regional.json"
    b = a.with_name("associations.json")
    check(pin(a) == REGION and pin(b) == PAIR, "changed aperture selection")
    layers = json.loads(a.read_bytes())["catalog_layers"]["dr4"]
    (r,) = [v for v in layers if v["probable_association"] is True]
    flux = {t["arcsec"]: t["other_over_target"] for t in r["aperture"]}
    q, s, t = flux[1], flux[3], flux[10]
    check(
        0 < q < s < t < 1 and json.loads(b.read_bytes())["stellar"]["g_ratio"] == q,
        "changed ratios",
    )
    return dict(
        zip(
            LABELS,
            (
                1.0,
                1 / (1 + q),
                1 / (1 + s),
                1 / (1 + t),
                1 / (1 + trial.DEPTH * q),
                0.5,
                q / (1 + q),
                q / (1 + s),
            ),
            strict=True,
        )
    )


def schedule():
    r = Random(SEED)
    rows = [(b, None, None, None) for b in CONTROL]
    for j in range(N):
        b = r.choice(CONTROL)
        t = r.uniform(3, 238)
        rows.extend((b, t, k, j) for k in LABELS)
    r.shuffle(rows)
    return rows


def independent(records, curve, rows, levels):
    check(pin(ROOT / "verify.c") == SEAL["red/verify.c"], "different code")
    windows = selection({CTIO: records[CTIO]})
    lib = WORK / "blends.so"
    subprocess.run(
        [
            "cc",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-std=c99",
            "-ffp-contract=off",
            "-O3",
            "-shared",
            "-fPIC",
            str(ROOT / "verify.c"),
            "-lm",
            "-o",
            str(lib),
        ],
        check=True,
    )
    fn = ct.CDLL(str(lib)).red
    seq = ct.POINTER(ct.c_double)
    fn.argtypes = [seq, seq, ct.c_double, ct.c_double]
    fn.restype = ct.c_double
    tab = (ct.c_double * 8001)(*curve.data)
    for b, t, key, _ in rows:
        y = fn(
            windows[b], tab, -1 if t is None else t, 0 if key is None else levels[key]
        )
        check(
            math.isfinite(y) and (0 <= y <= 241 or y == -1), "unavailable second result"
        )
        yield None if y == -1 else y


def collect(online=False):
    import trial

    levels = fractions()
    WORK.mkdir(exist_ok=True, parents=True)
    samples = trial.blocks(online)
    trial.build()
    profile = trial.read(2)[1][1.0]
    rows = schedule()
    requests = [(b, t, levels.get(k), j) for b, t, k, j in rows]
    replies = trial.infer(trial.stream(samples, profile, requests))
    matched = []
    for idx, (key, answer) in enumerate(replies, 1):
        check(requests[idx - 1] == key, "detector response order")
        matched.append((rows[idx - 1], answer))
        if not idx % 512:
            print("Blind replies", idx, flush=True)
    check(len(matched) == 8197, "response count")
    print("Checking all peak locations from the raw CTIO file", flush=True)
    return centers.pack(rows, matched, independent(controls(), profile, rows, levels))


def result(raw):
    import trial

    entries = schedule()
    check(len(raw) == 2 * len(entries) == 16394, "wrong number of centers")
    ticks = [a for (a,) in struct.iter_unpack(">H", raw)]
    check(all(k <= 48200 or k == centers.SILENT for k in ticks), "out of range")
    byblock = {
        b: q for (b, t, _, _), q in zip(entries, ticks, strict=True) if t is None
    }
    original = base64.b64decode(
        (ROOT / "peaks.b64").read_bytes().strip(), validate=True
    )
    check(sha256(original).hexdigest() == centers.SCANS, "control record changed")
    old = [i for (i,) in struct.iter_unpack(">H", original)]
    check(
        {
            b: q
            for (b, t, _, _), q in zip(centers.schedule(), old, strict=True)
            if t is None
        }
        == byblock,
        "control peak changed",
    )
    output = {}
    for k, f in fractions().items():
        c = Counter()
        detail = {str(b): [0, 0, 0] for b in CONTROL}
        for (b, t, key, j), q in zip(entries, ticks, strict=True):
            if key != k:
                continue
            state, same, near, ambiguous = centers.classify(q, byblock[b], t)
            clear = state == "hit" and not ambiguous
            c[state] += 1
            c["clear"] += clear
            c["would_hit"] += ambiguous
            c["same_peak"] += same
            c["off_center_repeat"] += same and state == "off_center"
            detail[str(b)][0] += 1
            detail[str(b)][1] += state == "hit"
            detail[str(b)][2] += clear
        check(c["hit"] + c["off_center"] + c["silent"] == N, "incomplete count")
        bounds = {v: trial.lower(c[v], N, 16) for v in ("hit", "clear")}
        check(all(lower_ok(c[v], q) for v, q in bounds.items()), "confidence rounding")
        output[k] = {
            "draws": N,
            "fraction": f,
            "counts": {
                name: c[name]
                for name in (
                    "hit",
                    "off_center",
                    "silent",
                    "clear",
                    "would_hit",
                    "same_peak",
                    "off_center_repeat",
                )
            },
            "lower_ppm": bounds,
            "block_n_hit_clear": detail,
        }
    return {
        "field_credit": False,
        "action": "ABSTAIN",
        "plan": PLAN,
        "regional": REGION,
        "pair": PAIR,
        "survey": trial.CAMPAIGN,
        "seed": SEED,
        "detector": trial.HASH,
        "schedule": sha256(centers.encode(entries)).hexdigest(),
        "ticks": sha256(raw).hexdigest(),
        "controls": {str(k): v for k, v in byblock.items()},
        "cases": output,
    }


def verify(raw):
    d = result(raw)
    check(sha256(centers.encode(d)).hexdigest() == OUTCOME, "outcome drift")
    check(
        (ROOT / "blends.json").read_bytes() == centers.encode(d)
        and (ROOT / "blends.b64").read_bytes() == base64.b64encode(raw) + b"\n",
        "different released challenge",
    )
    return d


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--raw", action="store_true")
    opts = parser.parse_args()
    if opts.raw or opts.fetch:
        raw = collect(opts.fetch)
        out = result(raw)
        print("BLEND_SHA256", sha256(centers.encode(out)).hexdigest())
        for i in range(0, len(raw), 1800):
            print(
                "BLEND_BLOCK",
                i,
                base64.b64encode(raw[i : i + 1800]).decode(),
                flush=True,
            )
        if (ROOT / "blends.json").exists():
            verify(raw)
    else:
        out = verify(
            base64.b64decode((ROOT / "blends.b64").read_bytes().strip(), validate=True)
        )
    for k in LABELS:
        row = out["cases"][k]
        print("Case", k, row["counts"], row["lower_ppm"])
    print("No field credit", out["action"])
