"""Recover denominators, pairings and confidence limits from relative centers alone."""

import argparse
import base64
import hashlib
import json
import math
import random
import struct
import sys
import zlib
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .maskcheck import inventory, require, sha

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work/nights"
COUNT = 49239
N = 4096
D = 1_000_000
FAMILY = 60


def satisfies(u, k, n, cells):
    """Exact P_u(X>=k) <= 1/(20*cells). Bound the remaining discrete tail."""
    if not u:
        return k > 0
    if u == D or k == 0:
        return False
    # E[X] <= (k-1) + (n-k+1) P(X >= k).
    if (n * u - (k - 1) * D) * 20 * cells > (n - k + 1) * D:
        return False
    cutoff = D**n // (20 * cells)
    term = math.comb(n, k) * u**k * (D - u) ** (n - k)
    total = term
    for i in range(k, n):
        if total > cutoff:
            return False
        a = (n - i) * u
        b = (i + 1) * (D - u)
        # The successive mass ratios decrease. When a/b<1,
        # omitted mass is at most term*a/(b-a).
        if a < b and term * a <= (cutoff - total) * (b - a):
            return True
        term = term * a // b
        total += term
    return total <= cutoff


@lru_cache(None)
def lower(k, n=N, cells=FAMILY):
    require(
        all(type(x) is int for x in (n, k, cells))
        and 0 <= k <= n
        and n > 0
        and cells > 0,
        "binomial counts",
    )
    if k == 0:
        return 0
    a, b = 0, D
    while b - a > 1:
        u = (a + b) // 2
        if satisfies(u, k, n, cells):
            a = u
        else:
            b = u
    return a


def decode(encoded):
    require(len(encoded) <= 550_000 and encoded.endswith(b"\n"), "encoded length")
    payload = base64.b64decode(encoded[:-1], validate=True)
    require(base64.b64encode(payload) == encoded[:-1], "encoding")
    stream = zlib.decompressobj()
    data = stream.decompress(payload, COUNT * 8 + 1)
    require(
        stream.eof
        and not stream.unused_data
        and not stream.unconsumed_tail
        and len(data) == COUNT * 8,
        "response length",
    )
    return data


def check(pair, span, withheld):
    first, second = pair
    if withheld:
        require(pair == (-2, -2), "scored withheld recording")
    else:
        require(first == -1 or 0 <= first <= 2 * span, "first center out of range")
        require(
            second == -1
            or first >= 0
            and 0 <= second <= 2 * span
            and abs(second - first) >= 600000,
            "second center out of range",
        )
    return pair


def rank(pair, target):
    if pair[0] == -1:
        return "quiet"
    for label, x in zip(("first", "second"), pair, strict=True):
        if x >= 0 and abs(x - 2 * target) <= 200000:
            return label
    return "off_time"


def summarize(tally):
    first = tally["first"]
    second = tally["second"]
    quiet = tally["quiet"]
    wrong = tally["off_time"]
    require(first + second + quiet + wrong == N, "missing trial")
    credited = first - tally["veto_first"]
    rescue = second - tally["veto_second"]
    require(0 <= credited <= first and 0 <= rescue <= second, "invalid control counts")
    return {
        "n": N,
        "first": first,
        "second_only": second,
        "off_time_only": wrong,
        "quiet": quiet,
        "control_matches": tally["control"],
        "veto_first": tally["veto_first"],
        "veto_second": tally["veto_second"],
        "credited_first": credited,
        "credited_either": credited + rescue,
        "credited_rescues": rescue,
        "reject_if_silent": quiet,
        "reject_if_first_wrong_or_absent": N - first,
        "reject_if_neither_matches": quiet + wrong,
        "lower_first_ppm": lower(credited),
        "lower_either_ppm": lower(credited + rescue),
        "lower_rescue_ppm": lower(rescue),
        "upper_quiet_ppm": D - lower(N - quiet),
        "upper_off_time_ppm": D - lower(N - wrong),
    }


def keyed(t, pairs, ctrl):
    blank = rank(ctrl, t) in ("first", "second")
    require(len(pairs) == 2, "pair count")
    for q, ans in enumerate(pairs, 1):
        result = rank(ans, t)
        v = Counter({result: 1, "control": int(blank)})
        if blank and result in ("first", "second"):
            v["veto_" + result] = 1
        yield q, v


def pins():
    data = (HERE / "lock.json").read_bytes()
    obj = json.loads(data)
    require(obj["protocol"] == "six-tables-v1", "lock")
    for name, seal in obj["files"].items():
        require(
            name.startswith("dips/")
            and ".." not in name
            and hashlib.sha256((HERE.parents[1] / name).read_bytes()).hexdigest()
            == seal,
            "input mismatch " + name,
        )
    return sha(data)


