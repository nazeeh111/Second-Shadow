"""Verify 452 explicit circular witnesses and the classification of every return mask."""

import argparse
import csv
import io
import json
from fractions import Fraction as Q
from functools import cache
from hashlib import sha256
from itertools import pairwise

from transit.earth import PI, RAD, interval, need, trig

from . import check
from . import model as m

HERE = check.HERE
PLAN = "7b681df2a9991d088a69d089b821c17aaacc61a0036e7c148adb29f7351a2539"
TABLE = "0e821b14868e6c4bbb51dfa27e74d4abd83caf66fdf74973e00b411a2f2956fd"
PERIODS = ("7.058", "14.685")
N = 114
BASE = interval(m.J.hi) * Q("4.95") / (1 + Q(".0988") ** 3)


@cache
def coefficients():
    """Tilt away from y. Express the two orbit axes in the event x,y frame."""
    sl, cl = trig(47 * RAD)
    sb, cb = trig(17 * RAD)
    se, ce = trig(Q("23.4392911") * RAD)
    x, y, z = -cb * cl, cb * sl * ce - sb * se, cb * sl * se + sb * ce
    sr, cr = trig(15 * (Q(39, 60) + Q("6.417") / 3600) * RAD)
    sd, cd = trig((21 + Q(31, 60) + Q("3.839") / 3600) * RAD)
    sp, cp = trig(Q("1.1") * RAD)
    ca, sa = -sr, cr
    meridian = x * ca + y * sa
    east = y * ca - x * sa
    north = z * cd - meridian * sd
    l = meridian * cd + z * sd
    normal = sp * east + cp * north
    along = cp * east - sp * north
    scale = (along * along + l * l).sqrt()
    st, ct = trig(10 * RAD)
    h = normal * ct - scale * st
    f = scale * ct + normal * st
    # For the tilted pole (f*u,h,f*v), the orbital basis e1,e2 has
    # projected coordinates (-h*u,f) and (-v,0).
    need(h.lo > 0 and (f - m.orientation()[1]).mag() < Q("1e-15"), "cone projection")
    return -h * along / scale, -l / scale, BASE * f


def rotate(angle):
    if angle.hi <= 0:
        sine, cosine = trig(-angle)
        return -sine, cosine
    if angle.lo >= 0:
        return trig(angle)
    sine, cosine = trig(interval(0, angle.mag()))
    return interval(-sine.hi, sine.hi), cosine


def orbit(row):
    need(row["status"] == "proposed" and row["attempt"] == "1", "incomplete search")
    need(row["hours"] in PERIODS, "period")
    q = Q(int(row["q_mm"]), 10**6)
    anchor = Q(int(row["anchor_us"]), 10**6)
    b = Q(int(row["shift_mm"]), 10**6)
    need(
        abs(b) <= m.SHIFT and abs(q) <= Q("96.50") and -42 <= anchor <= -18,
        "orbital support",
    )
    u, v, amp = coefficients()
    c = interval(q) / amp
    s = (1 - c * c).sqrt() * (-1 if row["lower"].startswith("CA") else 1)
    omega = 2 * PI / (3600 * Q(row["hours"]))
    need((BASE * omega).hi < m.V, "orbital speed")

    def at(t):
        sin, cos = rotate(omega * (t - anchor))
        a, d = c * cos - s * sin, c * sin + s * cos
        return BASE * (u * a + v * d), amp * a + b

    return at, anchor


def align(row, frame, at, guess):
    """Contract a bracket by the mean value theorem. No binary floats or grid."""
    lat, lon = interval(row["lat_N"]), interval(row["lon_E"])
    step = interval(m.L - m.V, m.H + m.V)
    box = interval(-42, -18)
    # At each iteration evaluate at a single time. The derivative range
    # contains every intermediate point to the unique root.
    for _ in range(5):
        t = interval(guess)
        x, y, *_ = frame(lat, lon, t)
        p, h = at(t)
        dt = (p - x) / step
        update = t + dt
        box = interval(max(box.lo, update.lo), min(box.hi, update.hi))
        gap = y - h + interval(-m.W - m.V, m.W + m.V) * dt
        if dt.mag() < Q("1e-7"):
            break
        guess = (box.lo + box.hi) / 2
    need(dt.mag() < Q("1e-6"), "wide time interval")
    return gap


