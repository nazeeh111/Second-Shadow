"""Continuous enclosures for the conditional spin cone. Lengths are in km."""

from datetime import datetime
from fractions import Fraction as Q

from transit.earth import (
    EPOCH,
    J2000,
    OMEGA,
    PI,
    RAD,
    ROTATION,
    interval,
    need,
    seconds,
    trig,
)

SHIFT = 10
ERR = Q(".05")
CORE = Q(1)
LIMIT = Q(".95")
R = Q("98.856")  # barycentric radius upper bound
A = Q("98.168")  # normal displacement magnitude upper bound
V = Q(".0245")  # orbital speed upper bound
L, H = Q("14.76"), Q("14.84")  # ground along speed
W = Q(".022")  # normal speed
U = Q("7.4")  # upper bound on displacement of the time of alignment
BRANCHES = (
    ("0.0988", "0.1974", "3.69", "4.95"),
    ("0.8728", "0.9618", "4.43", "6.03"),
)
PERIODS = (("7.058", "7.118"), ("13.901", "14.685"))
J = interval("19.44", "19.99")


def dot(u, v):
    return sum(x * y for x, y in zip(u, v, strict=True))


def orientation():
    # Angles are reduced to [0, 1] radians before using alternating series.
    sl, cl = trig(47 * RAD)
    sb, cb = trig(17 * RAD)
    se, ce = trig(Q("23.4392911") * RAD)
    pole = (-cb * cl, ce * cb * sl - se * sb, se * cb * sl + ce * sb)
    ra = 15 * (6 + Q(39, 60) + Q("6.417") / 3600)
    dec = 21 + Q(31, 60) + Q("3.839") / 3600
    s, c = trig((ra - 90) * RAD)
    sd, cd = trig(dec * RAD)
    sp, cp = trig(Q("1.10") * RAD)
    view = (-s * cd, c * cd, sd)
    normal = (-c * sp + s * sd * cp, -s * sp - c * sd * cp, cd * cp)
    st, ct = trig(10 * RAD)

    def minimum(axis):
        # Least dot product with a pole up to ten degrees away. Attained
        # by rotating away from this axis in the plane of the two vectors.
        x = dot(pole, axis)
        need(0 < x.lo <= x.hi < 1, "acute nominal projection")
        bound = x * ct - (1 - x * x).sqrt() * st
        need(bound.lo > 0, "cone includes edge-on state")
        return bound

    n = minimum(normal)
    return minimum(view), (1 - n * n).sqrt()


def physical():
    sight, factor = orientation()
    rows = []
    for b, (kl, kh, sl, sh) in enumerate(BRANCHES, 1):
        k = interval(kl, kh)
        s = interval(sl, sh)
        for kind in ("primary", "area"):
            primary = J if kind == "primary" else J / (1 + k * k).sqrt()
            bary = primary * s / (1 + k * k * k)
            projected = bary * factor
            gap = primary * (s * sight - 1 - k)
            # k/sqrt(1+k^2) increases. Use the lower k endpoint also
            # in the denominator to avoid spurious input dependencies.
            low = interval(kl)
            radius = J * low / (1 + low * low).sqrt()
            need(gap.lo > 12 and radius.lo > Q("1.91"), "limb or chord")
            need(bary.hi < R and projected.hi < A, "radius bound")
            for left, right in PERIODS:
                speed = bary * 2 * PI / (3600 * interval(left, right))
                need(speed.hi < V, "motion bound")
                rows.append(
                    {
                        "branch": b,
                        "radius": kind,
                        "hours": [left, right],
                        "limb_clearance_m_min": int(1000 * gap.lo),
                        "normal_m_max": int(1000 * projected.hi) + 1,
                        "barycentric_m_max": int(1000 * bary.hi) + 1,
                        "speed_mm_s_max": int(10**6 * speed.hi) + 1,
                    }
                )
    need(len(rows) == 8, "model product")
    return rows


