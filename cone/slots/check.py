"""Certify interchangeable pairs directly from orbit witnesses and printed positions.

Only integer, rational and outward interval arithmetic enters the verdict.
The proposal search, host trigonometry and nominal centre grid are not used.
"""

import argparse
import csv
import io
import json
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, pairwise, product
from math import comb, floor
from pathlib import Path

from transit.earth import OMEGA, PI, RAD, interval, need, trig

from .. import check as cone
from .. import mixed
from .. import model as m
from ..density import check as density

HERE = Path(__file__).resolve().parent
PLAN = "bca31b426053e677a390d816e1f18a3a5fe3a306c1b370df1eabbbfdbd2409dc"
LOCK = "0e189455ec5a439a83ef69128af0095fef2893635857f9be33c6ec4f810c53f0"
NANODEG = 10**9
MICRO = 10**6
FAMILIES = ("full", "density")
MERIDIANS = {"A": Q(8), "B": Q("8.25")}


def family(name):
    """Return the support bounds and one allowed orbit family for a lower bound."""
    need(name in FAMILIES, "unknown family")
    limited = name == "density"
    if limited:
        need(
            sha256((density.HERE / "plan.md").read_bytes()).hexdigest() == density.SPEC,
            "density convention",
        )
        rows = density.support()
        need(
            all(
                (entry["support"] == "empty") == (entry["hours"] == list(m.PERIODS[0]))
                for entry in rows
            ),
            "incorrect period pruning",
        )
        radius, amplitude = density.BOUND, density.AMPLITUDE
    else:
        radius, amplitude = m.R, m.A
    hours = Q(m.PERIODS[int(limited)][0])
    omega = 2 * PI.hi / (hours * 3600)
    need(radius * omega <= m.V and amplitude < radius, "invalid motion limit")
    k = Q("0.0988")
    s = Q("4.7762" if limited else "4.95")
    period = Q("14.685" if limited else "7.058") * 3600
    left, right = map(Q, m.PERIODS[int(limited)])
    need(
        m.BRANCHES[0][0] == "0.0988"
        and Q(m.BRANCHES[0][2]) <= s <= Q(m.BRANCHES[0][3])
        and 3600 * left <= period <= 3600 * right,
        "outside first branch",
    )
    rho = density.rho(s, k, period)
    need(not limited or 800 <= rho.lo <= rho.hi <= 5500, "witness density")
    b = m.J.hi * s / (1 + k**3)
    a = b * m.orientation()[1]
    need(a.hi <= amplitude and b <= radius, "invalid witness scale")
    return {
        "radius": radius,
        "amp": amplitude,
        "v": radius * omega,
        "vy": amplitude * omega,
        "a": a,
        "b": b,
        "omega": 2 * PI / period,
        "rho": rho,
        "s": s,
        "hours": period / 3600,
    }


def monotonicity(event):
    # For meridional radius M > 0, (dr,dz)/dphi = M*(-sin phi,cos phi).
    # The derivative of the along projection is bounded in magnitude by M.
    # The implicit time displacement contributes at most M*(W+V)/(L-V)
    # to the derivative of the aligned normal residual.
    d, j, s = map(Q, event["apparent_dms"])
    sd, cd = trig((d + j / 60 + s / 3600) * RAD)
    sp, cp = trig(Q(event["pa_deg"]) * RAD)
    _, c = trig(interval(48, 52) * RAD)
    # The term cp*sin(dec)*sin(phi)*cos(hour angle) is nonnegative
    # by the angle checks in m.track, so it can be dropped.
    lower = (cp * c * cd).lo - sp.mag() - (m.W + m.V) / (m.L - m.V)
    need(lower > Q(1, 2) and sd.lo > 0 and cp.lo > 0, "latitude not ordered")
    # Coefficient norm for changes of the normal rotation rate with angle.
    coef = (sp * sp + (cp * sd) * (cp * sd)).sqrt().hi
    need(coef < 1, "normal speed coefficient")
    return lower, coef


