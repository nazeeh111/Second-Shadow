"""Exact uniform-phase integrals in a deliberately static, single-star sensitivity study."""

import json
from math import asin, cos, pi, radians, sin, sqrt

from geometry import base, pa, sex


def projection():
    # Rotation pole, ecliptic J2000 -> ICRF. Project the plane normal onto the pole.
    l, b, e = map(radians, [133, 17, 23.4392911])
    x, y, z = cos(b) * cos(l), cos(b) * sin(l), sin(b)
    pole = (x, cos(e) * y - sin(e) * z, sin(e) * y + cos(e) * z)
    a = radians(15 * sex([6, 39, 6.417]))
    d = radians(sex([21, 31, 3.839]))
    east = (-sin(a), cos(a), 0)
    north = (-sin(d) * cos(a), -sin(d) * sin(a), cos(d))
    dot = sum(p * (sin(pa) * u + cos(pa) * v) for p, u, v in zip(pole, east, north))
    return sqrt(1 - dot * dot)


def intervals(ys, err, R, r):
    result = []
    for y in sorted(ys):
        if abs(y - err) <= R:
            continue
        l, h = y - err - r, y - err + r
        if result and result[-1][1] >= l:
            result[-1][1] = h
        else:
            result.append([l, h])
    return result


def pzero(ys, R, r, a):
    amp = a * projection()

    def F(x):
        return asin(min(1, max(-1, x / amp))) / pi

    p = [
        1 - sum(F(h) - F(l) for l, h in intervals(ys, err, R, r))
        for err in (-10, 0, 10)
    ]
    return dict(P0=p, weighted=(p[0] + 2 * p[1] + p[2]) / 4)


def scenarios(plans):
    out = {}
    for s in json.loads((base / "gaia/scales.json").read_text())["conditional_scales"]:
        key = s["branch"] + "_" + s["radius_convention"]
        out[key] = {
            name: pzero(
                ys,
                s["primary_radius_km"],
                s["satellite_diameter_km"] / 2,
                s["separation_km"],
            )
            for name, ys in plans.items()
        }
    return out


if __name__ == "__main__":
    b = json.loads((base / "certificate.json").read_text())["hypothetical"]["budgets"]
    plans = {n + "_" + k: v["km"] for n, g in b.items() for k, v in g.items()}
    res = scenarios(plans)
    print(projection())
    for k, r in res.items():
        print(
            k, {m: round(t["weighted"], 4) for m, t in r.items() if m.startswith("9")}
        )
    (base / "equator.json").write_text(json.dumps(res, indent=2) + "\n")