def exposure():
    # 200 ms in the geometrical disk includes all integrations centered
    # in the interior 165 ms after absolute clock and half exposure margins.
    reach2 = ((H + V) / 10) ** 2 + (CORE + (W + V) / 10) ** 2
    need(reach2 < Q("1.91") ** 2 and 6 * 26 < 200 - 2 * 5 - 25, "exposure")
    need((H + V) / 10 + CORE + (W + V) / 10 < 12, "primary clearance")
    return {
        "chord_ms_min": 200,
        "whole_exposures_min": 6,
        "max_center_gap_ms": 26,
        "calibrated_sensitivity": False,
    }


def rotation(lat):
    s, c = trig(lat * RAD)
    ecc = Q(".00669437999014")
    n = interval("6378.137") / (1 - ecc * s * s).sqrt()
    return n * c, n * (1 - ecc) * s


def track(event):
    # Reconstruct the linear event with a separate rational rotating-plane
    # calculation. No calls to the layout solver or its geometry functions.
    need(datetime.fromisoformat(event["ca_utc"]) == EPOCH, "epoch mismatch")

    def degrees(v):
        a, b, c = map(Q, v)
        return a + b / 60 + c / 3600

    ra = 15 * degrees(event["apparent_hms"])
    sd, cd = trig(RAD * degrees(event["apparent_dms"]))
    sp, cp = trig(RAD * Q(event["pa_deg"]))
    phase = (
        Q("280.46061837") + ROTATION * seconds(EPOCH - J2000) / 86400 - ra + 180
    ) % 360 - 180
    impact = (
        interval("149597870.7")
        * Q(event["distance_au"])
        * RAD
        * Q(event["ca_arcsec"])
        / 3600
    )
    v = -Q(event["speed_kms"])

    def frame(lat, lon, t):
        r, z = rotation(lat)
        s, c = trig(RAD * (phase + lon) + OMEGA * t)
        east = r * s
        north = z * cd - r * sd * c
        x = v * t + cp * east - sp * north
        y = cp * north + sp * east - impact
        dx = OMEGA * (cp * c - sp * sd * s)
        dy = OMEGA * (sp * c + cp * sd * s)
        return x, y, v + r * dx, r * dy, r, dx, dy

    # For every allowed simulated position, each moving crossing exists
    # inside this closed time bracket. Outside, global monotonicity rules
    # out another crossing even elsewhere in the recording.
    lat, lon = interval(48, 52), interval("8", "8.25")
    x0 = frame(lat, lon, interval(-42))[0]
    x1 = frame(lat, lon, interval(-18))[0]
    _, _, vx, vy, r, dx, dy = frame(lat, lon, interval(-42, -18))
    need(x0.hi < -R - SHIFT - ERR and x1.lo > R + SHIFT + ERR, "time bracket")
    need(
        v - OMEGA.hi * r.hi > V and L < vx.lo <= vx.hi < H and vy.mag() < W,
        "ground speed",
    )
    need(L * U > R + SHIFT + ERR and CORE - ERR == LIMIT, "local bracket")
    return frame, (dx.mag(), dy.mag(), OMEGA.hi**2 * r.hi)


def enclose(row, frame):
    lat, lon = Q(row["lat_N"]), Q(row["lon_E"])
    t = seconds(datetime.fromisoformat(row["nominal_UTC"]) - EPOCH)
    need(48 <= lat <= 52 and lon in (8, Q("8.25")) and -33 < t < -27, "domain")
    x, y, _, _, r, _, _ = frame(interval(lat), interval(lon), interval(t))
    step = -x / interval(L, H)
    need(step.mag() < Q(".00051"), "incorrect nominal crossing")
    root = t + step
    corrected = y + interval(-W, W) * step
    need(
        (corrected - Q(row["nominal_normal_km"])).mag() <= Q(".000027"),
        "incorrect station height",
    )
    need(root.lo - U > -42 and root.hi + U < -18, "time domain")
    return {"t": root, "z": corrected, "r": r, "lon": lon}
