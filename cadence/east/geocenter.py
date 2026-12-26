"""Compare two geocentric constructions. Never return a local path correction."""

import argparse
import json
import math as m
from decimal import Decimal as D
from itertools import pairwise, product

from field.catalog import digest, encode, require
from track import compare as c
from track import source as s

from . import orbit, sources, stellar

HOME = sources.HOME
RESULT = HOME / "geocenter.json"
SAMPLES = "4a879a93f7241c99a31ebdc27bacacc81fb9305827d2137ee24d7ab40af563a7"
STELLAR = "ad4e9369b608140c93bd756c7d7413d599871722ee1ce800b66568971a26b786"
STEP = 15
REF = 193  # 15:57:13 minus 15:54:00, seconds
DEG = m.pi / 180


def frozen():
    raw = (HOME / "forecast.json").read_bytes()
    require(
        digest(raw)
        == "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
        "changed forecast",
    )
    forecast = json.loads(raw)
    timing = (HOME / "clock.json").read_bytes()
    require(
        digest(timing) == forecast["inputs"]["cadence/east/clock.json"], "changed clock"
    )
    times = forecast["recording_utc"]
    require(
        times == json.loads(timing)["utc"] == ["15:54:45", "16:00:15"]
        and forecast["null_action"] == "ABSTAIN"
        and not forecast["exclusions"],
        "operational change",
    )
    return {
        "forecast_sha256": digest(raw),
        "clock_sha256": digest(timing),
        "recording_utc": times,
    }


def inputs():
    orbit.check_plan()
    target = sources.inputs()[0]
    require(
        target["astrometric"] == "06 29 50.6175 +21 33 00.019"
        and target["pa_deg"] == "1.08"
        and target["printed"] == "2026-12-30T15:57:13.0Z"
        and target["ca_arcsec"] == "0.152"
        and target["distance_au"] == "2.1905"
        and target["velocity_kms"] == "-14.95",
        "chart inputs",
    )
    captured, regional = [
        (HOME / k).read_bytes() for k in ("horizons.json", "stellar.json")
    ]
    require(
        digest(captured) == SAMPLES and digest(regional) == STELLAR, "different inputs"
    )
    obs = json.loads(captured)
    orbit.previous(obs)
    require(
        obs["url"] == s.EAST_URL
        and obs["columns"] == ["utc", *s.LABELS]
        and [r[0] for r in obs["samples"]] == s.EAST_TIMES,
        "different request or sample grid",
    )
    return target, [r[1:] for r in obs["samples"]], json.loads(regional)


def basis(target):
    alpha = float(target["pa_deg"]) * DEG
    normal = m.sin(alpha), m.cos(alpha)
    tangent = -normal[1], normal[0]
    b = (
        float(target["distance_au"])
        * c.AU
        * m.sin(float(target["ca_arcsec"]) * c.ARCSEC)
    )
    return normal, tangent, b, -float(target["velocity_kms"])


def projections(sol, rows, star):
    n = sol["normal"]
    directions = [n, (-n[1], n[0])]
    pairs = []
    for r in rows:
        values = s.numbers(r, east=True)
        scale = values[2] * c.AU * c.ARCSEC
        a, b, angle = values[6:9]
        u, v, dt = map(c.radius, r[6:9])
        sigma = m.hypot(u, v) + (a + u) * dt * DEG
        ang = angle * DEG
        ca, sa = m.cos(ang), m.sin(ang)
        require(
            abs(m.hypot(a * ca, b * sa) - values[4]) <= c.radius(r[4]) + sigma
            and abs(m.hypot(a * sa, b * ca) - values[5]) <= c.radius(r[5]) + sigma
            and abs(m.pi * a * b - values[9])
            <= c.radius(r[9]) + m.pi * (a * v + b * u + u * v),
            "inconsistent ellipse",
        )
        pair = []
        for d in directions:
            x, y = c.coord_normal(star, d, values)
            size = scale * m.hypot(a * (ca * x + sa * y), b * (ca * y - sa * x))
            pair.append(round(size, 7))
        pairs.append(pair)
    return pairs


def stress(sol, rows, points, star_error):
    """All 29 sample positions move. Only one star rotation is permitted."""
    # The operator norm of the change in the projection onto the two
    # basis vectors is at most the sum of the two rotation magnitudes.
    distance = c.AU * max(float(r[2]) for r in rows)
    sample_error = max(map(c.point_error, rows)) + 1e-6
    eps = sample_error + distance * star_error
    values = [s.numbers(r, east=True) for r in rows]
    speeds = [
        c.AU
        * (
            abs(v[2] - u[2])
            + max(v[2], u[2]) * DEG * (abs(v[0] - u[0]) + abs(v[1] - u[1]))
        )
        / STEP
        for u, v in pairwise(values)
    ]
    eta = 2 * sample_error / STEP + max(speeds) * star_error
    speed = sol["v"]
    require(eta < speed, "may reverse")
    # Exclude all competing segments by the sign of distance squared's
    # derivative at the endpoint closest in time to the nominal minimum.
    margins = []
    for i, (p, q) in enumerate(pairwise(points)):
        if i == sol["segment"]:
            continue
        velocity = tuple((y - x) / STEP for x, y in zip(p, q, strict=True))
        z, sign = (q, -1) if i < sol["segment"] else (p, 1)
        budget = eps * (m.hypot(*velocity) + eta) + m.hypot(*z) * eta
        margins.append(sign * m.sumprod(z, velocity) - budget)
    shift = (sol["b"] * eta + eps * (speed + eta)) / (speed - eta) ** 2
    require(min(margins) > 1 and shift < sol["edge_s"], "unisolated minimum")
    # The direction and distance at each sample also enter the support.
    bounds = []
    for r, w in zip(rows, values, strict=True):
        a = w[6]
        da, db, dt = map(c.radius, r[6:9])
        axis = m.hypot(da, db) + (a + da) * dt * DEG
        dr = c.radius(r[2])
        frame = (c.radius(r[0]) + c.radius(r[1])) * DEG
        direction = frame + star_error + 2 * eta / (speed - eta)
        bounds.append(
            c.AU * c.ARCSEC * (dr * a + (w[2] + dr) * (axis + direction * (a + da)))
        )
    return {
        "impact_km": c.ceiling(eps),
        "time_s": c.ceiling(shift),
        "speed_kms": c.ceiling(eta),
        "support_km": c.ceiling(max(bounds) + 1e-7),
    }


