"""Geocentric sensitivity of the public Aeolia inputs. This cannot clear a station."""

import argparse
import itertools
import json
import math
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from math import atan2, cos, hypot, radians, sin
from pathlib import Path

from .source import LABELS, ROOT, TIMES, URL, numbers, read, require

FOLDER = ROOT / "track"
SNAPSHOT = FOLDER / "horizons.json"
REPORT = FOLDER / "comparison.json"
AU = 149597870.7
ARCSEC = radians(1 / 3600)
FILES = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "field/regional.json": "6f77c6c4e3a680206188f26f6a319bb570a297e94098ae04e40c037f4cdfda3f",
    "track/horizons.json": "3f931aae9bbdea8936fc6702440e0899d9b38e697cdb59acdd5cfd18b2fa5d84",
}


def inputs(path):
    raw = (ROOT / path).read_bytes()
    require(sha256(raw).hexdigest() == FILES[path], "changed input " + path)
    return json.loads(raw)


def reference(text):
    h, m, s, d, t, u = map(float, text.split())
    require(0 <= h < 24 and d > 0, "expected positive declination")
    return radians(15 * (h + m / 60 + s / 3600)), radians(d + t / 60 + u / 3600)


def alternatives():
    catalog = inputs("field/regional.json")["catalog_layers"]
    choices = {"printed": (0, 0)}
    for layer in ("dr3", "dr4"):
        for row in catalog[layer]:
            name = layer
            if layer == "dr4":
                name += "_probable" if row["probable_association"] else "_other"
            offset = row["linear_projection"]
            require(name not in choices, "ambiguous scenario")
            choices[name] = (offset["delta_east_mas"], offset["delta_north_mas"])
    require(len(choices) == 4, "keep every supplied line of sight")
    return choices


def inverse(ra, dec, east_mas, north_mas):
    # The regional fields are tangent coordinates, not coordinate increments.
    x = east_mas * ARCSEC / 1000
    y = north_mas * ARCSEC / 1000
    u = cos(dec) - y * sin(dec)
    return ra + atan2(x, u), atan2(sin(dec) + y * cos(dec), hypot(u, x))


def position(row, star):
    a, d, q, *_ = row
    ra, dec = star
    da = radians(a) - ra
    b = radians(d)
    x = sin(da) * cos(b)
    y = sin(b - dec) + 2 * sin(da / 2) ** 2 * cos(b) * sin(dec)
    return x * q * AU, y * q * AU


def closest(points, step):
    lines = []
    for i, ((x, y), (u, w)) in enumerate(itertools.pairwise(points)):
        vx = (u - x) / step
        vy = (w - y) / step
        speed = hypot(vx, vy)
        require(vx < 0, "expected westward motion")
        t = min(step, max(0, -(x * vx + y * vy) / speed**2))
        b = hypot(x + vx * t, y + vy * t)
        lines.append((b, i, t, speed, vy / speed, -vx / speed))
    lines.sort()
    b, i, t, v, p, q = lines[0]
    require(
        0 < t < step and q > 0 and points[i][1] > 0,
        "interior northern solution required",
    )
    return {
        "b": b,
        "s": i * step + t,
        "v": v,
        "normal": (p, q),
        "segment": i,
        "edge_s": min(t, step - t),
        "gap": lines[1][0] - b,
    }


def radius(text):
    return 0.5 * 10.0 ** Decimal(text).as_tuple().exponent


def point_error(values):
    """Bound perturbing the printed range and angles by half a last place each."""
    a, d, r = map(radius, values[:3])
    return AU * (r + (float(values[2]) + r) * radians(a + d))


def round_limit(sol, eps, step):
    """Uniform displacement <= eps, speed perturbation <= 2 eps / step."""
    v = sol["v"]
    change = 2 * eps / step
    require(
        change < v and sol["gap"] > 2 * eps, "printed data do not isolate one segment"
    )
    dt = (sol["b"] * change + eps * (v + change)) / (v - change) ** 2
    require(sol["edge_s"] > dt, "rounding may reach a knot")
    return {"impact_km": eps, "closest_s": dt, "speed_kms": change}


def directions(ra, dec):
    return (-sin(ra), cos(ra), 0), (-cos(ra) * sin(dec), -sin(ra) * sin(dec), cos(dec))


def coord_normal(star, normal, row):
    # Rotate the chosen fixed sky-plane normal into the instantaneous local
    # tangent frame before projecting the formal ellipse at the sample.
    e, n = directions(*star)
    fixed = [normal[0] * x + normal[1] * y for x, y in zip(e, n, strict=True)]
    return tuple(
        math.sumprod(fixed, axis) for axis in directions(*map(radians, row[:2]))
    )