def certify(record, positions, frame):
    first, second = record["lower"], record["upper"]
    at, guess = orbit(record)
    low = align(positions[first], frame, at, guess)
    high = align(positions[second], frame, at, guess)
    # f=-50 m for the lower and +50 m for the upper site. Both must
    # be outside the 1 km core even after accounting for numerical widths.
    margin = min(-low.hi, high.lo) - m.LIMIT
    need(margin > 0, "not a gap")
    return margin


def slots(raw):
    records = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
    need(len(records) == 4 * (N - 1), "gap roster")
    keys = [
        (p, f"C{a}{j:03d}", f"C{b}{j + 1:03d}")
        for p in PERIODS
        for j in range(1, N)
        for a, b in (("A", "B"), ("B", "A"))
    ]
    need(
        keys == [(d["hours"], d["lower"], d["upper"]) for d in records], "mixed labels"
    )
    return records


def vertical(a, b):
    # At these two sites, even the crude sum of time errors suffices.
    diff = (a["t"] - b["t"]).mag() + 2 * m.U
    return (a["z"] - b["z"]).mag() + 2 * m.ERR + 2 * m.W * m.U + m.V * diff


def replay():
    need(
        sha256((HERE / "returns-plan.md").read_bytes()).hexdigest() == PLAN,
        "return assumptions",
    )
    event, doc, raw = check.read()
    need(sha256(raw).hexdigest() == TABLE, "different placement")
    original = check.verify(event, doc, raw)
    need(
        original["minimum"] == N and original["field"] == "ABSTAIN",
        "missing core proof",
    )
    frame, rates = m.track(event)
    positions = {d["ID"]: d for d in csv.DictReader(io.StringIO(raw.decode("ascii")))}
    rows = [
        [m.enclose(positions[f"C{r}{j:03d}"], frame) for j in range(1, N + 1)]
        for r in "AB"
    ]
    across = max(vertical(a, b) for a, b in zip(*rows, strict=True))
    along = min(
        check.residual(a, b, rates).lo for row in rows for a, b in pairwise(row)
    )
    need(across < along < 2, "different slot states cannot be linked")
    data = (HERE / "gaps.csv").read_bytes()
    outcomes = {p: [] for p in PERIODS}
    for record in slots(data):
        mm = certify(record, positions, frame)
        outcomes[record["hours"]].append(mm)
    summaries = {}
    for hours, gaps in outcomes.items():
        period = 3600 * Q(hours)
        rho = (
            3
            * PI
            * Q("4.95") ** 3
            / (1000 * Q("6.67430e-11") * period**2 * (1 + Q(".0988") ** 3))
        )
        summaries[hours] = {
            "certified": len(gaps),
            "minimum_margin_um": int(min(gaps) * 10**9),
            "density_mg_cm3_at_nominal_G": [int(1000 * rho.lo), int(1000 * rho.hi) + 1],
        }
    return {
        "plan_sha256": PLAN,
        "gap_sha256": sha256(data).hexdigest(),
        "table_sha256": TABLE,
        "outcomes": summaries,
        "vertical_max_mm": int(across * 10**6) + 1,
        "row_step_min_mm": int(along * 10**6),
        "critical_pairs": N + 2 * (N - 1),
        "actual_observations": 0,
        "field": "ABSTAIN",
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    opts = cli.parse_args()
    doc = replay()
    buf = (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()
    print(doc)
    dest = HERE / "mixed.json"
    if opts.write and not dest.exists():
        with dest.open("xb") as f:
            f.write(buf)
    need(dest.read_bytes() == buf, "stale classification")
