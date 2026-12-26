"""Test the bearing of two printed directions at one instant against the moving minimum."""

import argparse
import math as m
from decimal import Decimal as D
from fractions import Fraction as F

from field.catalog import digest, encode, require
from track.chart import Table, clean, values

from . import geocenter as g
from . import sources, stellar

HOME = sources.HOME
RESULT = HOME / "bearing.json"
PLAN = "02effd4da9bd31f5fadae7e340674fe0db7ffbb9f58232a66f5a46abe41a0582"
REV = "2f38cda32fdab7b4809f0d6fa269d9001fe9ffb1"
AST = "06 29 50.6177 +21 33 00.170"
APP = "06 31 30.0127 +21 31 53.100"
ICRF = "06 29 50.6175 +21 33 00.019"
DATE = "06 31 30.0125 +21 31 52.948"
RAD = m.pi / 180
MAS = RAD / 3600000
# Half a displayed unit in microseconds of RA time and milliarcseconds of Dec.
HALF = (50, 0.5)


def verify_pairs(raw):
    table = Table()
    table.feed(raw.decode("utf-8"))
    table.close()
    table.endrow()
    for pat, expected in (
        (r"^star astrometric position with proper motion\b", ICRF),
        (r"^star apparent position\b", DATE),
        (r"^object astrometric position\b", AST),
        (r"^object apparent position\b", APP),
    ):
        require(
            values(table, pat, expected) == clean(expected),
            "direction changed " + expected,
        )


def check_live():
    page = sources.request(sources.PUBLIC, 4000000)
    page_hash = sources.verify_page(page)
    verify_pairs(page)
    require(page_hash == stellar.CHART["page_sha256"], "public table changed")
    print("Four directions and event identity verified", page_hash, flush=True)


def parse(s):
    # All four directions have positive declination.
    h, minutes, seconds, degrees, arcminutes, arcseconds = map(D, s.split())
    return (h * 3600 + minutes * 60 + seconds) / 240, degrees + (
        arcminutes * 60 + arcseconds
    ) / 3600


def shift(s, changes):
    a, d = parse(s)
    return a + D(str(changes[0])) / 240000000, d + D(str(changes[1])) / 3600000


def differences(ray, display):
    a, d = parse(display)
    return float((ray[0] - a) * 240000000), float((ray[1] - d) * 3600000)


def point(star, body):
    """Orthographic components in the east/north basis at the star."""
    ra = float(body[0] - star[0]) * RAD
    dec = float(body[1] - star[1]) * RAD
    c = m.cos(float(body[1]) * RAD)
    x = m.sin(ra) * c
    y = m.sin(dec) + 2 * m.sin(ra / 2) ** 2 * m.sin(float(star[1]) * RAD) * c
    return x, y


def round_pair(p):
    return [round(float(q), 6) for q in p]


def direction(star, body):
    x, y = point(star, body)
    return [round(m.degrees(m.atan2(x, y)), 7), round(m.asin(m.hypot(x, y)) / MAS, 6)]


def example(s, a, star, body):
    ds, da = differences(star, s), differences(body, a)
    require(
        all(
            abs(v) < b - 1e-5
            for shift_ in (ds, da)
            for v, b in zip(shift_, HALF, strict=True)
        ),
        "coordinate changed its printed bin",
    )
    pa, ca = direction(star, body)
    require(
        1.075001 < pa < 1.084999 and 151.50001 < ca < 152.49999,
        "joint angle and distance bins",
    )
    return {
        "star_offsets": round_pair(ds),
        "object_offsets": round_pair(da),
        "bearing_deg": pa,
        "separation_mas": ca,
    }


def interpolated(rows):
    """Rotate to a nearby basis before interpolating the two Cartesian positions."""
    origin = parse(AST)

    def cart(row):
        a, d, r = map(D, row[:3])
        x, y = point(origin, (a, d))
        return (float(r) * x, float(r) * y, float(r) * m.sqrt(1 - x * x - y * y))

    x, y, z = [
        (2 * a + 13 * b) / 15
        for a, b in zip(cart(rows[12]), cart(rows[13]), strict=True)
    ]
    c, s = m.cos(float(origin[1]) * RAD), m.sin(float(origin[1]) * RAD)
    w = z * c - y * s
    # hypot(w,x)-w, written without the near cancellation.
    correction = x * x / (m.hypot(w, x) + w)
    dra = m.atan2(x, w)
    ddec = m.atan2(y - s * correction, z + c * correction)
    return origin[0] + D(str(dra / RAD)), origin[1] + D(str(ddec / RAD))


