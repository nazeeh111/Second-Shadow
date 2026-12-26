"""One read-only NASA/JPL Horizons request for the Aeolia consistency check."""

import argparse
import csv
import hashlib
import json
import math
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
START = datetime(2026, 12, 21, 0, 34, tzinfo=UTC)
TIMES = [
    (START + timedelta(minutes=j)).strftime("%Y-%b-%d %H:%M:%S") for j in range(11)
]
API = "https://ssd.jpl.nasa.gov/api/horizons.api"
ARGS = {
    "COMMAND": "396;",
    "OBJ_DATA": "YES",
    "MAKE_EPHEM": "YES",
    "EPHEM_TYPE": "OBSERVER",
    "CENTER": "500@399",
    "START_TIME": "2026-12-21 00:34",
    "STOP_TIME": "2026-12-21 00:44",
    "STEP_SIZE": "1m",
    "TIME_TYPE": "UT",
    "TIME_DIGITS": "SECONDS",
    "QUANTITIES": "1,20,36,37",
    "RANGE_UNITS": "AU",
    "REF_SYSTEM": "ICRF",
    "ANG_FORMAT": "DEG",
    "EXTRA_PREC": "YES",
    "CSV_FORMAT": "YES",
}
EAST_START = datetime(2026, 12, 30, 15, 54, tzinfo=UTC)
EAST_TIMES = [
    (EAST_START + timedelta(seconds=15 * j)).strftime("%Y-%b-%d %H:%M:%S")
    for j in range(29)
]


def query(east=False):
    fields = dict(ARGS)
    if east:
        fields.update(
            START_TIME="2026-12-30 15:54",
            STOP_TIME="2026-12-30 16:01",
            STEP_SIZE="28",  # 28 equal subintervals, 29 samples
        )
    return API + "?" + urlencode(
        {"format": "json", **{k: "'" + v + "'" for k, v in fields.items()}}
    )


URL = query()
EAST_URL = query(east=True)
LABELS = [
    "ra_deg",
    "dec_deg",
    "range_au",
    "range_rate_kms",
    "east3_arcsec",
    "north3_arcsec",
    "a3_arcsec",
    "b3_arcsec",
    "angle_deg",
    "area3_arcsec2",
]
PATTERN = [
    "raicrf",
    "decicrf",
    "delta",
    "deldot",
    "ra3sigma",
    "dec3sigma",
    "smaa3sig",
    "smia3sig",
    "theta",
    "area3sig",
]


def require(ok, label):
    if not ok:
        raise ValueError(label)


def fields(line):
    row = [s.strip() for s in next(csv.reader([line]))]
    if row and not row[-1]:
        row.pop()
    return row


def numbers(strings, *, east=False):
    require(
        len(strings) == len(LABELS)
        and all(
            isinstance(f, str)
            and re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?", f)
            for f in strings
        ),
        "numeric columns only",
    )
    values = list(map(float, strings))
    require(all(map(math.isfinite, values)), "nonfinite")
    ra, dec, r, rate, x, y, a, b, theta, area = values
    require(
        (96 < ra < 99 if east else 99 < ra < 101)
        and 20 < dec < 23 and 2 < r < 3 and abs(rate) < 100,
        "wrong sky or range",
    )
    require(
        0 < b <= a < 60
        and 0 < x < 60
        and 0 < y < 60
        and -360 <= theta <= 360
        and area >= 0,
        "uncertainties",
    )
    return values


def read(raw, *, east=False):
    doc = json.loads(raw)
    require(
        not doc.get("error"),
        "Horizons rejected query " + str(doc.get("error", ""))[:120],
    )
    signature = doc["signature"]
    require(
        # The service can return 1.2. The 1.3 documentation change lists TIME_TYPE.
        # Require an explicit UT column in either version, even for the default.
        signature
        in (
            {"source": "NASA/JPL Horizons API", "version": "1.2"},
            {"source": "NASA/JPL Horizons API", "version": "1.3"},
        ),
        "check API version " + str(signature)[:100],
    )
    text = doc["result"]
    require(text.count("$$SOE") == text.count("$$EOE") == 1, "single ephemeris")
    intro, rest = text.split("$$SOE")
    data, _ = rest.split("$$EOE")
    target = re.search(
        r"^Target body name:\s+396 Aeolia\b[^\n]*?\{source: JPL#([0-9]+)\}",
        intro,
        re.MULTILINE,
    )
    require(target, "check small-body identity and solution")
    center = re.search(
        r"^Center body name:\s+Earth \(399\)\s+\{source: (DE[0-9]+)\}",
        intro,
        re.MULTILINE,
    )
    require(
        center
        and re.search(r"^Center-site name:\s+GEOCENTRIC\s*$", intro, re.MULTILINE),
        "require Earth geocenter",
    )
    labels = [s for s in intro.splitlines() if "Date" in s and "delta" in s]
    require(len(labels) == 1, "column line")
    header = fields(labels[0])
    canon = [re.sub(r"[^a-z0-9]", "", s.lower()) for s in header]
    require(
        len(header) == 13
        and (
            header[0] in ("Date__(UT)__HR:MN:SC", "Date__(UT)__HR:MN:SC.fff")
            if east
            else canon[0] in ("dateuthrmn", "dateuthrmnsc")
        )
        and canon[1:3] == ["", ""]
        and canon[3:] == PATTERN,
        "verify column order, time and reference frame " + str(header)[:240],
    )
    rows = []
    for timestamp, line in zip(EAST_TIMES if east else TIMES, data.strip().splitlines(), strict=True):
        row = fields(line)
        printed = timestamp
        if canon[0] == "dateuthrmn":
            printed = timestamp[:-3]
        elif east and header[0].endswith(".fff"):
            # Horizons emits milliseconds for this sub-minute stepping.
            # A nonzero offset must never be silently rounded or truncated.
            printed += ".000"
        require(
            row[:3] == [printed, "", ""],
            "unexpected epoch or flags " + str(row[:3])[:90],
        )
        numbers(row[3:], east=east)
        # Retain decimal strings. Printed precision matters for the ellipse check.
        rows.append([timestamp, *row[3:]])
    return {
        "url": EAST_URL if east else URL,
        "signature": signature,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "orbit": "JPL" + target[1],
        "earth": center[1],
        "columns": ["utc", *LABELS],
        "samples": rows,
    }


def fetch(path, *, east=False):
    url = EAST_URL if east else URL
    require(not path.exists(), "choose a new private destination")
    request = Request(
        url,
        headers={
            "User-Agent": "Second-Shadow/1.0 (+https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    with urlopen(request, timeout=90) as response:
        raw = response.read(500001)
        require(
            response.status == 200 and len(raw) <= 500000 and response.url == url,
            "HTTP response",
        )
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as output:
        output.write(raw)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument(
        "path", type=Path, help="local raw JSON, keep outside version control"
    )
    cmd.add_argument(
        "--fetch", action="store_true", help="query Horizons once into a new file"
    )
    args = cmd.parse_args()
    if args.fetch:
        fetch(args.path)
    blob = args.path.read_bytes()
    try:
        doc = read(blob)
    except ValueError:
        if args.fetch:
            for line in (
                json.loads(blob).get("result", "").split("$$SOE")[0].splitlines()
            ):
                if line.strip().startswith(
                    (
                        "Target body name:",
                        "Center body name:",
                        "Center-site name:",
                        "Date__(",
                    )
                ):
                    print("Check header", ascii(line[:280]))
        raise
    print("AEO-CHECK", json.dumps(doc, separators=(",", ":"), sort_keys=True))