def score(encoded, meta):
    require(sys.version_info[:2] == (3, 14), "use the registered generator")
    masks, _ = inventory()
    raw = decode(encoded)
    require(
        meta["decoded_sha256"] == sha(raw)
        and meta["lock"] == pins()
        and meta["field_credit"] is False
        and meta["records"] == COUNT,
        "wrong run or disclosure",
    )
    late = meta["late"]
    require(isinstance(late, dict) and set(late) <= set(masks), "unlisted late failure")
    rows = list(struct.iter_unpack("<ii", raw))
    prng = random.Random(39_620_261_217_11)
    cursor = 0
    references = 0
    retained = {}
    for k in sorted(masks):
        blocks = {v[0]: v[3] for v in masks[k]["eligible"]}
        if not blocks:
            require(k not in late, "failure on unselected table")
            retained[k] = {"state": "no eligible block"}
            continue
        indices = sorted(blocks)
        held = k in late
        if held:
            invalid = late[k]
            codes = ("median", "unreadable", "invalid", "range")
            require(
                invalid
                and len({i for i, _ in invalid}) == len(invalid)
                and all(i in blocks and code in codes for i, code in invalid),
                "late failure record",
            )
        else:
            references += len(blocks) + 128
        controls = {}
        for i in indices:
            controls[i] = check(rows[cursor], blocks[i], held)
            cursor += 1
        counters = {1: Counter(), 2: Counter()}
        for _ in range(N):
            block = indices[prng.randrange(len(indices))]
            center = 3_000_000 + prng.randrange(235_000_000)
            pair = [
                check(row, blocks[block], held) for row in rows[cursor : cursor + 2]
            ]
            cursor += 2
            if not held:
                for q, addition in keyed(center, pair, controls[block]):
                    counters[q].update(addition)
        if held:
            retained[k] = {"state": "normalization failed", "failures": invalid}
        else:
            first = sum(x >= 0 for x, _ in controls.values())
            second = sum(y >= 0 for _, y in controls.values())
            retained[k] = {
                "state": "conditional replay",
                "blocks": len(controls),
                "blank_first": first,
                "blank_extra": second,
                "reviews": first + second,
                "full": summarize(counters[1]),
                "half": summarize(counters[2]),
            }
    schedule = list(range(COUNT))
    prng.shuffle(schedule)
    sequence = b"".join(
        i.to_bytes(4, "little") for i in schedule if rows[i] != (-2, -2)
    )
    require(sha(sequence) == meta["dispatch_sha256"], "different dispatch order")
    require(
        cursor == COUNT and references == meta["reference_scans"],
        "incomplete response set",
    )
    return {
        "records": COUNT,
        "planned_injections": 49152,
        "planned_controls": 87,
        "targets": FAMILY,
        "conditional_only": True,
        "field_exclusions": 0,
        "field_false_exclusion_rate": None,
        "verdict": "ABSTAIN",
        "decoded_sha256": sha(raw),
        "tables": retained,
    }


def render(result):
    return (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("ascii")


def commitment(record, summary):
    return sha(b"six-tables-v1\0" + record + b"\0" + summary)


def disclose(first, record, out, blob):
    require(
        first == commitment(record, out), "withhold results, independent run differs"
    )
    meta = json.loads(record)
    require(meta["decoded_sha256"] == sha(decode(blob)), "changed positions")
    print("NIGHTS-REPLAY", json.dumps(meta, sort_keys=True, separators=(",", ":")))
    encoded = blob[:-1].decode("ascii")
    for offset in range(0, len(encoded), 2048):
        print("NIGHTS-BYTES", offset, encoded[offset : offset + 2048])
    print("NIGHTS-ENCODED", len(encoded), sha(blob))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--work",
        action="store_true",
        help="compute a fresh summary in the ignored run folder",
    )
    p.add_argument(
        "--confirm",
        help="require the original public commitment before printing results",
    )
    args = p.parse_args()
    working = args.work
    require(args.confirm is None or working, "confirmation needs an isolated replay")
    folder = WORK if working else HERE
    record = (folder / "replay.json").read_bytes()
    meta = json.loads(record)
    require(render(meta) == record, "metadata spelling")
    summary = score((folder / "centers.b64").read_bytes(), meta)
    out = render(summary)
    path = folder / "results.json"
    if working and not path.exists():
        with path.open("xb") as f:
            f.write(out)
    require(path.read_bytes() == out, "changed counts or intervals")
    print("NIGHTS-SEAL", commitment(record, out))
    if working:
        if args.confirm is None:
            return
        disclose(args.confirm, record, out, (folder / "centers.b64").read_bytes())
    print("NIGHTS-RESULT", sha(out))
    for k, v in summary["tables"].items():
        print("NIGHT", k, json.dumps(v, separators=(",", ":"), sort_keys=True))
    print("Verified all 49,239 scheduled records. No field exclusions.")


if __name__ == "__main__":
    main()
