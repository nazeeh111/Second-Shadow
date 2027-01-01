"""Fetch one geocentric Horizons response, or check a saved one. No site inputs."""

import argparse
import csv
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PLAN = "55937cb89291fc709f785096f31c4e88fbfa4d60e4b43787de1ebe7bb84b7fac"
TIMES = {
    "A": (6, 0, 7),
    "B": (6, 5, 40),
    "C": (6, 23, 9),
    "D": (10, 23, 8),
    "E": (26, 13, 48),
}
EPOCHS = {k: datetime(2027, 1, *v, tzinfo=UTC) for k, v in TIMES.items()}
SAMPLES = [
    v + timedelta(seconds=offset) for v in EPOCHS.values() for offset in (-240, 0, 240)
]
FIELDS = {
    "COMMAND": "449;",
    "OBJ_DATA": "YES",
    "MAKE_EPHEM": "YES",
    "EPHEM_TYPE": "OBSERVER",
    "CENTER": "500@399",
    "TIME_TYPE": "UT",
    "TIME_DIGITS": "SECONDS",
    "QUANTITIES": "1,20",
    "RANGE_UNITS": "AU",
    "REF_SYSTEM": "ICRF",
    "ANG_FORMAT": "DEG",
    "EXTRA_PREC": "YES",
    "CSV_FORMAT": "YES",
    "TLIST_TYPE": "CAL",
}
ENDPOINT = "https://ssd.jpl.nasa.gov/api/horizons.api"
URL = (
    ENDPOINT
    + "?"
    + urlencode(
        {
            "format": "json",
            **{k: "'" + v + "'" for k, v in FIELDS.items()},
            "TLIST": " ".join(t.strftime("'%Y-%b-%d %H:%M:%S'") for t in SAMPLES),
        }
    )
)


def need(cond, why):
    if not cond:
        raise ValueError(why)


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def fetch(path):
    need(sha((HERE / "plan.md").read_bytes()) == PLAN, "different plan")
    need(not path.exists() and not path.is_symlink(), "use a new file")
    req = Request(
        URL, headers={"User-Agent": "Second-Shadow/1.0 (geocentric orbit check)"}
    )
    with urlopen(req, timeout=60) as response:
        need(response.url == URL and response.status == 200, "Horizons endpoint")
        raw = response.read(250001)
    need(len(raw) <= 250000, "large response")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)


def read(raw):
    obj = json.loads(raw)
    need(not obj.get("error") and "result" in obj, "Horizons API error")
    text = obj["result"]
    before, sep, tail = text.partition("$$SOE")
    block, stop, _ = tail.partition("$$EOE")
    need(
        sep and stop and text.count("$$SOE") == text.count("$$EOE") == 1, "data section"
    )
    target = re.search(
        r"Target body name:\s+449 Hamburga\b[^\n]*\{source:\s*(JPL\d+)\}", before
    )
    earth = re.search(
        r"Center body name:\s+Earth \(399\)\s+\{source:\s*(DE\d+)\}", before
    )
    need(target and earth and "GEOCENTRIC" in before, "identity or centre")
    need(
        "Date__(UT)__HR:MN:SS" in before
        and "R.A." in before
        and "ICRF" in before
        and "DEC" in before
        and "delta" in before,
        "coordinates",
    )
    rows = []
    for expected, items in zip(
        SAMPLES, csv.reader(block.strip().splitlines()), strict=True
    ):
        t, one, two, a, d, z, v, last = [x.strip() for x in items]
        need(
            t == expected.strftime("%Y-%b-%d %H:%M:%S") and one == two == last == "",
            "epoch",
        )
        need(
            all(re.fullmatch(r"[+-]?\d+\.\d{6,18}", x) for x in (a, d, z, v)),
            "precision",
        )
        need(
            0 <= Decimal(a) < 360
            and -90 < Decimal(d) < 90
            and 1 < Decimal(z) < 6
            and abs(Decimal(v)) < 100,
            "bad values",
        )
        rows.append([expected.strftime("%Y-%m-%dT%H:%M:%SZ"), a, d, z, v])
    return {
        "query": URL,
        "sha256": sha(raw),
        "solution": target[1],
        "earth": earth[1],
        "columns": ["utc", "icrf_ra_deg", "icrf_dec_deg", "range_au", "range_rate_kms"],
        "samples": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--fetch", action="store_true")
    opt = p.parse_args()
    if opt.fetch:
        fetch(opt.path)
    print(
        json.dumps(read(opt.path.read_bytes()), sort_keys=True, separators=(",", ":"))
    )
