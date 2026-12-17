"""Replay the two recorded optical tables through one unchanged detector.

Use no locally compiled diffraction table for this comparison. The two inputs
are synthetic dimensionless-deficit primitives sampled every 250 microseconds.
"""

import argparse
import base64
import json
import struct
import zlib
from fractions import Fraction
from itertools import accumulate
from statistics import median

from dips.disc.optics import Profile

from . import audit, compare_ports, measure, motion, peaks
from .audit import HERE, digest, need

TABLES = {
    "linux": "b05dff98ecbe608de58b997787ab2f05a5d0d052e9f80276c17314b5baf77b2e",
    "macos": "442d1241a3c49bd67ad378a942020f1e5496e684520b34b28a0c9f72c080baaf",
}
DELTA = "d86e054fb2d90e8907a887380acd20aff1bc76fc7f82aec5cb455ac616ffec95"
FOCUS = 73993


def profile(key, encoded=None):
    if encoded is None:
        encoded = (HERE / (key + "-profile.b64")).read_bytes()
    need(1 <= len(encoded) <= 100000 and encoded.endswith(b"\n"), "profile length")
    binary = base64.b64decode(encoded[:-1], validate=True)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(binary, 64009)
    need(
        decoder.eof
        and not decoder.unused_data
        and not decoder.unconsumed_tail
        and len(raw) == 64008
        and digest(raw) == TABLES[key],
        "profile checksum",
    )
    return Profile(struct.unpack("<8001d", raw), 2)


def streams():
    need(motion.roots() == audit.INPUTS, "changed raw replay")
    native = audit.decode((HERE / "positions.b64").read_bytes())
    buf = measure.decode(compare_ports.APPLE.read_bytes())
    need(digest(buf) == compare_ports.ARM, "different macOS replay")
    arm = list(measure.ROW.iter_unpack(buf))
    changes = compare_ports.different(native, arm)
    need(
        len(arm) == len(native) == audit.COUNT
        and len(changes) == 38
        and digest(audit.render(changes)) == DELTA,
        "support differences",
    )
    return {"linux": native, "macos": arm}, changes


def compare(data, changes):
    original = json.loads((HERE / "results.json").read_bytes())
    need(
        original["decoded_sha256"] == audit.DIGEST and not original["field_credit"],
        "scope",
    )
    draws = audit.draws()
    alternate = data["macos"]
    need(data["linux"][:2050] == alternate[:2050], "control drift")
    outcome = []
    cells = set()
    for pos, a, b in changes:
        ix = (pos - 2050) // audit.N
        cells.add(ix)
        model, _, side, _ = motion.CELLS[ix]
        need(
            model == "optical" and side < 0 and a[:2] != b[:2] and a[4:] == b[4:],
            "unexpected change",
        )
    # The unchanged cells and both sets of controls have byte-identical input
    # rows. Recount every changed cell including its corresponding controls.
    for ix in sorted(cells):
        model, q, side, gap = motion.CELLS[ix]
        low = 2 + (q - 1) * audit.N
        controls = [(r, audit.inspect(r)) for r in alternate[low : low + audit.N]]
        start = 2050 + ix * audit.N
        expected = original["cells"][ix]
        for key, rows in data.items():
            answer = audit.cell(
                rows[start : start + audit.N], controls, draws, model, q, side, gap
            )
            if key == "linux":
                need(answer == expected, "changed Linux summary")
            else:
                for k, v in answer.items():
                    if v != expected[k]:
                        outcome.append((ix, k, expected[k], v))
    need(outcome == [(70, "joint", 957, 956)], "outcome drift")
    joint = []
    for pos, a, b in changes:
        ix, j = divmod(pos - 2050, audit.N)
        _, _, side, gap = motion.CELLS[ix]
        _, primary = draws[j]
        satellite, l, r = audit.geometry(primary, side, gap)
        old, new = (
            audit.paired(audit.inspect(row, (l, r)), primary, satellite)
            for row in (a, b)
        )
        if old != new:
            joint.append((pos, j, old, new))
    need(joint == [(FOCUS, 263, True, False)], "different threshold crossing")
    print(
        len(changes),
        "different response rows in",
        len(cells),
        "cells. Count changes",
        outcome,
    )
    print("All 88 credits and all 90 bounds unchanged. No field credit.")


def explain(key, y, pair):
    """Compare the two competing 104-sample boxes on a single trace."""
    level = median(y)
    sums = list(accumulate((level - x for x in y), initial=0.0))
    exact = []
    serial = []
    for a, b in pair:
        need(b - a == 104, "different width")
        serial.append((sums[b] - sums[a]).hex())
        exact.append(sum((Fraction(level) - Fraction(x) for x in y[a:b]), Fraction()))
    endpoint = "0x1.1986f500f9e22p+5"
    need(
        serial == [endpoint if key == "linux" else "0x1.1986f500f9e21p+5", endpoint]
        and exact[0] - exact[1] == -Fraction(1, 2**53),
        "different rounding behavior",
    )
    print(
        key,
        "row",
        FOCUS,
        "deficit sums",
        serial,
        "exact difference",
        exact[0] - exact[1],
    )


def replay(key, data, changes, mode, fetch, every=False):
    draws, order = motion.schedule()
    need(
        draws == audit.draws() and sorted(order) == list(range(audit.COUNT)),
        "placement schedule",
    )
    changed = {pos for pos, _, _ in changes}
    curve = profile(key)
    noise = motion.traces(fetch)
    prefix = peaks.header(motion.CLOCK)
    restored = checked = 0
    with peaks.scanner() as run:
        for pos in order:
            if mode == "changed" and pos not in changed:
                continue
            y, gap, j = motion.example(pos, draws, noise, curve)
            response = run(motion.CLOCK, y, prefix)
            if every or gap is None or j % 32 == 0 or pos in changed:
                need(
                    response == peaks.oracle(motion.CLOCK, y),
                    "scanner disagree " + str(pos),
                )
                checked += 1
            row = (*response, measure.score_witness(y, response, gap))
            need(row == data[key][pos], "position differs at " + str(pos))
            restored += 1
            if pos == FOCUS:
                explain(key, y, [data[name][pos][:2] for name in ("linux", "macos")])
            if restored % 10000 == 0:
                print(key, restored, flush=True)
    need(
        restored == (len(changes) if mode == "changed" else audit.COUNT),
        "incomplete replay",
    )
    need(
        checked == restored if every or mode == "changed" else checked >= 4866,
        "reference scans",
    )
    print(
        key,
        restored,
        "raw replays and",
        checked,
        "reference responses verified.",
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", choices=("changed", "all"))
    p.add_argument("--profile", choices=(*TABLES, "both"), default="both")
    p.add_argument(
        "--every",
        action="store_true",
        help="check the reference scanner on every raw response",
    )
    p.add_argument("--fetch", choices=("nasa", "mirror", "github"))
    args = p.parse_args()
    need(args.raw or not (args.fetch or args.every), "raw replay required")
    data, changes = streams()
    compare(data, changes)
    curves = [profile(key).data for key in TABLES]
    print(
        "Maximum absolute profile difference",
        max(abs(a - b) for a, b in zip(*curves, strict=True)),
    )
    if args.raw:
        labels = list(TABLES) if args.profile == "both" else [args.profile]
        for key in labels:
            replay(key, data, changes, args.raw, args.fetch, args.every)


if __name__ == "__main__":
    main()
