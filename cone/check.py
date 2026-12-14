"""Replay the upper construction and orbit packing with exact rational enclosures."""

import argparse
import csv
import io
import json
from fractions import Fraction as Q
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

from transit.earth import PI, interval, need

from . import model as m

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PINS = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "geometry.py": "4c9fa6119c399a67fadce8b9b7de63aabd08be58eb68518dfa67dce7798b0e1b",
    "transit/earth.py": "fe09e7ec30ac51e505f2afebee3b186270041091ee560844debf87d154107151",
    "cone/plan.md": "9958fac31a223197519ec283892fc04aa93493f1dc094a5d4348c90329ce264d",
    "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
}


def read():
    for name, pin in PINS.items():
        need(
            sha256((ROOT / name).read_bytes()).hexdigest() == pin,
            "input changed " + name,
        )
    return (
        json.loads((ROOT / "event.json").read_bytes(), parse_float=str),
        json.loads((HERE / "certificate.json").read_bytes()),
        (HERE / "simulated.csv").read_bytes(),
    )


def fraction_mm(distance):
    return int(distance * 10**6 // 1)


def packing(doc):
    # The orbit lies in the plane attaining the normal projection. Every
    # witness uses one long-period circular motion with that same pole.
    Y = [Q(h, 10**6) for h in doc["witness_heights_mm"]]
    need(Y and all(type(x) is int for x in doc["witness_heights_mm"]), "witness table")
    radius = m.J.hi * Q("4.95") / (1 + Q(".0988") ** 3)
    proj = radius * m.orientation()[1]
    edge = Q(doc["witness_clamp_mm"], 10**6)
    need(0 < edge < proj.lo and doc["witness_time_s"] == -30, "witness plane")
    k = Q(".0988")
    period = Q("14.293") * 3600
    need(
        m.BRANCHES[0][0] == "0.0988"
        and m.BRANCHES[0][3] == "4.95"
        and Q(m.PERIODS[1][0]) * 3600 <= period <= Q(m.PERIODS[1][1]) * 3600,
        "witness support",
    )
    rate = 2 * PI.hi / period
    speed = radius * rate
    # For any two witnesses the chord at a common time is invariant.
    # The first component is along the normal's projection into the orbit
    # plane, the second perpendicular to it within that plane.
    gain = (m.W + speed) * radius / (proj.lo * (m.L - speed))
    trig = 12 * rate
    need(speed < m.V and trig < 1, "time scales")
    phase = []
    for y in Y:
        q = min(edge, max(-edge, y))
        need(abs(y - q) <= m.SHIFT, "excess translation")
        # Projection length itself is uncertain only due to outward arithmetic.
        w = (proj * proj - q * q).sqrt()
        phase.append((y, q, w))
    gaps = []
    for (a, q, w), (b, p, z) in pairwise(phase):
        dq = p - q
        dw = (z - w).mag()
        need(dq >= 0 and b > a, "unordered witnesses")
        # Max |F_j-F_i - (y_j-y_i)|, allowing the two roots to differ.
        diff = trig**2 / 2 * dq + trig * dw + gain * (dq + dw)
        margin = b - a - diff - 2 * m.LIMIT
        need(margin > 0, "two circular witnesses could share a station")
        gaps.append(margin)
    density = (
        3 * PI * Q("4.95") ** 3 / (1000 * Q("6.67430e-11") * period**2 * (1 + k**3))
    )
    return {
        "incompatible": len(phase),
        "min_extra_mm": fraction_mm(min(gaps)),
        "density_mg_cm3_at_nominal_G": [
            int(density.lo * 1000),
            int(density.hi * 1000) + 1,
        ],
    }


def end_envelope():
    # If q is large then p must be small. Optimize y+c|p| on the
    # intersection of a disk with the strip |q| <= A, including either sign.
    c = m.W / m.L
    square = m.R**2 - m.A**2
    need(square > (c * m.A) ** 2, "endpoint maximum falls inside the strip")
    p = interval(square).sqrt().hi
    return m.A + m.SHIFT + c * (p + m.SHIFT + m.ERR)


def residual(a, b, rates):
    """Enclose the signed residual increment for a common moving state."""
    need(a["lon"] == b["lon"], "same meridian required")
    delta = (a["t"] - b["t"]).mag()
    rho = (a["r"] - b["r"]).mag()
    x, y, acc = rates
    dx = rho * x + acc * delta
    dy = rho * y + acc * delta
    jump = (2 * m.ERR + m.V * delta + m.U * dx) / (m.L - m.V)
    # Integrate the two ground-rate differences over equal shifted
    # segments before bounding the unequal part. This preserves common motion.
    padding = 2 * m.ERR + dy * m.U + m.W * jump + m.V * (delta + jump)
    return b["z"] - a["z"] + interval(-padding, padding)


def cover(stations, rates):
    pad = end_envelope()
    low = m.LIMIT - stations[0]["z"].hi - pad
    high = m.LIMIT + stations[-1]["z"].lo - pad
    need(min(low, high) > 0, "uncovered endpoint")
    gaps = [residual(a, b, rates) for a, b in pairwise(stations)]
    slack = 2 * m.CORE - max(v.hi for v in gaps)
    need(slack > 0 and min(v.lo for v in gaps) > 0, "interior spacing or sign")
    return {
        "sites": len(stations),
        "end_slack_mm": fraction_mm(min(low, high)),
        "spacing_slack_mm": fraction_mm(slack),
        "spacing_slack_um": int(slack * 10**9),
        "min_residual_step_mm": fraction_mm(min(v.lo for v in gaps)),
    }


def verify(event, doc, data):
    need(
        doc["plan_sha256"] == PINS["cone/plan.md"]
        and doc["table_sha256"] == sha256(data).hexdigest()
        and doc["field"] == "ABSTAIN"
        and doc["simulated_only"] is True
        and doc["observations"] == 0
        and doc["record_UTC"] == ["2026-12-21T00:36:00Z", "2026-12-21T00:40:01Z"]
        and Q(doc["conditional_miss"])
        == Q(1 + 2 + 1, 100)
        <= Q(doc["threshold"])
        == Q(1, 20),
        "wrong scope",
    )
    cases = m.physical()
    projection, rates = m.track(event)
    witness = packing(doc)
    n = witness["incompatible"]
    rows = list(csv.DictReader(io.StringIO(data.decode("ascii"))))
    need(len(rows) == 2 * n, "station count")
    designs = {}
    ids = []
    for j, (code, lon) in enumerate((("CA", "8.00"), ("CB", "8.25"))):
        band = rows[n * j : n * (j + 1)]
        names = [s["ID"] for s in band]
        need(
            names == [f"{code}{x:03d}" for x in range(1, n + 1)]
            and all(s["status"] == "SIMULATED" and s["lon_E"] == lon for s in band),
            "site identity",
        )
        sites = [m.enclose(s, projection) for s in band]
        designs[code] = cover(sites, rates)
        ids.append(names)
    need(
        all(
            doc[k] == {"lower": d * n, "upper": d * n}
            for k, d in (("count", 1), ("one_loss", 2))
        ),
        "invalid objective",
    )
    # At a witness each complete row must have one individually robust site
    # because station errors vary independently. Strict monotone spacing and
    # strict witness gaps order that bijection. Each site has exactly one slot.
    same = [set(p) for p in zip(*ids, strict=True)]
    full = set.union(*same)

    def missing(mask):
        return [j + 1 for j, pair in enumerate(same) if not mask & pair]

    singles = set(ids[0])
    need(len(full) == 2 * n and len(singles) == n, "unmatched IDs")
    for name in full:
        left = full - {name}
        need(
            any(set(row) <= left for row in ids) and not missing(left), "loss of a row"
        )
    for k, (site, pair) in enumerate(zip(ids[0], same, strict=True), 1):
        need(missing(singles - {site}) == missing(full - pair) == [k], "loss witness")
    return {
        "status": "conditional_core",
        "field": "ABSTAIN",
        "observations": 0,
        "branches": cases,
        "exposures": m.exposure(),
        "witness": witness,
        "upper": designs,
        "minimum": n,
        "one_fixed_loss": 2 * n,
        "gaps": [0, 0],
        "crossing_UTC_enclosure": ["2026-12-21T00:37:34.2Z", "2026-12-21T00:37:58.2Z"],
        "deletions": {
            "survive_full_single": len(full),
            "survive_full_row": 2,
            "primary_failed_single": n,
            "paired_failed": n,
        },
        "surviving_full_row_conditional_upper": "1/25",
        "one_empty_witness_slot_upper": "1",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    cfg = parser.parse_args()
    report = verify(*read())
    result = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
    print(report["witness"], report["upper"], report["field"], flush=True)
    target = HERE / "proof.json"
    if cfg.write and not target.exists():
        with target.open("xb") as f:
            f.write(result)
    need(result == target.read_bytes(), "stale evidence")
