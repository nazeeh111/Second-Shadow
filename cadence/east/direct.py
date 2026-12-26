"""Compare fixed epochs with two catalogue fits. No station or path update."""

import json
import math as m
from decimal import Decimal as D
from itertools import pairwise

from field.catalog import digest, encode, require
from track import compare as c

from . import bearing as b
from . import direct_inputs as src
from . import geocenter as g

RAW = {
    "catalogue": "74ecc0288e6afc702743f08ac07e81136f53b0a4dfdea9b3036a5ff04d758f1a",
    "rays": "a32799c53d6225951462e0d98b657e8c1cdf538581991a985616656dc01b499b",
}
OUT = b.HOME / "direct.json"
METHOD = "ea6070982fa65854c07a703c7c83cf10fc40e227"
# Outward margins for the published one-second rays. Numerical checks below.
TURN = 0.045
ANGLE = 0.0016
SEPARATION = 0.004


def inputs():
    src.prior()
    data = {}
    for key, pin in RAW.items():
        raw = (b.HOME / ("direct-" + key + ".json")).read_bytes()
        require(digest(raw) == pin, "input digest " + key)
        data[key] = json.loads(raw)
    src.valid_rays(data["rays"])
    fits = data["catalogue"]
    require(
        fits["plan_sha256"] == src.PLAN
        and fits["inventory_sha256"] == src.stellar.INVENTORY
        and fits["event"] == 111934
        and fits["action"] == "ABSTAIN"
        and fits["radial_velocity"] is False
        and fits["parallax"] is False,
        "catalogue selection",
    )
    _, prior, regional = g.inputs()
    for key, reference in [
        ("dr3", regional["dr3"]),
        ("dr4_association", regional["dr4_associations"][0]),
    ]:
        fit = fits[key]
        u, v = m.sin(1.08 * b.RAD), m.cos(1.08 * b.RAD)
        cross = (fit["east_mas"] * u + fit["north_mas"] * v) * src.verify.KM
        require(
            abs(cross - fit["cross_km"]) < 5.2e-6
            and fit["cross_km"] == reference["motion"]["cross_relative_to_chart_km"]
            and fit["formal_cross_sigma_km"] == reference["motion"]["formal_sigma_km"],
            "published projection",
        )
    return prior, data["rays"]["samples"], fits


def catalogue_star(fit):
    # Invert the gnomonic projection. Evaluate the small differences
    # directly to avoid rounding the two longitudes before subtraction.
    a, d = b.parse(b.ICRF)
    x, y = (fit[k] * b.MAS for k in ("east_mas", "north_mas"))
    s, c0 = m.sin(float(d) * b.RAD), m.cos(float(d) * b.RAD)
    z = c0 - y * s
    extra = x * x / (m.hypot(z, x) + z)
    da = m.atan2(x, z)
    dd = m.atan2(y - s * extra, 1 + c0 * extra)
    return a + D(str(da / b.RAD)), d + D(str(dd / b.RAD))


def offset(ray, text):
    return b.round_pair(b.differences(ray, text))


def ray(row):
    return D(row[0]), D(row[1])


def xy(star, rows):
    return [
        tuple(t * float(row[2]) * c.AU for t in b.point(star, ray(row))) for row in rows
    ]


def status(change, uncertainty, half):
    return (
        "inside"
        if abs(change) + uncertainty < half
        else ("outside" if abs(change) - uncertainty > half else "overlaps")
    )


def body_check(rows, printed):
    da, dd = b.differences(ray(rows[1]), printed)
    w, q = map(c.radius, rows[1][:2])
    w *= 240000000
    q *= 3600000
    return {
        "offsets": b.round_pair((da, dd)),
        "half_steps": b.round_pair((w, q)),
        "coordinate_bins": [status(da, w, 50), status(dd, q, 0.5)],
    }


def directions(star, rows):
    points = xy(star, rows)
    eps = max(c.point_error(row) for row in rows) + 1e-6
    tilt = (50 / 240000000 + 0.5 / 3600000) * b.RAD
    result = []
    for i, (p, q) in enumerate(pairwise(points)):
        vx, vy = (y - x for x, y in zip(p, q, strict=True))
        a, d, r = map(float, rows[i][:3])
        x, y, z = map(float, rows[i + 1][:3])
        motion = c.AU * (abs(z - r) + max(r, z) * b.RAD * (abs(a - x) + abs(d - y)))
        # Each position can change independently at print precision.
        # A single rotation of the common star basis acts on the chord.
        dv = 2 * eps + tilt * motion
        require(
            vx < 0 and dv / m.hypot(vx, vy) + 1e-8 < m.sin(TURN * b.RAD),
            "normal error margin",
        )
        deg = m.degrees(m.atan2(vy, -vx))
        result.append(
            {
                "normal_deg": round(deg, 7),
                "speed_kms": round(m.hypot(vx, vy), 7),
                "possible_printed_angle": status(deg - 1.08, TURN, 0.005) != "outside",
            }
        )
    return result


