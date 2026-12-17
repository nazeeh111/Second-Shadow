"""Feed isolated software only the relative time vector and normalized samples."""

import argparse
import base64
import hashlib
import json
import math
import random
import struct
import sys
import zlib
from bisect import bisect_left, bisect_right
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from statistics import median
from xml.etree import ElementTree as ET

from dips.gaps import motion, peaks

from . import labels as src
from . import maskcheck as audit
from . import ranges

N = 4096
SEED = 3962026121711
PACK = struct.Struct("<ii")
SIZE = 49_239
REJECTED = (-2, -2)
need = audit.require


class InvalidSignal(ValueError):
    """Late failure. Do not replace this block or reduce the denominator."""


def schedule(masks):
    need(sys.version_info[:2] == (3, 14), "use the registered Python 3.14 generator")
    rng = random.Random(SEED)
    trials = []
    for key, entry in sorted(masks.items()):
        indices = [s[0] for s in entry["eligible"]]
        if not indices:
            continue
        trials.extend((key, i, None, 0, None) for i in indices)
        for j in range(N):
            i = rng.choice(indices)
            center = rng.randrange(3_000_000, 238_000_000)
            for denominator in (1, 2):
                trials.append((key, i, center, denominator, j))
    order = list(range(len(trials)))
    rng.shuffle(order)
    need(len(order) == SIZE and sorted(order) == list(range(SIZE)), "trial frame")
    return trials, order


def column(xml):
    cols = ET.fromstring(xml).findall(".//{*}Record_Character/{*}Field_Character")
    (signal,) = [x for x in cols if x.findtext("{*}field_number") == "4"]
    need(signal.findtext("{*}name").casefold() == "normalized signal", "flux label")
    start = int(signal.findtext("{*}field_location")) - 1
    end = start + int(signal.findtext("{*}field_length"))
    need(0 <= start < end <= 212, "flux offset")
    for off, stop, _ in audit.formats(xml).values():
        need(stop <= start or off >= end, "overlapping fields")
    special = {
        Decimal(s.text)
        for s in signal.findall("{*}Special_Constants/*")
        if s.text and not s.tag.split("}")[-1].startswith("valid_")
    }
    return start, end, special


def normalize(values, banned):
    y = []
    for item in values:
        try:
            x = Decimal(item.decode("ascii"))
        except (UnicodeError, InvalidOperation) as exc:
            raise InvalidSignal("unreadable") from exc
        if not x.is_finite() or x in banned or not math.isfinite(float(x)):
            raise InvalidSignal("invalid")
        y.append(float(x))
    level = median(y)
    if not math.isfinite(level) or level <= 0:
        raise InvalidSignal("median")
    out = [v / level for v in y]
    if any(abs(v) > 1.0e12 or not math.isfinite(v) for v in out):
        raise InvalidSignal("range")
    return out


def timestamps(data, positions, field, criteria):
    a, b, banned = field
    times = []
    for pos in positions:
        t = Decimal(data[pos + a : pos + b].decode("ascii"))
        u = t.scaleb(6)
        need(
            t.is_finite() and t not in banned and u == int(u), "bad scheduled timestamp"
        )
        times.append(int(u))
    tags = tuple(t - times[0] for t in times)
    delta = [r - l for l, r in pairwise(tags)]
    need(
        (min(delta), max(delta), tags[-1]) == tuple(criteria[1:4])
        and 0 < min(delta) <= max(delta) <= 25_000
        and tags[-1] >= 241_000_000,
        "unregistered cadence",
    )
    return tags