def ellipse(strings, normal):
    _, _, r, _, east, north, a, b, angle, area = numbers(strings)
    c = cos(radians(angle))
    s = sin(radians(angle))
    # Check both sky-coordinate marginals and the area with allowances for
    # all printed units. Theta increases from the east basis towards north.
    da, db, dt = map(radius, strings[6:9])
    uniform = hypot(da, db) + (a + da) * radians(dt)
    require(
        abs(hypot(a * c, b * s) - east) <= radius(strings[4]) + uniform
        and abs(hypot(a * s, b * c) - north) <= radius(strings[5]) + uniform,
        "coordinate uncertainties inconsistent with ellipse",
    )
    require(
        abs(math.pi * a * b - area)
        <= radius(strings[9]) + math.pi * (a * db + b * da + da * db),
        "area inconsistent with ellipse",
    )
    x, y = normal
    support = hypot(a * (c * x + s * y), b * (c * y - s * x))
    km = r * AU * ARCSEC
    return {
        "cross_km": round(support * km, 6),
        "major_km": round(a * km, 6),
        "minor_km": round(b * km, 6),
        "angle_deg": angle,
        "axis_print_km": ceiling(
            uniform * km + radius(strings[2]) * AU * ARCSEC * (a + uniform)
        ),
    }


def ceiling(x):
    return math.ceil(x * 1e6) / 1e6


def analyze(doc):
    require(doc["url"] == URL and doc["columns"] == ["utc", *LABELS], "wrong query")
    require([s[0] for s in doc["samples"]] == TIMES, "wrong time series")
    series = [s[1:] for s in doc["samples"]]
    table = [numbers(z) for z in series]
    event = inputs("event.json")
    ca = datetime.fromisoformat(event["ca_utc"])
    t0 = (ca - ca.replace(hour=0, minute=34, second=0, microsecond=0)).total_seconds()
    reference_km = event["ca_arcsec"] * event["distance_au"] * AU * ARCSEC
    star = reference(event["icrf"])
    eps = max(map(point_error, series))
    scenarios = {}
    for name, offset in alternatives().items():
        direction = inverse(*star, *offset)
        positions = [position(row, direction) for row in table]
        sol = closest(positions, 60)
        sparse = closest(positions[::2], 120)
        residuals = [
            math.dist(
                positions[j],
                [
                    (x + y) / 2
                    for x, y in zip(positions[j - 1], positions[j + 1], strict=True)
                ],
            )
            for j in range(1, len(positions), 2)
        ]
        out = round_limit(sol, eps, 60)
        end = []
        for j in (sol["segment"], sol["segment"] + 1):
            normal = coord_normal(direction, sol["normal"], table[j])
            end.append({"utc": TIMES[j], **ellipse(series[j], normal)})
        scenarios[name] = {
            "impact_km": round(sol["b"], 6),
            "delta_impact_km": round(sol["b"] - reference_km, 6),
            "delta_utc_s": round(sol["s"] - t0, 6),
            "speed_kms": round(sol["v"], 6),
            "published_sample_rounding": {
                k: ceiling(value) for k, value in out.items()
            },
            "coarsen_120s": {
                "delta_impact_km": round(sparse["b"] - sol["b"], 6),
                "delta_time_s": round(sparse["s"] - sol["s"], 6),
                "max_midpoint_residual_km": ceiling(max(residuals)),
            },
            "formal_projection": end,
        }
    theta = event["ca_arcsec"]
    r = event["distance_au"]
    return {
        "status": "ABSTAIN",
        "stations_cleared": 0,
        "field_validation": False,
        "orbit": doc["orbit"],
        "same_solution_number": doc["orbit"] == event["ephemeris"],
        "raw_response": doc["sha256"],
        "input_sha256": {k: FILES[k] for k in ("event.json", "field/regional.json")},
        "frozen_impact_km": round(reference_km, 6),
        "frozen_speed_kms": abs(event["speed_kms"]),
        "chart_print_impact_km": ceiling(
            AU * ARCSEC * ((r + 0.00005) * 0.0005 + 0.00005 * theta)
        ),
        "star_print_impact_km": ceiling(
            AU
            * ARCSEC
            * max(q[2] + radius(s[2]) for q, s in zip(table, series, strict=True))
            * 0.00125
        ),
        "scenarios": scenarios,
    }


def render(doc):
    return json.dumps(analyze(doc), allow_nan=False, sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--raw",
        type=Path,
        help="compare a fresh response without altering the saved result",
    )
    mode.add_argument(
        "--write", action="store_true", help="create the pinned comparison once"
    )
    args = parser.parse_args()
    if args.raw:
        print(render(read(args.raw.read_bytes())), end="")
    else:
        current = render(inputs("track/horizons.json"))
        if args.write:
            with REPORT.open("x") as out:
                out.write(current)
        require(REPORT.read_text() == current, "stale geocentric check")
        print("Geocentric replay matched. ABSTAIN. No site cleared.")
