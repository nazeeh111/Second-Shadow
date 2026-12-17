"""Blind trial producer. Publish only derived box positions on these two known records."""

import argparse
import base64
import zlib
from statistics import median
from struct import Struct

from . import motion as m
from .peaks import header, oracle, require, scanner

ROW = Struct("<6h")


def score_witness(signal, ans, interval):
    if ans[-1] < 0 or interval is None:
        return -1
    a, b, c, d, _ = ans
    lo, hi = min(b, d), max(a, c)
    threshold = median(signal) - 0.10
    return next(
        (
            i
            for i in m.full_frames(*interval)
            if lo <= i < hi and signal[i] >= threshold
        ),
        -1,
    )


def replay(fetch=None):
    pins = m.roots()
    print("Inputs", pins, flush=True)
    noise = m.traces(fetch)
    draws, order = m.schedule()
    trace = bytearray(m.TOTAL * ROW.size)
    require(
        len(order) == m.TOTAL == 92162 and sorted(order) == list(range(m.TOTAL)),
        "missing trial",
    )
    prefix = header(m.CLOCK)
    comparisons = 0
    with m.profile() as profile, scanner() as run:
        for k, index in enumerate(order, 1):
            y, interval, j = m.example(index, draws, noise, profile)
            resp = run(m.CLOCK, y, prefix)
            if interval is None or j % 32 == 0:
                comparisons += 1
                require(
                    resp == oracle(m.CLOCK, y), "different scan on record " + str(index)
                )
            h = score_witness(y, resp, interval)
            ROW.pack_into(trace, index * ROW.size, *resp, h)
            if k % 5000 == 0:
                print("Completed", k, "of", m.TOTAL, flush=True)
    require(comparisons == 4866, "second-reader subset")
    print("Reference scans", comparisons, "Replay SHA256", m.digest(trace), flush=True)
    return bytes(trace)


def decode(raw):
    require(raw.endswith(b"\n"), "record encoding")
    payload = base64.b64decode(raw[:-1], validate=True)
    z = zlib.decompressobj()
    block = z.decompress(payload, m.TOTAL * ROW.size + 1)
    require(
        z.eof
        and not z.unused_data
        and not z.unconsumed_tail
        and len(block) == m.TOTAL * ROW.size,
        "record length",
    )
    return block


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", choices=("nasa", "mirror", "github"))
    p.add_argument("--check", action="store_true")
    opt = p.parse_args()
    result = replay(opt.fetch)
    dest = m.WORK / "positions.b64"
    if dest.exists():
        require(decode(dest.read_bytes()) == result, "first output differs")
    else:
        with dest.open("xb") as f:
            f.write(base64.b64encode(zlib.compress(result, 9)) + b"\n")
    if opt.check:
        require(
            decode((m.HERE / "positions.b64").read_bytes()) == result,
            "published locations differ",
        )
    print("No field credit. Results stay separate from the frozen analysis.")


if __name__ == "__main__":
    main()
