"""Reconstruct the geocentric test from Cartesian rays, without importing its planner."""

import hashlib
import json
from decimal import Decimal as D
from decimal import localcontext
from itertools import pairwise
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PI = D("3.141592653589793238462643383279502884197169399375105820974944592307816")
AU = D("149597870.7")
FINGERPRINT = "3f931aae9bbdea8936fc6702440e0899d9b38e697cdb59acdd5cfd18b2fa5d84"


def ensure(test, why):
    if not test:
        raise ValueError("Cartesian audit failed for " + why)


def check(actual, reference, label):
    # The main program rounds the independently calculated figures to
    # six decimal places. Allow another 0.1 of a last place for floating point.
    ensure(type(actual) is D and abs(actual - reference) <= D("0.0000006"), label)


def up(actual, reference, label):
    ensure(type(actual) is D and 0 <= actual - reference <= D("0.00000101"), label)


def scalar(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def scale(k, v):
    return tuple(k * x for x in v)


def add(u, v):
    return tuple(a + b for a, b in zip(u, v, strict=True))


def norm(vector):
    return scalar(vector, vector).sqrt()


def unit(v):
    return scale(1 / norm(v), v)


def trig(x):
    # All arguments have magnitude < 2. The next omitted Taylor term
    # is below 2^80 / 80! before 54-digit arithmetic rounding.
    ensure(abs(x) < 2, "argument")
    t = c = D(1)
    s = x
    for j in range(2, 80, 2):
        t *= -x * x / (j * (j - 1))
        c += t
        s += t * x / (j + 1)
    return c, s


def triad(a, b):
    ca, sa = trig(a * PI / 180)
    cb, sb = trig(b * PI / 180)
    return (cb * ca, cb * sa, sb), (-sa, ca, D(0)), (-sb * ca, -sb * sa, cb)


def foot(p, seconds):
    minima = []
    for i, (a, b) in enumerate(pairwise(p)):
        move = add(b, scale(-1, a))
        f = max(D(0), min(D(1), -scalar(a, move) / scalar(move, move)))
        point = add(a, scale(f, move))
        minima.append(
            (norm(point), seconds * (f + i), norm(move) / seconds, i, unit(point))
        )
    minima.sort()
    return minima[0], minima[1][0]


def size(x):
    return D(5).scaleb(x.as_tuple().exponent - 1)


def load(name):
    return json.loads((BASE / name).read_bytes(), parse_float=D)


def verify(result):
    raw = (BASE / "track/horizons.json").read_bytes()
    ensure(hashlib.sha256(raw).hexdigest() == FINGERPRINT, "sample identity")
    src = json.loads(raw)
    ensure(
        result["status"] == "ABSTAIN"
        and result["field_validation"] is False
        and type(result["stations_cleared"]) is int
        and result["stations_cleared"] == 0,
        "scope",
    )
    ensure(
        result["orbit"] == src["orbit"] == "JPL79"
        and result["same_solution_number"] is True
        and result["raw_response"] == src["sha256"],
        "source",
    )
    angles = PI / (180 * 3600)
    frozen = load("event.json")
    catalog = load("field/regional.json")["catalog_layers"]
    ensure(frozen["ca_utc"] == "2026-12-21T00:38:16.2+00:00", "reference epoch")
    for path in ("event.json", "field/regional.json"):
        ensure(
            hashlib.sha256((BASE / path).read_bytes()).hexdigest()
            == result["input_sha256"][path],
            "frozen sources",
        )
    h, m, s, d, t, u = map(D, frozen["icrf"].split())
    pole, east, north = triad(
        (3600 * h + 60 * m + s) / 240, (3600 * d + 60 * t + u) / 3600
    )
    chart = frozen["ca_arcsec"] * angles * frozen["distance_au"] * AU
    check(result["frozen_impact_km"], chart, "chart scale")
    ensure(result["frozen_speed_kms"] == abs(frozen["speed_kms"]), "speed scale")
    up(
        result["chart_print_impact_km"],
        (frozen["ca_arcsec"] + D(".0005"))
        * (frozen["distance_au"] + D(".00005"))
        * angles
        * AU
        - chart,
        "chart precision",
    )
    rows = [tuple(map(D, row[1:])) for row in src["samples"]]
    frames = [triad(r[0], r[1]) for r in rows]
    spatial = [
        scale(r[2] * AU, frame[0]) for r, frame in zip(rows, frames, strict=True)
    ]
    up(
        result["star_print_impact_km"],
        max(r[2] + size(r[2]) for r in rows) * AU * angles * D(".00125"),
        "star precision",
    )
    eps = max(
        AU * (size(r[2]) + (r[2] + size(r[2])) * (size(r[0]) + size(r[1])) * PI / 180)
        for r in rows
    )
    stars = {"printed": pole}
    for source in ("dr3", "dr4"):
        for obj in catalog[source]:
            tag = (
                source
                if source == "dr3"
                else "dr4_" + ("probable" if obj["probable_association"] else "other")
            )
            shift = obj["linear_projection"]
            v = add(
                scale(shift["delta_east_mas"], east),
                scale(shift["delta_north_mas"], north),
            )
            stars[tag] = unit(add(pole, scale(angles / 1000, v)))
    ensure(
        len(stars) == 4 and set(stars) == set(result["scenarios"]),
        "catalog alternatives",
    )
    for name, ray in stars.items():
        item = result["scenarios"][name]
        p = [add(v, scale(-scalar(v, ray), ray)) for v in spatial]
        (b, t, speed, idx, across), runner = foot(p, 60)
        check(item["impact_km"], b, "impact")
        check(item["delta_impact_km"], b - chart, "impact difference")
        check(item["delta_utc_s"], t - D("256.2"), "closest approach")
        check(item["speed_kms"], speed, "velocity")
        bound = item["published_sample_rounding"]
        up(bound["impact_km"], eps, "input precision")
        u = eps / 30
        shift = (b * u + eps * (speed + u)) / (speed - u) ** 2
        up(bound["speed_kms"], u, "speed precision")
        up(bound["closest_s"], shift, "time precision")
        ensure(
            runner - b > 2 * eps and idx * 60 + shift < t < (idx + 1) * 60 - shift,
            "rounding at endpoints",
        )
        (other, later, *_), _ = foot(p[::2], 120)
        coarse = item["coarsen_120s"]
        check(coarse["delta_impact_km"], other - b, "sparse impact")
        check(coarse["delta_time_s"], later - t, "sparse time")
        up(
            coarse["max_midpoint_residual_km"],
            max(
                norm(add(p[j], scale(D("-.5"), add(p[j - 1], p[j + 1]))))
                for j in range(1, 11, 2)
            ),
            "sparse residual",
        )
        for recorded, j in zip(item["formal_projection"], (idx, idx + 1), strict=True):
            ensure(recorded["utc"] == src["samples"][j][0], "endpoint")
            _, e, n = frames[j]
            _, _, distance, _, _, _, a, b0, theta, _ = rows[j]
            k = distance * AU * angles
            c, s = trig(theta * PI / 180)
            maj = scale(a * k, add(scale(c, e), scale(s, n)))
            minor = scale(b0 * k, add(scale(-s, e), scale(c, n)))
            # The maximizer on the parametric ellipse has parameter
            # proportional to the two dot products with the closest-point ray.
            z = unit((scalar(maj, across), scalar(minor, across)))
            boundary = add(scale(z[0], maj), scale(z[1], minor))
            check(recorded["cross_km"], scalar(boundary, across), "ellipse projection")
            check(recorded["major_km"], norm(maj), "major")
            check(recorded["minor_km"], norm(minor), "minor")
            ensure(recorded["angle_deg"] == theta, "orientation")
            factor = (size(a) ** 2 + size(b0) ** 2).sqrt() + (a + size(a)) * size(
                theta
            ) * PI / 180
            up(
                recorded["axis_print_km"],
                factor * k + size(distance) * AU * angles * (a + factor),
                "ellipse precision",
            )
    return len(stars)


def audit(result):
    with localcontext() as ctx:
        ctx.prec = 54
        return verify(result)


if __name__ == "__main__":
    print(
        audit(load("track/comparison.json")),
        "lines of sight replayed in Cartesian space. ABSTAIN.",
    )
