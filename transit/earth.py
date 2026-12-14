"""Independent rational enclosures for the specified rotating reference plane.

Inputs are the catalog decimals and printed simulation coordinates, not the
placement solver's unrounded values. Avoid host trigonometry, square roots and
floating point. Angles here are all in the first radian after reducing GMST.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction as Q
from math import factorial, isqrt

DEN = 10**20
J2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
EPOCH = datetime(2026, 12, 21, 0, 38, 16, 200000, tzinfo=timezone.utc)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def lower(v):
    return Q(v * DEN // 1, DEN)


def upper(v):
    return -lower(-v)


@dataclass(frozen=True)
class Range:
    lo: Q
    hi: Q

    def __post_init__(self):
        need(self.lo <= self.hi, "empty range")

    def __neg__(self):
        return Range(-self.hi, -self.lo)

    def __add__(self, b):
        other = interval(b)
        return Range(lower(self.lo + other.lo), upper(self.hi + other.hi))

    __radd__ = __add__

    def __sub__(self, b):
        return self + (-interval(b))

    def __rsub__(self, b):
        return (-self) + b

    def __mul__(self, b):
        other = interval(b)
        values = [x * y for x in (self.lo, self.hi) for y in (other.lo, other.hi)]
        return Range(lower(min(values)), upper(max(values)))

    __rmul__ = __mul__

    def __truediv__(self, b):
        other = interval(b)
        need(other.lo > 0, "division by a nonpositive interval")
        return self * Range(1 / other.hi, 1 / other.lo)

    def sqrt(self):
        need(self.lo >= 0, "negative radicand")
        return Range(
            Q(isqrt(self.lo * DEN**2 // 1), DEN),
            Q(isqrt(self.hi * DEN**2 // 1) + 1, DEN),
        )

    def mag(self):
        return max(abs(self.lo), abs(self.hi))


def interval(x, y=None):
    if isinstance(x, Range):
        return x
    need(not isinstance(x, float) and not isinstance(y, float), "use exact inputs")
    return Range(Q(x), Q(y if y is not None else x))


def arctan(d):
    # Successive alternating partial sums bracket arctan(1/d).
    v = sum(Q((-1) ** j, (2 * j + 1) * d ** (2 * j + 1)) for j in range(18))
    return interval(lower(v), upper(v + Q(1, 37 * d**37)))


PI = 16 * arctan(5) - 4 * arctan(239)
RAD = PI / 180
ROTATION = Q("360.98564736629")
OMEGA = RAD * ROTATION / 86400


def value(x, odd):
    total = sum(
        (-1) ** k * x ** (2 * k + odd) / factorial(2 * k + odd) for k in range(11)
    )
    return lower(total - x ** (22 + odd) / factorial(22 + odd)), upper(total)


def trig(z):
    need(0 <= z.lo <= z.hi <= 1, "trigonometric reduction")
    return (
        Range(value(z.lo, 1)[0], value(z.hi, 1)[1]),
        Range(value(z.hi, 0)[0], value(z.lo, 0)[1]),
    )


def seconds(d):
    return Q(d // timedelta(microseconds=1), 1_000_000)


def plane(doc):
    def sex(a):
        x, y, z = map(Q, a)
        return x + y / 60 + z / 3600

    need(datetime.fromisoformat(doc["ca_utc"]) == EPOCH, "reference epoch")
    ra = 15 * sex(doc["apparent_hms"])
    dec = sex(doc["apparent_dms"])
    sd, cd = trig(RAD * dec)
    sp, cp = trig(RAD * Q(doc["pa_deg"]))
    impact = RAD * 1495978707 / 10 * Q(doc["distance_au"]) * Q(doc["ca_arcsec"]) / 3600
    theta = Q("280.46061837") + ROTATION * seconds(EPOCH - J2000) / 86400 - ra
    theta = theta % 360
    if theta > 180:
        theta -= 360
    v = -Q(doc["speed_kms"])
    e2 = Q("0.00669437999014")
    a = Q("6378.137")
    need(
        v == Q("14.50") and OMEGA.hi * a / (1 - e2) < Q(".47"), "global rotation bound"
    )

    def site(row):
        lat, lon = Q(row["lat_N"]), Q(row["lon_E"])
        t = seconds(datetime.fromisoformat(row["nominal_UTC"]) - EPOCH)
        need(
            48 <= lat <= 52 and lon in (8, Q("8.25")) and -32 < t < -28, "outside test"
        )
        sine, cosine = trig(RAD * lat)
        n = interval(a) / (1 - e2 * sine * sine).sqrt()
        r = n * cosine
        z = n * (1 - e2) * sine
        H = RAD * (theta + lon)
        S, C = trig(H + OMEGA * interval(-42, -18))
        east_rate = r * OMEGA * C
        north_rate = r * OMEGA * sd * S
        vx = v + cp * east_rate - sp * north_rate
        vy = sp * east_rate + cp * north_rate
        need(
            Q("14.79") < vx.lo
            and vx.hi < Q("14.81")
            and Q(".0182") < vy.lo
            and vy.hi < Q(".0199"),
            "local rate",
        )
        s, c = trig(H + OMEGA * t)
        east = r * s
        north = z * cd - r * sd * c
        x = east * cp - north * sp + v * t
        y = east * sp + north * cp - impact
        step = -x / vx
        need(step.mag() <= Q("0.0005"), "clock rounding")
        # Positive vx on this whole neighborhood, with a root bracketed
        # by the two constant-slope bounds through the displayed timestamp.
        zero = t + step
        normal = y + vy * step
        need(
            (normal - Q(row["nominal_normal_km"])).mag() <= Q(".000006"),
            "offset rounding",
        )
        return {"t": zero, "y": normal, "vx": vx, "vy": vy}

    return site
