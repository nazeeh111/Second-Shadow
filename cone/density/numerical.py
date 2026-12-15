"""Numerical cross-check of every density witness. This is not an interval proof."""

import csv
import json
from math import asin, cos, hypot, pi, radians, sin
from pathlib import Path

from geometry import plane

HERE = Path(__file__).resolve().parent


def vector(x, y):
    return tuple(a + b for a, b in zip(x, y, strict=True))


def scale(t, x):
    return tuple(t * v for v in x)


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def normalized(x):
    return scale(1 / hypot(*x), x)


def cross(x, y):
    return tuple(
        x[(j + 1) % 3] * y[(j + 2) % 3] - x[(j + 2) % 3] * y[(j + 1) % 3]
        for j in range(3)
    )


def coordinates():
    doc = json.loads((HERE.parents[1] / "event.json").read_bytes())
    h, m, s, d, p, q = map(float, doc["icrf"].split())
    alpha = radians(15 * (h + m / 60 + s / 3600))
    dec = radians(d + p / 60 + q / 3600)
    position = radians(doc["pa_deg"])
    sight = (cos(dec) * cos(alpha), cos(dec) * sin(alpha), sin(dec))
    east = normalized(cross((0, 0, 1), sight))
    north = cross(sight, east)
    n = vector(scale(cos(position), north), scale(sin(position), east))
    x = cross(n, sight)
    az, el, eps = map(radians, (133, 17, 23.4392911))
    c = (cos(az) * cos(el), sin(az) * cos(el), sin(el))
    h = (c[0], c[1] * cos(eps) - c[2] * sin(eps), c[1] * sin(eps) + c[2] * cos(eps))
    tangent = normalized(vector(n, scale(-dot(n, h), h)))
    pole = normalized(
        vector(scale(cos(radians(10)), h), scale(-sin(radians(10)), tangent))
    )
    e1 = normalized(vector(n, scale(-dot(n, pole), pole)))
    return x, n, e1, cross(pole, e1)


def replay():
    x, n, e1, e2 = coordinates()
    B = 19.99 * 4.7762 / (1 + 0.0988**3)
    rate = 2 * pi / (14.685 * 3600)
    ids = []
    for height in json.loads((HERE / "certificate.json").read_bytes())[
        "witness_heights_mm"
    ]:
        height = height / 1e6
        q = min(94.72, max(-94.72, height))
        theta = asin(q / (B * dot(e1, n))) - pi / 2
        ref = vector(scale(B * cos(theta), e1), scale(B * sin(theta), e2))
        ids.append((theta, -30 + dot(ref, x) / 14.8, height - q))
    with (HERE / "simulated.csv").open() as f:
        sites = list(csv.DictReader(f))
    differences = []
    errors = []
    for index, site in enumerate(sites):
        lat, lon = float(site["lat_N"]), float(site["lon_E"])
        residual = []
        for angle, origin, b in ids:
            t = -30.0
            for _ in range(8):
                along, normal, _ = plane(lat, lon, t)
                a = angle + rate * (t - origin)
                p = vector(scale(B * cos(a), e1), scale(B * sin(a), e2))
                shift = (dot(x, p) - along) / 14.8
                t += shift
            if abs(shift) > 1e-8 or not -42 < t < -18:
                raise ValueError("unbracketed crossing")
            residual.append(dot(n, p) + b - normal)
        differences.append(min(y - z for y, z in zip(residual[1:], residual)))
        hits = [i for i, v in enumerate(residual) if abs(v) <= 0.95]
        if hits != [index % len(ids)]:
            raise ValueError("unexpected witness assignment")
        errors.append(abs(residual[hits[0]]))
    if len(sites) != 222 or len(ids) != 111 or min(differences) <= 1.90:
        raise ValueError("reproduction mismatch")
    return len(sites) * len(ids), min(differences), max(errors)


if __name__ == "__main__":
    print(replay(), "floating-point check only. ABSTAIN")