def orbit(row, parameters):
    a = parameters["a"]
    b = parameters["b"]
    u, v, _ = mixed.coefficients()
    anchor = Q(row["anchor_us"], MICRO)
    q = Q(row["q_mm"], MICRO)
    shift = Q(row["dx_km"])
    offset = Q(row["dy_mm"], MICRO)
    sign = row["sine_sign"]
    sense = row["sense"]
    need(
        abs(q) < a.lo
        and -42 <= anchor <= -18
        and sign in (-1, 1)
        and sense in (-1, 1)
        and max(abs(shift), abs(offset)) <= m.SHIFT,
        "invalid witness",
    )
    x = interval(q) / a
    y = sign * (1 - x * x).sqrt()
    rate = parameters["omega"] * sense
    need(b * rate.mag() < m.V, "time derivative")

    def at(t):
        sn, cs = mixed.rotate((t - anchor) * rate)
        first, second = x * cs - y * sn, y * cs + x * sn
        return b * (u * first + v * second) + shift, a * first + offset

    return at


def rectangles(entries, parameters, frame):
    """Prove necessary latitude intervals under zero along-station errors."""
    boxes = []
    margins = []
    for row in entries:
        w = {key: int(x) for key, x in row.items()}
        at = orbit(w, parameters)
        box = []
        for key, lon in MERIDIANS.items():
            points = []
            for edge, side in (("low", -1), ("high", 1)):
                label = key + "_" + edge
                phi = w[label + "_ndeg"]
                t = Q(w[label + "_us"], MICRO)
                need(
                    48 * NANODEG <= phi <= 52 * NANODEG and -42 <= t <= -18,
                    "invalid inverse",
                )
                site = {"lat_N": Q(phi, NANODEG), "lon_E": lon}
                value = side * mixed.align(site, frame, at, t)
                need(value.lo > m.LIMIT, "latitude cutoff has no certificate")
                margins.append(value.lo - m.LIMIT)
                points.append(phi)
            need(points[0] < points[1], "unordered latitude box")
            box.append(points)
        boxes.append(box)
    return boxes, min(margins)


def packing(boxes):
    # Any one pair serving two states would be in the intersection of their
    # closed outer rectangles, including when its latitudes are unordered.
    distances = []
    for a, b in combinations(boxes, 2):
        gaps = [max(x[0] - y[1], y[0] - x[1]) for x, y in zip(a, b, strict=True)]
        need(max(gaps) > 0, "intersecting admissible rectangles")
        distances.append(max(gaps))
    return {
        "pairs_required": len(boxes),
        "incompatibilities": len(distances),
        "separation_ndeg": min(distances),
    }


def step(a, b, rates, parameters, coef):
    # Compare equal elapsed shifts from the two nominal crossing times.
    dt = (a["t"] - b["t"]).mag()
    dr = (a["r"] - b["r"]).mag()
    phase = abs(a["lon"] - b["lon"]) * RAD.hi + dt * OMEGA.hi
    motion = OMEGA.hi * max(a["r"].hi, b["r"].hi) * phase
    dx = dr * rates[0] + motion
    dy = dr * rates[1] + motion * coef
    speed = parameters["v"]
    du = (2 * m.ERR + speed * dt + m.U * dx) / (m.L - speed)
    pad = 2 * m.ERR + dy * m.U + m.W * du + parameters["vy"] * (dt + du)
    return b["z"] - a["z"] + interval(-pad, pad)


def extent(p):
    c = m.W / m.L
    diff = p["radius"] ** 2 - p["amp"] ** 2
    need(diff > (c * p["amp"]) ** 2, "support maximum")
    return p["amp"] + m.SHIFT + c * (m.SHIFT + m.ERR + interval(diff).sqrt().hi)


def rows(data, tag, n, frame):
    need(len(data) == 2 * n, "wrong station count")
    groups = []
    for r, (key, lon) in enumerate(MERIDIANS.items()):
        part = data[r * n : (r + 1) * n]
        need(
            all(
                q["ID"] == f"{tag}{key}{i:03d}"
                and q["status"] == "SIMULATED"
                and Q(q["lon_E"]) == lon
                for i, q in enumerate(part, 1)
            ),
            "wrong site assignment",
        )
        groups.append([m.enclose(q, frame) for q in part])
    return list(zip(*groups, strict=True))


