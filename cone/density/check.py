"""Check the density-limited cover and the moving, individually phased witnesses."""

import argparse
import csv
import json
from fractions import Fraction as Q
from hashlib import sha256
from io import StringIO
from itertools import pairwise
from pathlib import Path

from transit.earth import PI, interval, need

from .. import check as c
from .. import mixed
from .. import model as m

HERE = Path(__file__).resolve().parent
SPEC = "5e4190ca4813e0319e3a5c460b84571bb07a3685ec28022ca5751c029d6beed3"
GRAVITY = Q("6.67430e-11")
SEPARATION = Q("4.7762")
PERIOD = Q("14.685") * 3600
BOUND = Q("95.386")
AMPLITUDE = Q("94.723")
WIDTH = Q("94.72")
TILT = Q("14.80")
CUT = Q("0.04")


def rho(s, k, t):
    return 3 * PI * s**3 / (GRAVITY * t * t * (1 + k**3))


def support():
    rows = []
    _, factor = m.orientation()
    for b, (k0, k1, s0, s1) in enumerate(m.BRANCHES, 1):
        for start, stop in m.PERIODS:
            t = Q(stop) * 3600
            least = rho(Q(s0), Q(k1), t)
            label = {
                "branch": b,
                "hours": [start, stop],
                "radius_conventions": ["area", "primary"],
                "minimum_density_kg_m3_floor": int(least.lo),
            }
            if least.lo > 5500:
                rows.append({**label, "support": "empty"})
            else:
                need(least.lo >= 800 and least.hi <= 5500, "missing feasible point")
                # B^3=(J*s/(1+k^3))^3 or smaller. Use the density
                # constraint for every possible k and s without gridding.
                bound = (
                    5500
                    * GRAVITY
                    * t
                    * t
                    * m.J.hi**3
                    / (3 * PI.lo * (1 + Q(k0) ** 3) ** 2)
                )
                need(
                    bound < BOUND**3 and BOUND * factor.hi < AMPLITUDE,
                    "incomplete support radius",
                )
                rows.append({**label, "support": "nonempty", "example": [s0, k1, stop]})
    need(
        len(rows) == 4 and sum(x["support"] == "nonempty" for x in rows) == 2,
        "branch coverage",
    )
    return rows


def limbs(f, rates):
    # The original bracket admits every possible station and both meridians.
    # At e_x=0 and a=0, X(-30) is close enough to zero to sharpen the
    # difference of two witnesses' times from their respective anchors.
    lat = interval(48, 52)
    lon = interval(8, "8.25")
    for t, sign in ((-34, -1), (-26, 1)):
        need(
            (f(lat, lon, interval(t))[0] * sign).lo > 0,
            "nominal crossing outside bracket",
        )
    need(m.L >= TILT - CUT and m.H <= TILT + CUT and len(rates) == 3, "slope range")


def pack(ys):
    k = Q(".0988")
    density = rho(SEPARATION, k, PERIOD)
    need(
        800 < density.lo <= density.hi < 5500
        and m.BRANCHES[0][0] == "0.0988"
        and Q(m.BRANCHES[0][2]) <= SEPARATION <= Q(m.BRANCHES[0][3])
        and PERIOD == 3600 * Q(m.PERIODS[-1][1]),
        "witness density",
    )
    B = m.J.hi * SEPARATION / (1 + k**3)
    mu = 2 * PI.hi / PERIOD
    speed = B * mu
    # The normal amplitude for the plane attaining the cone extremum.
    amp = B * m.orientation()[1]
    need(WIDTH < amp.lo and amp.hi < AMPLITUDE and B < BOUND, "witness amplitude")
    u, v, known = mixed.coefficients()
    need(
        (known / mixed.BASE - m.orientation()[1]).mag() < Q("1e-15"),
        "inconsistent normal",
    )
    # Time of each witness reference is -30 + p0/TILT. Since |tau+30|<=4,
    # the difference between the crossing and its own reference is below 4.1 s.
    E = Q("4.1")
    need((4 + B * CUT / (m.L * TILT)) / (1 - speed / m.L) < E, "time shift")
    values = []
    for y in ys:
        q = min(WIDTH, max(-WIDTH, y))
        w = (amp * amp - q * q).sqrt()
        need(abs(y - q) <= m.SHIFT, "witness translation")
        values.append((y, q, w))
    margins = []
    for (a, q, w), (b, p, z) in pairwise(values):
        dq = p - q
        need(dq >= 0 and b > a, "witness order")
        dw = (z - w).mag()
        D = B * (dq + dw) / amp.lo
        dp = B * (u.mag() * dq + v.mag() * dw) / amp.lo
        # Compare trajectories at the same *elapsed* time measured from their
        # individual anchors. The difference of the velocity vectors is at
        # most mu*D, since the radii rotate in the same plane at the same rate.
        dt = (CUT * dp / TILT + mu * E * D) / (m.L - speed)
        loss = (
            (mu * E) ** 2 * dq / 2 + mu * E * dw + speed * dt + m.W * (dp / TILT + dt)
        )
        margin = b - a - loss - 2 * m.LIMIT
        need(margin > 0, "indistinct density witnesses")
        margins.append(margin)
    return {
        "count": len(values),
        "excess_um": int(min(margins) * 10**9),
        "density_g_m3": [int(1000 * density.lo), int(1000 * density.hi) + 1],
        "period_h": "14.685",
        "s": "4.7762",
        "k": "0.0988",
    }


