"""Check only public metadata and numerical equality with the frozen references.

An unchanged document is not new astrometry or a station clearance.
A different result is a reason to pause for human review. No updates are applied.
"""

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

from .compare import inputs
from .source import read, require

VERSION = "10.5281/zenodo.25340979"
RECORD = "https://api.datacite.org/dois/" + VERSION
LABELS = ("orbit", "earth", "url", "columns", "samples")
AEO = "https://gaiamoons.imcce.fr/occ.php?p=111926"


def consistency(new):
    saved = inputs("track/horizons.json")
    for key in LABELS:
        require(new[key] == saved[key], "new Horizons " + key + " requires review")
    return "JPL79 DE441 and all eleven printed Horizons samples match"


class Visible(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = False
        self.words = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, text):
        if not self.skip:
            self.words.append(text)


def check_event(blob):
    page = Visible()
    page.feed(blob.decode("utf-8"))
    page.close()
    line = " ".join(" ".join(page.words).split())
    event = inputs("event.json")
    require(event["source"] == AEO, "event binding")
    fields = (
        "Aeolia",
        "396",
        "2026",
        "111926",
        event["dr3"],
        event["ephemeris"],
        event["ca_utc"][11:19],
        event["icrf"],
        "1.906",
        "2.2023",
        "14.50",
    )
    for value in fields:
        require(value in line, "confirm chart field " + value)
    require(
        not re.search(
            r"more recent update|newer prediction|superseded", line, re.IGNORECASE
        ),
        "the chart signals a newer version",
    )
    return "GaiaMoons 111926 identifiers and selected printed fields present without a known update banner"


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
        "--chart", action="store_true", help="check public event-page fields"
    )
    mx.add_argument(
        "--citation", action="store_true", help="check version DOI on DataCite"
    )
    a = parser.parse_args()
    if a.horizons:
        blob = a.horizons.read_bytes()
        verdict = consistency(read(blob))
    elif a.chart:
        blob = retrieve(AEO)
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
    main()
