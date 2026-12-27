"""Real development recordings. Never read an observer log in the archive workflow."""

import json
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import groupby
from math import isqrt
from pathlib import Path
from xml.etree import ElementTree as ET

from dips.forty import telemetry
from dips.red import survey
from dips.sweep.source import need

HERE = Path(__file__).resolve().parent
KEY = "u14_ctio_400cm_880nm_counts-v-time_occult"
MASK = [0, 1, 26, 27, 28]
UNIT = 100_000_000
DURATION = 330_000_000
PLAN = "640ac668403e7ce68514aca24e1abb8a855e66be87cbcb2bb1936630d412f7a8"


def scale(y):
    m = sorted(y)[(len(y) - 1) // 2]
    need(m > 0, "reference level")
    values = [int((v * UNIT) // m) for v in y]
    need(
        all(abs(a) <= 10**11 for a in values)
        and sorted(values)[(len(y) - 1) // 2] == UNIT,
        "integer scale",
    )
    return values


def fgs(fetch=False):
    blob = telemetry.acquire("mirror" if fetch else None)
    channels = telemetry.parse(blob)
    sums = []
    ok = []
    for row in zip(*channels, strict=True):
        n = sum(row)
        sums.append(n)
        ok.append(
            min(row) >= 0
            and max(row) <= 65535
            and n > 0
            and n >= 10 * (isqrt(n - 1) + 1)
        )
    width = DURATION // 25000
    good = {}
    failed = {}
    for b in range(6):
        indices = slice(width * b, width * (b + 1))
        count = ok[indices].count(False)
        if count:
            failed[b] = count
        else:
            good[b] = scale(sums[indices])
    need(
        len(sums) == 89688 and width == 13200 and len(sums) // width == 6, "HST blocks"
    )
    longest = max((sum(1 for _ in g) for yes, g in groupby(ok) if yes), default=0)
    return (
        25000,
        good,
        {
            "sha256": telemetry.DIGEST,
            "chunks": 6,
            "tail": len(sums) % width,
            "failed_rows": {str(k): v for k, v in failed.items()},
            "longest_run": longest,
        },
    )


def ctio(fetch=False):
    pins = json.loads((survey.HERE / "products.json").read_bytes())[KEY]
    frozen = json.loads((survey.HERE / "survey.json").read_bytes())["records"][KEY]
    label = survey.raw(KEY, "xml", pins["xml"], fetch)
    meta, cols = survey.describe(label, KEY)
    need(
        sha256(label).hexdigest() == frozen["xml_sha256"]
        and all(frozen[k] == v for k, v in meta.items()),
        "different PDS label",
    )
    body = survey.raw(
        KEY, "tab", pins["tab"], fetch, meta["rows"] * meta["size"] + meta["offset"]
    )
    need(
        sha256(body).hexdigest() == frozen["tab_sha256"]
        and frozen["eligible"] == MASK
        and frozen["block"] == 24101,
        "CTIO selection",
    )
    (field,) = [
        f
        for f in ET.fromstring(label).findall(".//{*}Field_Character")
        if f.findtext("{*}field_number") == "4"
    ]
    need(field.findtext("{*}name") == "Normalized Signal", "flux identity")
    start = int(field.findtext("{*}field_location")) - 1
    end = start + int(field.findtext("{*}field_length"))
    excluded = {
        Decimal(e.text)
        for e in field.findall("{*}Special_Constants/*")
        if not e.tag.split("}")[-1].startswith("valid_")
    }
    need(0 <= start < end <= meta["size"], "invalid column")
    runs = []
    last = None
    for i, row in enumerate(survey.rows(body, meta, cols)):
        if last is not None:
            need(row[0] == last + 10000, "timestamp discontinuity")
        last = row[0]
        if i // 24101 not in MASK:
            continue
        need(not survey.reason(row), "CTIO quality or geometry")
        if not runs or runs[-1][-1] != i - 1:
            runs.append([])
        runs[-1].append(i)
    need(list(map(len, runs)) == [48202, 72303], "unexpected adjacent records")
    width = DURATION // 10000
    accepted = {}
    failed = {}
    for run in runs:
        for j in range(0, len(run) - width + 1, width):
            values = []
            bad = 0
            for i in run[j : j + width]:
                base = meta["offset"] + i * meta["size"]
                v = Decimal(body[base + start : base + end].decode("ascii").strip())
                if not v.is_finite() or v in excluded:
                    bad += 1
                else:
                    values.append(Fraction(v))
            if bad or sorted(values)[(len(values) - 1) // 2] <= 0:
                failed[str(run[j])] = bad
            else:
                accepted[run[j]] = scale(values)
    need(len(accepted) + len(failed) == 3, "CTIO population")
    return (
        10000,
        accepted,
        {
            "sha256": frozen["tab_sha256"],
            "chunks": 3,
            "tail_by_run": [len(v) % width for v in runs],
            "failed_rows": failed,
        },
    )


def read(source, fetch=False):
    need(sha256((HERE / "plan.md").read_bytes()).hexdigest() == PLAN, "wrong protocol")
    step, values, info = {"fgs": fgs, "ctio": ctio}[source](fetch)
    info.update(source=source, step_us=step, eligible=list(values))
    need(all(len(x) * step == DURATION for x in values.values()), "duration")
    return step, values, info
