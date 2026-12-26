"""Independent Cartesian replay of the December 30 public geocentric calculation."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from decimal import localcontext
from itertools import pairwise, product
from pathlib import Path

from track.independent import (
    AU,
    PI,
    add,
    ensure,
    foot,
    norm,
    scalar,
    scale,
    size,
    triad,
    trig,
    unit,
)

BASE = Path(__file__).resolve().parent
FILES = {
    "clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "horizons.json": "4a879a93f7241c99a31ebdc27bacacc81fb9305827d2137ee24d7ab40af563a7",
    "stellar.json": "ad4e9369b608140c93bd756c7d7413d599871722ee1ce800b66568971a26b786",
    "ephemeris-plan.md": "d65c538654e916672530b4e1d2b549b76ae1c1fc0a28557e072bc562be5ee01d",
    "chart.json": "bbcdc4dac6bf14a0f412de4913968bd55648933e99366129df1735c414cbad45",
    "../chart.json": "8a037f9c76c148fbcd955e5390f482357026ee99794141a0a330ea3d5fd1e6e3",
    "../targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
}


def load(key):
    return json.loads((BASE / key).read_bytes(), parse_float=D)


def near(value, ref, label):
    ensure(type(value) in (D, int) and abs(value - ref) < D("0.00000006"), label)


def minus(a, b):
    return add(a, scale(-1, b))


def project(points, direction):
    return [minus(x, scale(scalar(x, direction), direction)) for x in points]


def check_print(report, rows, ray, samples, best, extra):
    """Use the full Cartesian chord speed to bound changes in the projection."""
    rad = PI / 180
    arc = rad / 3600
    loose = D("0.000001")
    rho = max(v[2] for v in rows) * AU
    error = (
        max(
            AU * (size(r) + rad * (r + size(r)) * (size(a) + size(b)))
            for a, b, r, *_ in rows
        )
        + loose
    )
    e = error + extra * rho
    rate = 2 * error / 15 + extra * max(
        norm(minus(b, a)) / 15 for a, b in pairwise(samples)
    )
    dist, t, speed, slot, _ = best
    floor = speed - rate
    dt = (dist * rate + e * (speed + rate)) / floor**2
    ensure(floor > 0 and 15 * slot < t - dt < t + dt < 15 * (slot + 1), "interior")
    # An angular change from 0.715 to 0.721 degrees would require
    # a larger unit-normal displacement than allowed by the print model.
    ensure(trig(D("0.006") * rad / 2)[1] > rate / floor, "direction allowance")
    path = project(samples, ray)
    for i, (a, b) in enumerate(pairwise(path)):
        if i == slot:
            continue
        w = minus(b, a)
        p = b if i < slot else a
        direction = -1 if i < slot else 1
        ensure(
            direction * scalar(p, w) > norm(w) * e + (norm(p) + e) * 15 * rate,
            "competing segment",
        )
    err = []
    for a, b, r, _, _, _, major, minor, theta, _ in rows:
        variation = extra + rad * (size(a) + size(b) + size(theta)) + 2 * rate / floor
        change = (size(major) ** 2 + size(minor) ** 2).sqrt()
        change += (major + size(major)) * variation
        err.append(arc * AU * (major * size(r) + (r + size(r)) * change))
    for k, needed in [
        ("time_s", dt),
        ("speed_kms", rate),
        ("impact_km", e),
        ("support_km", max(err) + D("0.0000001")),
    ]:
        ensure(needed <= report[k] <= needed + 2 * loose, "print budget " + k)


def verify(result):
    for name, sha in FILES.items():
        ensure(hashlib.sha256((BASE / name).read_bytes()).hexdigest() == sha, name)
    base = load("forecast.json")
    clock = load("clock.json")
    obj = load("horizons.json")
    field = load("stellar.json")
    chart = load("../chart.json")["gm30"]
    star = load("../targets.json")["gm30"]
    ensure(
        result["event"] == 111934
        and star["star"] == field["dr3_id"]
        and result["confirmed_sites"] == 0
        and type(result["confirmed_sites"]) is int
        and all(
            result[k] is False for k in ("field_validation", "exclusion", "path_update")
        )
        and result["clock_sha256"]
        == FILES["clock.json"]
        == base["inputs"]["cadence/east/clock.json"]
        and result["forecast_sha256"] == FILES["forecast.json"]
        and result["recording_utc"]
        == base["recording_utc"]
        == clock["utc"]
        == ["15:54:45", "16:00:15"]
        and base["event"] == clock["event"] == 111934
        and base["null_action"] == clock["status"] == "ABSTAIN"
        and base["exclusions"] == []
        and result["action"] == "ABSTAIN"
        and obj["orbit"] == "JPL79"
        and obj["earth"] == "DE441"
        and result["chart_sha256"] == load("chart.json")["chart_sha256"]
        and result["stellar_sha256"] == FILES["stellar.json"]
        and result["samples_sha256"] == FILES["horizons.json"]
        and result["plan_sha256"] == FILES["ephemeris-plan.md"],
        "identity and scope",
    )
    stamps = [
        datetime.fromisoformat(row[0].replace("-Dec-", "-12-") + "Z")
        for row in obj["samples"]
    ]
    ensure(
        stamps
        == [
            datetime(2026, 12, 30, 15, 54, tzinfo=UTC) + timedelta(seconds=15 * j)
            for j in range(29)
        ],
        "sample times",
    )
    t0 = D((datetime.fromisoformat(chart["printed"]) - stamps[0]).total_seconds())
    rows = [list(map(D, v[1:])) for v in obj["samples"]]
    rad = PI / 180
    arc = rad / 3600
    h, mi, s, d, m, u = map(D, star["astrometric"].split())
    alpha = (3600 * h + 60 * mi + s) / 240
    delta = d + m / 60 + u / 3600
    ray, east, north = triad(alpha, delta)
    frames = [triad(row[0], row[1]) for row in rows]
    samples = [
        scale(row[2] * AU, xyz[0]) for row, xyz in zip(rows, frames, strict=True)
    ]
    path = project(samples, ray)
    chart_b = trig(D(chart["ca_arcsec"]) * arc)[1] * D(star["distance_au"]) * AU
    near(result["projected_chart_km"], chart_b, "chart impact")
    solutions = []
    for g, step in zip(result["grid"], (15, 30, 60), strict=True):
        out, _ = foot(path[:: step // 15], step)
        b, t, speed, slot, n = out
        ensure(
            slot == g["segment"] and step == g["step_s"] and scalar(n, north) > 0,
            "selected side",
        )
        near(g["distance_km"], b, "closest point")
        near(g["delta_impact_km"], b - chart_b, "impact residual")
        near(g["delta_time_s"], t - t0, "epoch residual")
        near(g["speed_kms"], speed, "sky velocity")
        ensure(0 < g["normal_deg"] < D(".715"), "normal quadrant")
        cosine, sine = trig(g["normal_deg"] * rad)
        ensure(
            abs(scalar(n, east) - sine) < D("1e-10")
            and abs(scalar(n, north) - cosine) < D("1e-10"),
            "normal angle",
        )
        solutions.append(out)
    b, t, speed, slot, n = solutions[0]
    v = unit(minus(path[slot + 1], path[slot]))
    check_print(result["sample_print_limits"], rows, ray, samples, solutions[0], D(0))
    check_print(
        result["sample_and_star_print_limits"],
        rows,
        ray,
        samples,
        solutions[0],
        D(".00125") * arc,
    )
    ca, sa = trig(D(chart["pa_deg"]) * rad)
    out = add(scale(ca, north), scale(sa, east))
    forward = add(scale(sa, north), scale(-ca, east))
    normal_res = []
    for j, (q, frame, row, errors, offsets) in enumerate(
        zip(
            path,
            frames,
            rows,
            result["orbit_ellipse_normal_along_km"],
            result["seconds_northward_along_km"],
            strict=True,
        )
    ):
        day = 15 * j - t0
        normal_res.append(scalar(q, out) - chart_b)
        ensure(offsets[0] == day and len(offsets) == 3, "residual epoch")
        near(offsets[1], normal_res[-1], "perpendicular displacement")
        near(
            offsets[2],
            scalar(q, forward) + D(star["velocity_kms"]) * day,
            "along displacement",
        )
        # Project the major and minor axis vectors into two fixed 3D directions.
        _, e, f = frame
        c, s = trig(row[8] * rad)
        maj = scale(row[6], add(scale(c, e), scale(s, f)))
        small = scale(row[7], add(scale(-s, e), scale(c, f)))
        for axis, obs in zip((n, v), errors, strict=True):
            radius = (scalar(axis, maj) ** 2 + scalar(axis, small) ** 2).sqrt()
            near(obs, row[2] * AU * arc * radius, "ellipse projection")
        for axis, reported in zip((e, f), row[4:6], strict=True):
            margin = max(size(row[6]), size(row[7])) + (
                row[6] + size(row[6])
            ) * rad * size(row[8])
            value = (scalar(axis, maj) ** 2 + scalar(axis, small) ** 2).sqrt()
            ensure(abs(value - reported) <= size(reported) + margin, "ellipse marginal")
        lo, hi = [
            PI * (row[6] + s * size(row[6])) * (row[7] + s * size(row[7]))
            for s in (-1, 1)
        ]
        ensure(lo - size(row[9]) <= row[9] <= hi + size(row[9]), "ellipse area")
    a = int(t0 // 15)
    frac = t0 / 15 - a
    cross = normal_res[a] * (1 - frac) + normal_res[a + 1] * frac
    regional = result["reference_normal_residual_km"]
    near(regional["printed"], cross, "normal at printed time")
    for name, fit in [("dr3", field["dr3"]), ("dr4", field["dr4_associations"][0])]:
        near(regional[name], cross - fit["motion"]["cross_relative_to_chart_km"], name)
    for (x, y), instance in zip(
        product((-1, 1), repeat=2),
        result["ra_dec_signs_delta_impact_km_time_s"],
        strict=True,
    ):
        axis = triad(alpha + x * D(".00075") / 3600, delta + y * D(".0005") / 3600)[0]
        (r, z, *_), _ = foot(project(samples, axis), 15)
        ensure([x, y] == instance[:2] and len(instance) == 4, "coordinate signs")
        near(instance[2], r - chart_b, "corner impact")
        near(instance[3], z - t0, "corner time")
    ensure(
        result["checked"]
        == {
            "orbit": obj["orbit"],
            "abs_impact_lt_5km": abs(b - chart_b) < 5,
            "abs_time_lt_1s": abs(t - t0) < 1,
            "abs_sparse_difference_lt_100m": abs(b - solutions[-1][0]) < D(".1"),
        },
        "predictions",
    )


def audit(result):
    with localcontext() as ctx:
        ctx.prec = 54
        verify(result)


if __name__ == "__main__":
    audit(load("geocenter.json"))
    print(
        "29 geocentric rays, three grids, two ellipse axes and four star corners checked. ABSTAIN."
    )
