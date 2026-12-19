"""Check only public metadata and numerical equality with the frozen references.

An unchanged document is not new astrometry or a station clearance.
A different result is a reason to pause for human review. No updates are applied.
"""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

from .chart import AEO, check_event
from .compare import inputs
from .source import read, require

VERSION = "10.5281/zenodo.25340979"
RECORD = "https://api.datacite.org/dois/" + VERSION
LABELS = ("orbit", "earth", "url", "columns", "samples")


def consistency(new):
    saved = inputs("track/horizons.json")
    for key in LABELS:
        require(new[key] == saved[key], "new Horizons " + key + " requires review")
    return "JPL79 DE441 and all eleven printed Horizons samples match"


def check_citation(blob):
    doc = json.loads(blob)["data"]["attributes"]
    title = "Can a single occultation rule out a satellite of (396) Aeolia?"
    require(
        doc["doi"] == VERSION
        and doc["state"] == "findable"
        and title in [k["title"] for k in doc["titles"]]
        and doc["publicationYear"] == 2026,
        "DOI metadata mismatch",
    )
    return "DataCite version DOI, title and year match the public article"


def retrieve(url):
    require(url in (RECORD, AEO), "fixed public URLs only")
    req = Request(
        url, headers={"User-Agent": "Second-Shadow/1.0 (public packet verification)"}
    )
    with urlopen(req, timeout=45) as response:
        require(
            response.status == 200 and response.url == url, "failed or redirected URL"
        )
        blob = response.read(4_000_001)
    require(0 < len(blob) <= 4_000_000, "missing or oversized response")
    return blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mx = parser.add_mutually_exclusive_group(required=True)
    mx.add_argument(
        "--horizons",
        type=Path,
        help="check an existing response without a network call",
    )
    mx.add_argument(
        "--chart",
        action="store_true",
        help="check the public event-page bytes and both solution families",
    )
    mx.add_argument(
        "--chart-file",
        type=Path,
        help="check an unmodified local HTML response without fetching",
    )
    mx.add_argument(
        "--citation", action="store_true", help="check version DOI on DataCite"
    )
    a = parser.parse_args()
    if a.horizons:
        blob = a.horizons.read_bytes()
        verdict = consistency(read(blob))
    elif a.chart or a.chart_file is not None:
        if a.chart:
            blob = retrieve(AEO)
        else:
            with a.chart_file.open("rb") as handle:
                blob = handle.read(4_000_001)
            require(0 < len(blob) <= 4_000_000, "empty or oversized capture")
        verdict = check_event(blob)
    else:
        blob = retrieve(RECORD)
        verdict = check_citation(blob)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    print(
        "::notice title=Public reference check::",
        stamp,
        hashlib.sha256(blob).hexdigest(),
        verdict,
        "ABSTAIN",
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as e:
        message = str(e) if type(e) is ValueError else type(e).__name__
        print(
            "::error title=Public reference check::ABSTAIN. Review required.", message
        )
        raise SystemExit(2) from None
