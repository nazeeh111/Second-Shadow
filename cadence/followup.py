"""Compare the public 23 December table with already archived inputs. No observer data."""

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from decimal import Decimal as D
from urllib.request import Request, urlopen

from track.chart import COLUMNS, Table, clean, motion_key, values
from track.source import ROOT, require

URL = "https://gaiamoons.imcce.fr/occ.php?p=111927"
PINS = {
    "cadence/chart.json": "8a037f9c76c148fbcd955e5390f482357026ee99794141a0a330ea3d5fd1e6e3",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
}


def pinned(name):
    data = (ROOT / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == PINS[name], "reference changed")
    return json.loads(data, parse_float=D)


def references():
    table = pinned("cadence/targets.json")["gm23"]
    chart = pinned("cadence/chart.json")["gm23"]
    original = pinned("event.json")
    day = pinned("forecast.json")
    require(
        table["url"] == chart["page"] == URL
        and table["star"] != original["dr3"]
        and table["reference"] == chart["table"] == "2026-12-23T07:15:29Z"
        and chart["printed"] == "2026-12-23T07:15:29.8Z"
        and day["target"] == "DR3 " + original["dr3"],
        "wrong table",
    )
    return {**table, **chart}, original


def verify(data):
    return verify_values(
        data, *references(), "111927", r"(?:wed\. )?23 dec\. 2026 07:15:29"
    )


def verify_values(data, ref, first, identifier, epoch_pattern):
    t = Table()
    t.feed(data.decode("utf-8"))
    t.close()
    t.endrow()
    require(
        not re.search(
            r"more recent update|newer prediction|superseded", clean(" ".join(t.words))
        ),
        "new chart announced",
    )
    fields = [
        (r"^occultation event id\b", identifier),
        (r"^star source id\b", ref["star"]),
        (r"^prediction source\b", ref["ephemeris"]),
        (r"^stellar catalogue\b", "GaiaDR3"),
        (r"^star position\s*\(icrf\)", ref["astrometric"]),
        (r"^\(id\)\s*object\b", first["object"]),
    ]
    for pattern, value in fields:
        require(values(t, pattern, pattern) == clean(value), "mismatched " + pattern)
    stamp = values(t, r"^date at closest approach\b", "date")
    require(
        re.fullmatch(epoch_pattern, stamp),
        "changed date or second",
    )

    def measurements(pattern, key, unit):
        values(t, pattern, key)  # requires precisely one row
        (cells,) = [r[1:] for r in t.rows if len(r) > 1 and re.match(pattern, r[0])]
        answers = []
        while cells and not cells[-1]:
            cells.pop()
        for cell in cells:
            v = re.fullmatch(r"([+-]?[0-9]+(?:\.[0-9]+)?)\s*" + unit, cell)
            require(v is not None, "changed value or unit for " + key)
            answers.append(D(v[1]))
        return tuple(answers)

    for pattern, key, unit in [
        (r"^c/a\b", "ca_arcsec", "arcsec"),
        (r"^p/a\b", "pa_deg", "(?:°|deg)"),
        (r"^velocity\b", "velocity_kms", r"km\s*/\s*s"),
        (r"^geocentric distance\b", "distance_au", "au"),
        (r"^star g magnitude\b", "G", "(?:mag)?"),
        (r"^magnitude drop\b", "drop_mag", "(?:mag)?"),
        (r"^ruwe\b", "ruwe", ""),
        (r"^primary diameter\b", "primary_km", "km"),
    ]:
        require(measurements(pattern, key, unit) == (D(ref[key]),), "changed " + key)
    require(
        values(t, r"^star apparent position\b", "direction") == clean(ref["apparent"]),
        "changed direction",
    )
    known = [
        dict(zip(first["window_columns"], r, strict=True)) for r in first["windows"]
    ]
    for kind, branch, key in COLUMNS:
        unit = "km" if branch else "h" if "period" in kind else ""
        vals = measurements(motion_key(kind, branch), key, unit)
        expected = tuple(r[key] for r in known)
        require(
            expected[:2] == expected[2:] and vals in (expected, expected[:2]),
            "changed solution " + key,
        )
    # Keep the two lunar rows separate. The fractional field is printed as a percent.
    distance = values(t, r"^moon distance to the object\b", "lunar separation")
    lighting = values(t, r"^fraction of illuminated moon\b", "lunar illumination")

    def quantity(v, units, target, key):
        match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*" + units, v)
        require(match and D(match[1]) == target, "changed " + key + " value or units")

    quantity(distance, r"(?:°|deg)", D(ref["moon_distance_deg"]), "moon distance")
    quantity(lighting, r"%", 100 * D(ref["moon_fraction"]), "moon illumination")
    return hashlib.sha256(data).hexdigest()


PAGE = "4d475998b4d13c8b388500da3fa7b851c5e87a8e1aec1ad1313988c8a8b672f9"


def checked_page(raw):
    digest = verify(raw)
    require(digest == PAGE, "different public page, review required")
    return digest


def request():
    req = Request(
        URL, headers={"User-Agent": "Second-Shadow/1.0 (public table comparison)"}
    )
    with urlopen(req, timeout=45) as response:
        require(
            response.status == 200 and response.url == URL, "missing or redirected page"
        )
        raw = response.read(4_000_001)
    require(0 < len(raw) <= 4_000_000, "response size")
    return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    opts = parser.parse_args()
    references()
    if opts.fetch:
        try:
            body = request()
            digest = checked_page(body)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            why = str(exc) if type(exc) is ValueError else type(exc).__name__
            print("::error title=Check the follow-up::ABSTAIN. Review required.", why)
            raise SystemExit(2) from None
        print(
            "::notice title=Separate prediction::",
            datetime.now(UTC).isoformat(timespec="seconds"),
            digest,
            "GaiaMoons 111927 table, star, JPL79, lunar conditions and both solutions agree. ABSTAIN",
        )
    else:
        print("Local sources checked. No current network check. ABSTAIN")