def compare(star, rows, index, step, epoch, reference):
    fit = c.closest(xy(star, rows), step)
    lead = fit["s"] - epoch
    pa, dist = b.direction(star, reference)
    delta = b.differences(star, b.ICRF)
    margins = [1.075 < pa < 1.085, 151.5 < dist < 152.5]
    coords = [abs(v) < h for v, h in zip(delta, b.HALF, strict=True)]
    obj = [
        abs(v) < h for v, h in zip(b.differences(reference, b.AST), b.HALF, strict=True)
    ]
    lo, hi = (index * step, (index + 1) * step)
    require(
        0 < fit["s"] < (len(rows) - 1) * step and lo < fit["s"] < hi,
        "minimum adjacent to printed epoch",
    )
    return {
        "bearing_deg": pa,
        "distance_mas": dist,
        "relative_bins": margins,
        "star_offsets": b.round_pair(delta),
        "star_bins": coords,
        "object_bins": obj,
        "all_display_bins": all(margins + coords + obj),
        "time_after_printed_s": round(lead, 8),
        "normal_deg": round(m.degrees(m.atan2(*fit["normal"])), 7),
        "speed_kms": round(fit["v"], 7),
        "impact_km": round(fit["b"], 7),
        "in_earlier_lead_interval": 99318 <= lead * 1e6 <= 105823,
    }


def precision(central, check):
    # For a fixed star, the sum of both angular rounding allowances
    # bounds angular separation error and the projected unit-vector error.
    eps = sum(map(c.radius, central[:2])) * 3600000
    require(
        eps + 1e-5 < SEPARATION
        and 150 < check["distance_mas"] < 153
        and eps * b.MAS / m.sin(150 * b.MAS) + 1e-8 < m.sin(ANGLE * b.RAD),
        "measurement printing",
    )
    return [
        status(check["bearing_deg"] - 1.08, ANGLE, 0.005),
        status(check["distance_mas"] - 152, SEPARATION, 0.5),
    ]


def analyze():
    previous, rays, fits = inputs()
    icrf = [(x[1], x[2], x[5]) for x in rays]
    date = [(x[3], x[4], x[5]) for x in rays]
    interp = b.interpolated(previous)
    direct = ray(icrf[1])
    displacement = [v / b.MAS for v in b.point(interp, direct)]
    label = json.loads(b.RESULT.read_bytes())["at_printed_second"]
    tests = {}
    for name, star in [
        ("printed", b.parse(b.ICRF)),
        ("example", b.shift(b.ICRF, label["star_offsets"])),
        ("dr3", catalogue_star(fits["dr3"])),
        ("dr4_association", catalogue_star(fits["dr4_association"])),
    ]:
        older = compare(star, previous, 12, 15, 193, interp)
        newer = compare(star, icrf, 1, 1, 1, direct)
        tests[name] = {
            "15s": older,
            "1s": newer,
            "one_second_bins_at_fixed_star": precision(icrf[1], newer),
        }
    return {
        "event": 111934,
        "star": src.sources.STAR,
        "epoch": "2026-12-30T15:57:13Z",
        "registration": src.REV,
        "reader_commit": METHOD,
        "plan_sha256": src.PLAN,
        "raw_sha256": RAW,
        "examples_sha256": src.INPUTS,
        "coordinate_offset_units": [
            "microsecond of RA time",
            "milliarcsecond of declination",
        ],
        "body_icrf": body_check(icrf, b.AST),
        "body_apparent": body_check(date, b.APP),
        "direct_minus_interpolation_mas": [
            round(d, 8) for d in (*displacement, m.hypot(*displacement))
        ],
        "normals_at_printed_stars": {
            "icrf": directions(b.parse(b.ICRF), icrf),
            "apparent": directions(b.parse(b.DATE), date),
        },
        "max_direction_rounding_deg": TURN,
        "fixed_star_bearing_margin_deg": ANGLE,
        "fixed_star_separation_margin_mas": SEPARATION,
        "comparisons": tests,
        "field_validation": False,
        "path_correction": False,
        "provider_method_identified": False,
        "confirmed_sites": 0,
        "action": "ABSTAIN",
        "exclusions": [],
        **g.frozen(),
    }


if __name__ == "__main__":
    record = analyze()
    require(encode(record) == OUT.read_bytes(), "direct comparison changed")
    print(
        {k: v["1s"]["all_display_bins"] for k, v in record["comparisons"].items()},
        record["body_apparent"],
        record["action"],
    )
