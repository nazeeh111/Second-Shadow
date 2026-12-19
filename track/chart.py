"""Match the published event table, then require the known complete HTML.

The provider renders one or more copies of the two numerical window
alternatives. Their repeated labels in the forecast are not a frequency law.
"""

import hashlib
import re
from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser

from .compare import inputs
from .source import ROOT, require

AEO = "https://gaiamoons.imcce.fr/occ.php?p=111926"
# See track/README.md for two separate provider receipts. Any drift, even
# invisible markup, means manual review. Never relearn this pin on failure.
PAGE = "14829d1647dc44ebf5e2649616a42902068932de20d33459182b06c4546e7764"
FORECAST = "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7"
COLUMNS = (
    ("separation", 1, "a1_km"),
    ("separation uncertainty", 1, "sigma_a1"),
    ("separation", 2, "a2_km"),
    ("separation uncertainty", 2, "sigma_a2"),
    ("diameter", 1, "D1_km"),
    ("diameter uncertainty", 1, "sigma_D1"),
    ("diameter", 2, "D2_km"),
    ("diameter uncertainty", 2, "sigma_D2"),
    ("period", 0, "period_h"),
    ("period uncertainty", 0, "sigma_h"),
    ("snr", 0, "snr"),
)


def clean(s):
    return " ".join(s.casefold().replace("−", "-").split())


class Table(HTMLParser):
    """Read elements as text only. No requests, downloads or script evaluation."""

    def __init__(self):
        super().__init__()
        self.ignore = False
        self.words = []
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, name, attrs):
        if name in ("script", "style"):
            self.ignore = True
        if self.ignore:
            return
        if name == "tr":
            self.endrow()
            self.row = []
        if name in ("td", "th") and self.row is not None:
            self.endcell()
            self.cell = []

    def handle_endtag(self, name):
        if name in ("script", "style"):
            self.ignore = False
        elif name in ("td", "th"):
            self.endcell()
        elif name == "tr":
            self.endrow()

    def endcell(self):
        if self.cell is not None and self.row is not None:
            self.row.append(clean(" ".join(self.cell)))
        self.cell = None

    def endrow(self):
        self.endcell()
        if self.row:
            self.rows.append(self.row)
        self.row = None

    def handle_data(self, s):
        if not self.ignore:
            self.words.append(s)
            if self.cell is not None:
                self.cell.append(s)


def values(t, pattern, field):
    candidates = [row for row in t.rows if len(row) > 1 and re.match(pattern, row[0])]
    require(len(candidates) == 1, "missing or ambiguous chart field " + field)
    return " ".join(candidates[0][1:]).strip()


def numeric(s):
    return tuple(map(Decimal, re.findall(r"[-+]?\d+(?:\.\d+)?", s)))


def motion_key(kind, branch):
    if "separation" in kind:
        head = "uncertainty in" if kind.endswith("uncertainty") else "estimated"
        return rf"^{head} separation\s*{branch}\b"
    if "diameter" in kind:
        head = "uncertainty in " if kind.endswith("uncertainty") else ""
        return rf"^{head}diameter\s*\(\s*sol[^\d]*{branch}\b"
    return {
        "period": r"^wobble period\b",
        "period uncertainty": r"^uncertainty in wobble period\b",
        "snr": r"^snr\b",
    }[kind]


def compare(blob):
    event = inputs("event.json")
    require(
        event["source"] == AEO
        and hashlib.sha256((ROOT / "forecast.json").read_bytes()).hexdigest()
        == FORECAST,
        "different frozen event or forecast",
    )
    t = Table()
    t.feed(blob.decode("utf-8"))
    t.close()
    t.endrow()
    body = clean(" ".join(t.words))
    require(
        not re.search(r"more recent update|newer prediction|superseded", body),
        "new chart announced",
    )
    time = datetime.fromisoformat(event["ca_utc"])
    stamp = f"{time.day} dec. {time.year} {time:%H:%M:%S}"
    require(
        stamp in values(t, r"^date at closest approach\b", "date"),
        "different chart date or second",
    )
    exact = [
        (r"^occultation event id\b", "111926"),
        (r"^star source id\b", event["dr3"]),
        (r"^prediction source\b", event["ephemeris"]),
        (r"^stellar catalogue\b", "GaiaDR3"),
        (r"^star position\s*\(icrf\)", event["icrf"]),
        (r"^\(id\)\s*object\b", event["object"]),
    ]
    for pattern, entry in exact:
        require(
            values(t, pattern, entry) == clean(entry), "mismatched identifier " + entry
        )
    fields = [
        (r"^c/a\b", "ca_arcsec"),
        (r"^p/a\b", "pa_deg"),
        (r"^velocity\b", "speed_kms"),
        (r"^geocentric distance\b", "distance_au"),
        (r"^star g magnitude\b", "G"),
        (r"^magnitude drop\b", "drop_mag"),
        (r"^ruwe\b", "ruwe"),
        (r"^primary diameter\b", "primary_km"),
    ]
    for pattern, key in fields:
        require(
            numeric(values(t, pattern, key)) == (Decimal(str(event[key])),),
            "mismatched chart field " + key,
        )
    point = event["apparent_hms"] + event["apparent_dms"]
    require(
        numeric(values(t, r"^star apparent position\b", "apparent"))
        == tuple(Decimal(str(v)) for v in point),
        "different apparent direction",
    )
    rows = [
        dict(zip(event["window_columns"], row, strict=True)) for row in event["windows"]
    ]
    require([r["id"] for r in rows] == [1, 2, 3, 4], "window identities")
    for kind, b, key in COLUMNS:
        v = numeric(values(t, motion_key(kind, b), key))
        expected = tuple(Decimal(str(r[key])) for r in rows)
        require(
            expected[:2] == expected[2:] and v in (expected, expected[:2]),
            "mismatched alternatives " + key,
        )


def check_event(blob):
    compare(blob)
    require(
        hashlib.sha256(blob).hexdigest() == PAGE,
        "GaiaMoons response changed, retain the freeze and review the new page",
    )
    return "GaiaMoons 111926 full HTML, JPL79, star, timing, geometry and both solution pairs match"
