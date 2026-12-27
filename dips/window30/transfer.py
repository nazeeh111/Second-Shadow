"""Run only the two public development populations through the blind detector."""

import argparse
import base64
import json
import zlib
from array import array
from hashlib import sha256
from pathlib import Path

from dips.sweep import veto
from dips.sweep.source import need

from . import blind, delays, independent, inputs


def canonical(data):
    return (
        json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("ascii")


def summarize(truth, traces, step, baseline):
    totals = {k: [0, 0, 0, 0, 0] for k in blind.CONDITIONS}
    seen = set()
    for (block, at, condition, index), tags in zip(truth, traces, strict=True):
        info = baseline[str(block)]["screen"]
        need(
            tags == sorted(set(tags))
            and all(
                type(t) is int and 0 < t < delays.SPAN and t % step == step // 2
                for t in tags
            ),
            "tag list",
        )
        if condition is None:
            need(block not in seen and tags == info["blank_tags_us"], "control differs")
            seen.add(block)
            continue
        _, _, h, d = condition
        row = totals[condition]
        holes = info["fractions_by_denominator"][str(d)]["samples"][str(h)]["gaps"]
        certified = not any(
            a < at < b or (ia and at == a) or (ib and at == b) for a, b, ia, ib in holes
        )
        hit = any(abs(z - at) <= 100000 for z in tags)
        need(hit or not certified, "draw contradicts coverage certificate")
        row[0 if hit else (1 if tags else 2)] += 1
        row[3] += certified
        row[4] += any(abs(z - at) <= 100000 for z in info["blank_tags_us"])
    need({str(k) for k in seen} == set(baseline), "missing controls")
    rows = []
    for key, (hits, other, silent, guaranteed, prior) in totals.items():
        need(hits + other + silent == blind.N, "trial denominator")
        rows.append(
            {
                "profile": key[0],
                "speed_pct": key[1],
                "lag_us": key[2],
                "denominator": key[3],
                "matched": hits,
                "late_or_elsewhere": other,
                "silent": silent,
                "guaranteed_draws": guaranteed,
                "blank_already_on_time": prior,
                "lower_ppm": blind.lower(hits),
            }
        )
    return rows


def run(source, folder, fetch=False):
    step, blocks, meta = inputs.read(source, fetch)
    times = list(range(step // 2, delays.SPAN, step))
    baseline = {}
    for b, y in blocks.items():
        screen = delays.decision(times, y, 0)
        independent.verify(times, y, screen)
        baseline[str(b)] = {
            "scaled_sha256": sha256(canonical(y)).hexdigest(),
            "screen": screen,
        }
        print(
            source,
            b,
            "window",
            screen["status"],
            "limits",
            [d["limit_us"] for d in screen["fractions_by_denominator"].values()],
            flush=True,
        )

    need(blocks, "no eligible blocks, withhold")
    jobs = blind.placements(source, sorted(blocks))
    traces = []
    signals = {k: array("q", v) for k, v in blocks.items()}
    with blind.detector(step, folder) as (submit, stream):
        for i, (block, x, condition, index) in enumerate(jobs):
            signal = blind.challenge(signals[block], step, x, condition)
            # Only the trace crosses the detector boundary.
            tags = submit(signal)
            if index == 0:
                repeat = [
                    z + times[0]
                    for z, q in veto.candidates(range(0, delays.SPAN, step), signal)
                    if q <= 0
                ]
                need(tags == repeat, "first draw detector disagreement")
            traces.append(tags)
            if (i + 1) % 4096 == 0:
                print(source, i + 1, "trials complete", flush=True)
        digest = stream.hexdigest()

    rows = summarize(jobs, traces, step, baseline)
    return {
        "schema": "window30-transfer-1",
        "plan": inputs.PLAN,
        "field": "ABSTAIN",
        "field_credit": False,
        "calibration": "archived_noise_synthetic_dips",
        "detector_sha256": sha256(
            (inputs.HERE / "contrast.cpp").read_bytes()
        ).hexdigest(),
        "stream_sha256": digest,
        "jobs_sha256": sha256(canonical(jobs)).hexdigest(),
        "inputs": meta,
        "windows": baseline,
        "results": rows,
        "answers": traces,
    }


def write_receipt(out, data):
    body = canonical(data)
    compressed = zlib.compress(body, 9)
    if not out.exists():
        out.parent.mkdir(exist_ok=True, parents=True)
        with out.open("xb") as f:
            f.write(compressed)
    need(zlib.decompress(out.read_bytes()) == body, "existing receipt changed")
    print(
        "window30",
        data["inputs"]["source"],
        len(body),
        len(compressed),
        sha256(body).hexdigest(),
        flush=True,
    )
    return compressed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=blind.SEEDS)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--dir", type=Path, default=Path(".work/window30"))
    parser.add_argument(
        "--emit",
        action="store_true",
        help="emit only public archival tag responses and aggregate results",
    )
    args = parser.parse_args()
    folder = args.dir / args.source
    result = run(args.source, folder, args.fetch)
    payload = write_receipt(folder / "receipt.json.z", result)
    if args.emit:
        # Emit only the two fixed, public datasets. No private input mode.
        text = base64.b64encode(payload).decode("ascii")
        for i in range(0, len(text), 2400):
            print("SS30", args.source, i // 2400, text[i : i + 2400])
        print("SS30END", args.source, sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
