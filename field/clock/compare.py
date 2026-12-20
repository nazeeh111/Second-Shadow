"""Compare two timing readers using manufactured logs and optional public counter flags."""

import argparse
import csv
import hashlib
import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import planner
from field import frames
from regional import clip

from .build import HERE, ROOT, metadata

HEADER = ",".join(frames.COLUMNS)
DATE = datetime(2026, 12, 21, tzinfo=UTC)
MODES = {"de": (2160, 241, "A-89"), "us": (2490, 315, "LOCAL")}


def text(
    mode,
    example="quiet",
    *,
    step=25000,
    exposure=24000,
    shared=3000,
    jitter=0,
    offset=0,
    count=None,
    quality=None,
    name=None,
):
    begin, seconds, key = MODES[mode]
    origin = DATE + timedelta(seconds=begin, microseconds=offset)
    n = count if count is not None else seconds * 1000000 // step + 1
    digits = "milliseconds" if step % 1000 == offset % 1000 == 0 else "microseconds"
    rows = [HEADER]
    for i in range(n):
        epoch = (
            (origin + timedelta(microseconds=i * step))
            .isoformat(timespec=digits)
            .replace("+00:00", "Z")
        )
        if i == 4800 and example == "missing":
            continue
        var = 1 if example == "jitter" else jitter
        flag = (
            ("cloud" if i == 4800 and example == "cloud" else "ok")
            if quality is None
            else quality[i]
        )
        rows.append(
            f"{name or key},{i},{epoch},{exposure},{exposure},{shared},{var},{flag}"
        )
    return ("\n".join(rows) + "\n").encode()


def examples(mode):
    for variant in ("quiet", "jitter", "missing", "cloud"):
        yield variant, text(mode, variant), variant
    good = text(mode)
    # Half-integer endpoints, threshold duty, common shifts and residuals.
    for label, args in (
        (
            "odd",
            {
                "step": 24001,
                "exposure": 22559,
                "shared": 4999,
                "jitter": 1,
                "offset": -2040,
            },
        ),
        ("clock", {"shared": 5001}),
        ("threshold", {"exposure": 22500}),
        ("below", {"exposure": 22499}),
        ("overlap", {"exposure": 24001, "step": 24000}),
        ("residual", {"step": 24500, "exposure": 23999, "shared": 4750, "jitter": 250}),
        ("endpoint", {"shared": 0, "offset": -12500}),
        ("late", {"offset": 9001}),
        ("first", {"offset": 9000}),
        ("wide", {"exposure": 25001}),
    ):
        yield label, text(mode, **args), None
    yield "blank", (HEADER + "\n").encode(), None
    yield (
        "quoted",
        b"\xef\xbb\xbf" + good.replace(b"\n", b"\r\n").replace(b",ok", b',"ok"'),
        None,
    )
    yield (
        "partial_flag",
        HEADER.encode() + b"\n" + MODES[mode][2].encode() + b",,,,,,,missing\n",
        None,
    )
    yield "leap", good.replace(b"2026-12-21", b"2024-02-29", 1), None
    yield "big", good.replace(b",0,2026", b",999999999999999999,2026", 1), None
    yield "shared", good.replace(b",3000,0,", b",3001,0,", 1), None
    for label, changed in (
        ("invalid-date", good.replace(b"2026-12-21", b"2026-02-29", 1)),
        ("wrong-zone", good.replace(b"Z,", b"+00:00,", 1)),
        ("unknown", good.replace(b",ok\n", b",good\n", 1)),
        ("unknown-id", good.replace(MODES[mode][2].encode() + b",0,", b"other,0,", 1)),
        ("extra", good.replace(b",ok\n", b",ok,more\n", 1)),
        ("empty", b""),
        ("bad-utf", good[:80] + b"\xff"),
        ("quote", good.replace(b",ok\n", b',"ok\n', 1)),
    ):
        yield label, changed, None
    if mode == "de":
        a, b = good.splitlines(), text(mode, "cloud", name="B-89").splitlines()
        mixed = [a[0]]
        for row, other in zip(a[1:], b[1:], strict=True):
            mixed.extend((row, other))
        yield "interleaved", b"\n".join(mixed), None


def telemetry_example(mode, channels):
    length = MODES[mode][1] * 40
    for start in range(0, len(channels[0]) - length + 1, length):
        flags = []
        for i in range(start, start + length):
            row = [ch[i] for ch in channels]
            flags.append(
                "ok"
                if all(0 <= n <= 65535 for n in row) and sum(row) > 0
                else "unknown"
            )
        yield (
            str(start // length),
            text(
                mode,
                exposure=25000,
                shared=0,
                offset=12500,
                count=length,
                quality=flags,
            ),
            None,
        )


def reference(path, mode):
    try:
        if mode == "us":
            return clip.check(path)
        stamp, clips = frames.load(path)
        return {
            **frames.summary(clips),
            "log_commitment": stamp,
            "scope": "timing only",
        }
    except (csv.Error, UnicodeError, ValueError, planner.ReturnError):
        return None


def compare(root, mode, cases):
    expect = []
    names = []
    report = {}
    for name, raw, example in cases:
        dest = root / (mode + "-" + name + ".csv")
        with dest.open("xb") as stream:
            stream.write(raw)
        names.append([mode, dest.name, example])
        value = reference(dest, mode)
        expect.append(value)
        if value is None:
            report[name] = "invalid"
        else:
            report[name] = (
                "pass"
                if value.get("timing_pass", value.get("usable_timing_only"))
                else "withhold"
            )
    run = subprocess.run(
        ["node", str(HERE / "compare.cjs"), str(root / "public.json")],
        input=json.dumps(names).encode(),
        stdout=subprocess.PIPE,
        check=True,
        timeout=1800,
    )
    found = json.loads(run.stdout)
    for i, (a, b) in enumerate(zip(expect, found, strict=True)):
        if a != b:
            raise ValueError((names[i], a, b))
    print(mode, len(names), "responses matched, including commitments", flush=True)
    return {
        "inputs": len(names),
        "outcomes": report,
        "comparison_sha256": hashlib.sha256(
            json.dumps(found, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--telemetry", action="store_true")
    parser.add_argument("--record", action="store_true")
    opts = parser.parse_args()
    scope = {
        "field": "ABSTAIN",
        "field_credit": False,
        "time_source": "simulated",
        "rates_estimated": False,
    }
    if opts.telemetry:
        from dips.forty import telemetry

        streams = telemetry.parse(telemetry.acquire(None))
        scope.update(
            counter_sha256=telemetry.DIGEST,
            data="archived HST counter range and sum flags only",
        )
        key = "public-flags"
    else:
        key = "controls"
        scope.update(data="generated regression cases")
    (ROOT / ".work").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as scratch:
        root = Path(scratch)
        (root / "public.json").write_text(json.dumps(metadata()))
        for mode in MODES:
            series = (
                telemetry_example(mode, streams) if opts.telemetry else examples(mode)
            )
            scope[mode] = compare(root, mode, series)
    data = (json.dumps(scope, indent=2, sort_keys=True) + "\n").encode()
    target = HERE / (key + ".json")
    if opts.record:
        with target.open("xb") as stream:
            stream.write(data)
    if data != target.read_bytes():
        raise ValueError("different cross-check")
    print(key, hashlib.sha256(data).hexdigest(), "simulated clocks only")


if __name__ == "__main__":
    main()