def verify(data, doc, buf):
    need(
        doc["spec"] == SPEC == sha256((HERE / "plan.md").read_bytes()).hexdigest()
        and sha256(buf).hexdigest() == doc["rows_sha256"]
        and doc["simulation"] is True
        and doc["field"] == "ABSTAIN"
        and doc["observations"] == 0
        and Q(doc["conditional_upper"]) == Q(1, 25),
        "scope changed",
    )
    # The kinematic speed, exposure and non-overlap bounds still apply.
    m.physical()
    shapes = support()
    frame, rates = m.track(data)
    limbs(frame, rates)
    witnesses = pack([Q(j, 10**6) for j in doc["witness_heights_mm"]])
    rows = list(csv.DictReader(StringIO(buf.decode("ascii"))))
    n = witnesses["count"]
    need(
        len(rows) == 2 * n
        and doc["conditional"] == [n, n]
        and doc["fixed_single_loss"] == [2 * n, 2 * n],
        "count gap",
    )
    cost = m.W / m.L
    sq = BOUND**2 - AMPLITUDE**2
    need(sq > (cost * AMPLITUDE) ** 2, "endpoint maximum")
    extent = m.SHIFT + AMPLITUDE + cost * (m.SHIFT + m.ERR + interval(sq).sqrt().hi)
    parts = []
    for i, tag in enumerate(("DA", "DB")):
        group = rows[i * n : (i + 1) * n]
        need(
            all(
                row["ID"] == f"{tag}{j + 1:03d}"
                and row["status"] == "SIMULATED"
                and row["lon_E"] == ("8.00", "8.25")[i]
                for j, row in enumerate(group)
            ),
            "inventory",
        )
        locations = [m.enclose(row, frame) for row in group]
        end = (
            min(m.LIMIT - locations[0]["z"].hi, m.LIMIT + locations[-1]["z"].lo)
            - extent
        )
        steps = [c.residual(x, y, rates) for x, y in pairwise(locations)]
        gap = 2 - max(d.hi for d in steps)
        need(min(end, gap) > 0 and min(d.lo for d in steps) > 0, "missed gap")
        parts.append(
            {
                "meridian": tag,
                "endpoint_mm": c.fraction_mm(end),
                "spacing_mm": c.fraction_mm(gap),
            }
        )
    full = {v["ID"] for v in rows}
    intact = [{v["ID"] for v in group} for group in (rows[:n], rows[n:])]
    need(all(any(r <= (full - {k}) for r in intact) for k in full), "missing alternate")
    return {
        "field": "ABSTAIN",
        "observations": 0,
        "density_support": shapes,
        "orbits": witnesses,
        "spacing": parts,
        "minimum": n,
        "single_loss_minimum": 2 * n,
        "tested_single_deletions": len(full),
        "single_row_failures": n,
        "gap": 0,
        "exposure": m.exposure(),
        "mixed_substitution": "not certified",
    }


def get():
    event, _, _ = c.read()
    return (
        event,
        json.loads((HERE / "certificate.json").read_bytes()),
        (HERE / "simulated.csv").read_bytes(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cfg = cli.parse_args()
    summary = verify(*get())
    record = (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode()
    print(summary)
    path = HERE / "proof.json"
    if cfg.write and not path.exists():
        with path.open("xb") as f:
            f.write(record)
    need(path.read_bytes() == record, "wrong density result")