def positions(rows, chart, dx=0, dy=0):
    """Subtract printed angles before rounding the tiny differences to float."""
    h, minute, sec, d, arcmin, arcsec = map(D, chart.split())
    a0 = (3600 * h + 60 * minute + sec) / 240 + dx * D(".00075") / 3600
    d0 = d + arcmin / 60 + (arcsec + dy * D(".0005")) / 3600
    sd = m.sin(float(d0) * DEG)
    result = []
    for row in rows:
        a, dec, r = map(D, row[:3])
        da = float(a - a0) * DEG
        dd = float(dec - d0) * DEG
        cb = m.cos(float(dec) * DEG)
        k = c.AU * float(r)
        result.append(
            (k * m.sin(da) * cb, k * (m.sin(dd) + 2 * m.sin(da / 2) ** 2 * sd * cb))
        )
    return result


def analyze():
    target, rows, regional = inputs()
    star = c.reference(target["astrometric"])
    normal, tangent, b, speed = basis(target)
    points = positions(rows, target["astrometric"])
    fit = c.closest(points, STEP)
    closest = []
    for stride in (1, 2, 4):
        sol = c.closest(points[::stride], stride * STEP)
        closest.append(
            {
                "step_s": stride * STEP,
                "segment": sol["segment"],
                "distance_km": round(sol["b"], 8),
                "delta_impact_km": round(sol["b"] - b, 8),
                "delta_time_s": round(sol["s"] - REF, 8),
                "speed_kms": round(sol["v"], 8),
                "normal_deg": round(m.degrees(m.atan2(*sol["normal"])), 8),
            }
        )
    # Calculate a literal chart-line comparison in these axes. Agreement
    # of the chart's PA convention with the astrometric axes is unassumed.
    residuals = []
    for j, point in enumerate(points):
        t = j * STEP - REF
        residuals.append(
            [
                t,
                round(m.sumprod(point, normal) - b, 7),
                round(m.sumprod(point, tangent) - speed * t, 7),
            ]
        )
    supports = projections(fit, rows, star)
    # Only normal offsets are available from the two fits. Show their
    # effect on one common coordinate, at the reference epoch.
    z = fit["segment"]
    frac = (REF - STEP * z) / STEP
    require(0 < frac < 1, "wrong bracket")
    chart_residual = (
        m.sumprod(
            [1 - frac, frac],
            [m.sumprod(p, normal) for p in points[z : z + 2]],
        )
        - b
    )
    (other,) = regional["dr4_associations"]
    scenarios = {
        name: round(chart_residual - shift, 7)
        for name, shift in (
            ("printed", 0),
            ("dr3", regional["dr3"]["motion"]["cross_relative_to_chart_km"]),
            ("dr4", other["motion"]["cross_relative_to_chart_km"]),
        )
    }
    corners = []
    for a, d in product((-1, 1), repeat=2):
        alt = c.closest(positions(rows, target["astrometric"], a, d), STEP)
        corners.append([a, d, round(alt["b"] - b, 7), round(alt["s"] - REF, 7)])
    sparse_change = abs(closest[0]["distance_km"] - closest[2]["distance_km"])
    return {
        "checked": {
            "orbit": "JPL79",
            "abs_time_lt_1s": abs(fit["s"] - REF) < 1,
            "abs_impact_lt_5km": abs(fit["b"] - b) < 5,
            "abs_sparse_difference_lt_100m": sparse_change < 0.1,
        },
        "projected_chart_km": round(b, 8),
        "samples_sha256": SAMPLES,
        "plan_sha256": orbit.PLAN,
        "chart_sha256": stellar.CHART["chart_sha256"],
        "stellar_sha256": STELLAR,
        **frozen(),
        "grid": closest,
        "seconds_northward_along_km": residuals,
        "reference_normal_residual_km": scenarios,
        "orbit_ellipse_normal_along_km": supports,
        "sample_print_limits": stress(fit, rows, points, 0),
        "sample_and_star_print_limits": stress(fit, rows, points, 0.00125 * c.ARCSEC),
        "ra_dec_signs_delta_impact_km_time_s": corners,
        "action": "ABSTAIN",
        "event": 111934,
        "confirmed_sites": 0,
        "field_validation": False,
        "exclusion": False,
        "path_update": False,
    }


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--record", action="store_true")
    args = cmd.parse_args()
    report = analyze()
    content = encode(report)
    if args.record:
        with RESULT.open("xb") as f:
            f.write(content)
    require(content == RESULT.read_bytes(), "different sensitivity report")
    print(report["grid"])
    print(report["checked"], digest(content))
    print("Geocentric consistency only. ABSTAIN.")
