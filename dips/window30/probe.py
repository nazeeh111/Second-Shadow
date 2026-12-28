"""Compare an independent browser calculation against two Python readers.

Runs offline on synthetic clips by default. The optional archival exercise
uses the known public records only. Never pass a private recording here.
"""

import argparse
import json
import subprocess
from pathlib import Path

from . import audit, camera, delays, inputs


def call(record, shared, lag):
    # Anonymous pipe only. No test data files, arguments or log messages.
    proc = subprocess.run(
        ["node", str(Path(__file__).with_name("probe.cjs"))],
        input=json.dumps(
            [delays.least_drop(), record.decode("utf-8"), shared, lag]
        ).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(proc.stdout)


def compare(record, shared=0, lag=125000):
    expected = camera.inspect(record, shared, lag)
    if not expected.pop("independent_check") or expected.pop("plan") != camera.PLAN:
        raise ValueError("unverified clip")
    actual = call(record, shared, lag)
    if audit.packed(actual) != audit.packed(expected):
        keys = [k for k in expected if expected[k] != actual.get(k)]
        raise ValueError(f"disagreement in {keys}")
    print(len(record), "bytes", actual["status"], "at", lag, "us", flush=True)
    return actual


def synthetic(late=False, padded=False):
    rows = [",".join(camera.TEST.COLUMNS)]
    # Nontrivial rational scale, decimal exponents, odd exposures, and
    # a proven common offset with independent residual jitter.
    step = 24000 if padded else 25000
    for i, mid in enumerate(range(step // 2 - step * padded, 330000000 + step * padded, step)):
        d = 22991 if padded else 25000
        error = 510 if padded else 0
        value = "+1.0125e+3" if i % 7 else "990.500"
        if late and 310000000 < mid < 310200000:
            value = "200"
        rows.append(f"{mid},{d},{error},{value},.1900e2,ok")
    return ("\ufeff" + "\r\n".join(rows) + "\r\n").encode()


def negative():
    s = synthetic()
    for a, b in (
        (b",ok", b",cloud"),
        (b"12500,", b"12499,"),
        (b"25000,0", b"25000,1"),
        (b"990.500", b"189.999999999999999999999999"),
        (b"990.500", b"9e99999999999999999"),
        (b"990.500", b"-1"),
        (b"990.500", b"NaN"),
        (b".1900e2", b"0"),
        (b"\r\n", b"\r\n\r\n"),
    ):
        damaged = s.replace(a, b, 1)
        try:
            camera.parse(damaged, 0)
        except (ValueError, ArithmeticError, camera.TEST.Ineligible):
            pass
        else:
            raise ValueError("expected camera rejection")
        if call(damaged, 0, 125000) != {"status": "WITHHOLD"}:
            raise ValueError("browser accepted damaged recording")
    print("Both readers rejected nine damaged or ambiguous recordings.")


def archives(source, fetch):
    step, blocks, _ = inputs.read(source, fetch)
    recorded = audit.decode((inputs.HERE / (source + ".json.z")).read_bytes())
    audit.validate(recorded, source)
    for key, values in blocks.items():
        expected = recorded["windows"][str(key)]["screen"]
        body = json.dumps([delays.least_drop(), step, list(values)]).encode()
        result = subprocess.run(
            ["node", str(inputs.HERE / "probe.cjs"), "--archive"],
            input=body,
            stdout=subprocess.PIPE,
            check=True,
        )
        if audit.packed(json.loads(result.stdout)) != audit.packed(expected):
            raise ValueError("archive arithmetic disagrees")
        print(source, key, "all summary fields and gap endpoints confirmed")
        if source == "fgs":
            # Exercise the six-column parser with known Hubble noise on the
            # admitted fixture clock. Sigma and clock are test assumptions.
            rows = [",".join(camera.TEST.COLUMNS)]
            for i, f in enumerate(values):
                rows.append(f"{12500 + i * step},{step},0,{f},{f}e-1,ok")
            private_path = compare(("\n".join(rows) + "\n").encode())
            if private_path["blank_tags_us"] != expected["blank_tags_us"]:
                raise ValueError("unmatched blank triggers")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive", choices=audit.SOURCES)
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()
    if args.archive:
        archives(args.archive, args.fetch)
    else:
        compare(synthetic())
        compare(synthetic(late=True), lag=91919)
        compare(synthetic(padded=True), shared=500, lag=0)
        negative()


if __name__ == "__main__":
    main()