def acquire(masks, labels):
    saved = src.WORK / "masks.json"
    need(
        saved.read_bytes() == (src.HERE / "masks.json").read_bytes(),
        "reconfirm timing first",
    )
    windows = {}
    failed = {}
    for key, record in sorted(masks.items()):
        if not record["eligible"]:
            continue
        xml = (src.WORK / (key + ".xml")).read_bytes()
        spec = labels[key]
        need(src.seal(xml) == spec["xml_sha256"], "label changed")
        a, b, forbidden = column(xml)
        field = audit.formats(xml)[1]
        data = (src.WORK / (key + ".tab")).read_bytes()
        need(
            src.seal(data) == record["tab_sha256"]
            and len(data) == 264 + record["rows"] * 212,
            "table changed since time mask",
        )
        width = record["block_rows"]
        duration = record["cadence_us"]
        for item in record["eligible"]:
            i = item[0]
            start = 264 + width * i * 212
            rows = range(start, start + width * 212, 212)
            t = timestamps(data, rows, field, item)
            need(0 < duration <= item[1], "ambiguous shutter")
            try:
                y = normalize((data[p + a : p + b] for p in rows), forbidden)
            except InvalidSignal as exc:
                failed.setdefault(key, []).append([i, str(exc)])
                continue
            windows[key, i] = (t, y, duration, peaks.header(t))
        del data
    need(len(windows) + sum(map(len, failed.values())) == 87, "sampled blocks")
    return windows, failed


def inject(t, y, center, denominator, duration, curve):
    out = y.copy()
    amount = motion.optics.DEPTH / denominator
    exposure = duration * 1.0e-6
    start = bisect_left(t, center - 2_000_000 - duration)
    stop = bisect_right(t, center + 2_000_000 + duration)
    need(start > 0 and stop < len(t), "cut injection")
    for k in range(start, stop):
        out[k] -= amount * curve((t[k] - center) * 1.0e-6, exposure)
    return out


def run(windows, failed, trials, order):
    response = bytearray(SIZE * PACK.size)
    checks = 0
    dispatched = hashlib.sha256()
    with motion.profile() as curve, peaks.scanner() as detect:
        for count, index in enumerate(order, 1):
            key, i, center, q, j = trials[index]
            if key in failed:
                values = REJECTED
            else:
                t, y, duration, prefix = windows[key, i]
                signal = (
                    y if center is None else inject(t, y, center, q, duration, curve)
                )
                ans = detect(t, signal, prefix)
                dispatched.update(struct.pack("<I", index))
                if j is None or j % 64 == 0:
                    need(
                        ans == peaks.oracle(t, signal),
                        "reference discrepancy " + str(index),
                    )
                    checks += 1
                values = tuple(-1 if x is None else x for x in peaks.centers(t, ans))
            PACK.pack_into(response, index * PACK.size, *values)
            if count % 5000 == 0:
                print("Completed", count, "of", SIZE, flush=True)
    expected = sum(
        1 for k, _, _, _, j in trials if k not in failed and (j is None or j % 64 == 0)
    )
    need(checks == expected and (failed or checks == 855), "reference subset")
    return bytes(response), checks, dispatched.hexdigest()


def source_seals():
    root = src.HERE.parents[1]
    motion.roots()
    pins = json.loads((src.HERE / "lock.json").read_bytes())
    need(
        pins["protocol"] == "six-tables-v1" and len(pins["files"]) >= 15, "missing lock"
    )
    for filename, pin in pins["files"].items():
        need(
            filename.startswith("dips/")
            and ".." not in filename
            and src.seal((root / filename).read_bytes()) == pin,
            "changed source " + filename,
        )
    return src.seal((src.HERE / "lock.json").read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    pin = source_seals()
    masks, labels = audit.inventory()
    ranges.check()
    trials, order = schedule(masks)
    windows, failed = acquire(masks, labels)
    data, checks, digest = run(windows, failed, trials, order)
    meta = {
        "lock": pin,
        "late": failed,
        "records": len(order),
        "reference_scans": checks,
        "decoded_sha256": src.seal(data),
        "dispatch_sha256": digest,
        "field_credit": False,
    }
    blob = base64.b64encode(zlib.compress(data, 9)) + b"\n"
    src.save_or_check(src.WORK / "centers.b64", blob)
    src.save_or_check(src.WORK / "replay.json", src.package(meta))
    if options.check:
        from . import recount

        need(
            recount.decode((src.HERE / "centers.b64").read_bytes()) == data,
            "response stream changed",
        )
        need(
            (src.HERE / "replay.json").read_bytes() == src.package(meta),
            "metadata changed",
        )
    print("No field credit. No raw light curves exported.")


if __name__ == "__main__":
    main()