def coverage(pairs, rates, p, coef):
    support = extent(p)
    end = min(
        *[m.LIMIT - v["z"].hi - support for v in pairs[0]],
        *[m.LIMIT + v["z"].lo - support for v in pairs[-1]],
    )
    increments = [
        step(a, b, rates, p, coef)
        for first, second in pairwise(pairs)
        for a, b in product(first, second)
    ]
    slack = 2 * m.CORE - max(v.hi for v in increments)
    passes = min(end, slack) > 0 and min(v.lo for v in increments) > 0
    return {
        "passes": passes,
        "endpoint_um": floor(end * 10**9),
        "spacing_um": floor(slack * 10**9),
        "tested_steps": len(increments),
        "failed_steps": sum(v.hi >= 2 * m.CORE or v.lo <= 0 for v in increments),
        "smallest_step_mm": floor(min(v.lo for v in increments) * MICRO),
    }


def unique_hits(pairs, p):
    # At -30 s choose an attainable height on the circular orbit plus shift.
    # The common time bracket allows at most 12 s of orbit evolution. The
    # resulting bounds prove exactly one pair can see each such state.
    closeness = m.W * m.U + p["vy"] * 12 + m.ERR
    gains = []
    for i, pair in enumerate(pairs):
        target = sum(x["z"].lo + x["z"].hi for x in pair) / 4
        need(abs(target) < p["a"].lo + m.SHIFT, "unattainable height")
        for j, other in enumerate(pairs):
            for station in other:
                enclosure = station["z"] - target + interval(-closeness, closeness)
                if i == j:
                    gain = m.CORE - enclosure.mag()
                else:
                    gain = max(enclosure.lo, -enclosure.hi) - m.CORE
                need(gain > 0, "unique-hit condition")
                gains.append(gain)
    return floor(min(gains) * MICRO)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def inputs():
    event, _, _ = cone.read()
    need(
        sha256((HERE / "plan.md").read_bytes()).hexdigest() == PLAN, "changed objective"
    )
    raw = (HERE / "certificate.json").read_bytes()
    need(sha256(raw).hexdigest() == LOCK, "different certificate")
    plan = json.loads(raw)
    need(
        plan["plan"] == PLAN
        and plan["field"] == "ABSTAIN"
        and plan["observations"] == 0
        and plan["simulated"] is True
        and set(plan["families"]) == set(FAMILIES),
        "wrong scope",
    )
    data = {}
    for name, seal in plan["tables"].items():
        raw = (HERE / name).read_bytes()
        need(sha256(raw).hexdigest() == seal, "edited table " + name)
        data[name] = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
    return event, plan, data


def proof(event, plan, data):
    frame, rates = m.track(event)
    lower, coef = monotonicity(event)
    out = {
        "plan": PLAN,
        "certificate": LOCK,
        "observations": 0,
        "field": "ABSTAIN",
        "physical_rectangles": len(m.physical()),
        "exposure": m.exposure(),
        "latitude_derivative_per_M_ppm_floor": floor(lower * MICRO),
        "domains": {},
    }
    for name in FAMILIES:
        p = family(name)
        n = plan["families"][name]["pairs"]
        tag = "K" if name == "full" else "R"
        stations = rows(data[name + ".csv"], tag, n, frame)
        result = coverage(stations, rates, p, coef)
        print(name, "candidate", result, flush=True)
        if name == "full":
            uniform = rows(data["uniform.csv"], "U", n, frame)
            report = coverage(uniform, rates, p, coef)
            print(name, "uniform", report, flush=True)
            out["uniform_attempt"] = report
        need(result["passes"], "coverage not proved")
        boxes, margin = rectangles(data[name + "-rectangles.csv"], p, frame)
        count = packing(boxes)
        need(count["pairs_required"] <= n, "contradictory bounds")
        out["domains"][name] = {
            **count,
            "pairs_sufficient": n,
            "gap_pairs": n - len(boxes),
            "cameras": 2 * n,
            "period_h": str(p["hours"]),
            "s": str(p["s"]),
            "witness_density_g_m3": [
                floor(1000 * p["rho"].lo),
                floor(1000 * p["rho"].hi) + 1,
            ],
            "cutoffs": 4 * len(boxes),
            "cutoff_excess_um": floor(margin * 10**9),
            "unique_pair_margin_mm": unique_hits(stations, p),
            "coverage": result,
            "two_camera_losses": comb(2 * n, 2),
            "critical_pairs": n,
        }
        print(name, out["domains"][name], flush=True)
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    data = encoded(proof(*inputs()))
    dest = HERE / "proof.json"
    if args.write and not dest.exists():
        with dest.open("xb") as f:
            f.write(data)
    need(data == dest.read_bytes(), "different substitution proof")