def phase_bound(data):
    """Outward rational enclosure of the time difference, conditional on the linear model."""
    row = data["grid"][0]
    err = data["sample_and_star_print_limits"]
    require(
        row["segment"] == 12
        and row["step_s"] == 15
        and 0.7144 < row["normal_deg"] < 0.7146
        and 240.35 < row["distance_km"] < 240.36
        and 14.951 < row["speed_kms"] < 14.952
        and 0.044 < row["delta_time_s"] < 0.045
        and 0 <= err["time_s"] < 0.135
        and 0 <= err["impact_km"] < 2
        and 0 <= err["speed_kms"] < 0.0008,
        "motion bounds",
    )
    # For the direction of v+dv versus v, sin(angle) <= |dv| / |v|
    # by perpendicular projection onto the new direction. The angle is acute.
    r = F("0.0031") * F("3.14159") / 180
    require(F("0.0008") / F("14.951") < r - r**3 / 6, "direction perturbation")
    # 0.7144 - 0.0031 > .711 and 0.7146 + 0.0031 < .718.
    lo = (F("1.075") - F(".718")) * F("3.14159") / 180
    hi = (F("1.085") - F(".711")) * F("3.14160") / 180
    # At the epoch of the printed bearing the direction is east of the
    # north-side normal, so a westward-moving body has yet to reach CA.
    dtlo = F("238.35") * lo / F("14.953")
    dthi = F("242.36") * hi / ((1 - hi * hi / 2) * F("14.950"))
    lower = 1000000 * dtlo // 1
    upper = -((-1000000 * dthi) // 1)
    require(50000 < lower < upper < 500000, "time decision")
    return {
        "min_lead_us": lower,
        "max_lead_us": upper,
        "nearest_20ms_grid_compatible": False,
        "nearest_tenth_compatible": False,
        "nearest_second_ruled_out_by_bound": False,
    }


def analyze():
    require(digest((HOME / "bearing-plan.md").read_bytes()) == PLAN, "plan changed")
    target, rows, _ = g.inputs()
    require(
        target["astrometric"] == ICRF
        and target["apparent"] == DATE
        and target["printed"] == "2026-12-30T15:57:13.0Z",
        "wrong field",
    )
    data = g.analyze()
    require(encode(data) == g.RESULT.read_bytes(), "geocentric reconstruction changed")
    obj = interpolated(rows)
    star = shift(ICRF, (-40, -0.3))
    fit = g.c.closest(g.positions(rows, ICRF, D("-0.8"), D("-0.6")), 15)
    offset = fit["s"] - 193
    interval = phase_bound(data)
    require(
        interval["min_lead_us"] < offset * 1000000 < interval["max_lead_us"]
        and fit["segment"] == 12,
        "constructed star trajectory",
    )
    return {
        "event": 111934,
        "dr3": sources.STAR,
        "source": sources.PUBLIC,
        "page_sha256": stellar.CHART["page_sha256"],
        "plan_sha256": PLAN,
        "plan_commit": REV,
        "motion_sha256": digest(g.RESULT.read_bytes()),
        "directions": {"astrometric": [ICRF, AST], "apparent": [DATE, APP]},
        "centers_deg_mas": {
            "astrometric": direction(parse(ICRF), parse(AST)),
            "apparent": direction(parse(DATE), parse(APP)),
            "jpl_at_printed_second": direction(parse(ICRF), obj),
        },
        "offset_units": ["microsecond of RA time", "milliarcsecond of declination"],
        "at_printed_second": example(ICRF, AST, star, obj),
        "apparent_pair_only": example(DATE, APP, parse(DATE), shift(APP, (5.4, 0))),
        "closest_for_same_star": {
            "time_after_printed_s": round(offset, 8),
            "normal_deg": round(m.degrees(m.atan2(*fit["normal"])), 8),
            "impact_km": round(fit["b"], 7),
        },
        "necessary_lead": interval,
        "provider_convention_established": False,
        "path_update": False,
        "exclusions": [],
        "action": "ABSTAIN",
        **g.frozen(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--fetch",
        action="store_true",
        help="Also verify the original public event table",
    )
    if cli.parse_args().fetch:
        check_live()
    report = analyze()
    require(encode(report) == RESULT.read_bytes(), "bearing record changed")
    print(report["at_printed_second"], report["necessary_lead"], report["action"])
