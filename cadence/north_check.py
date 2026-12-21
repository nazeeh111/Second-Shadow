"""A second proof by signs at four times. No interval solver or local imports."""

import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as R
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = "39dddff49169fd8ab79700957a5cce4e724fb06abfe726ab10ea5562b84fb840"
PRINTED = datetime.fromisoformat("2026-12-23T07:15:29.8+00:00")
ZERO = PRINTED.replace(hour=0, minute=0, second=0, microsecond=0)
MICRO = timedelta(microseconds=1)
SPEED = R("14.71")
LOW, HIGH = R("3.14159"), R("3.14160")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def trig(deg):
    # Alternating Taylor bounds on this acute range, sine through degrees
    # 7 and 5, cosine through 6 and 4. Use separate bounds for pi.
    check(0 <= deg <= 45, "argument")
    u, v = deg * LOW / 180, deg * HIGH / 180
    return (
        u - u**3 / 6 + u**5 / 120 - u**7 / 5040,
        v - v**3 / 6 + v**5 / 120,
        1 - v**2 / 2 + v**4 / 24 - v**6 / 720,
        1 - u**2 / 2 + u**4 / 24,
    )


def verify_box():
    def atan(n):
        terms = [R((-1) ** i, (2 * i + 1) * n ** (2 * i + 1)) for i in range(8)]
        return sum(terms), sum(terms[:-1])

    a, b = atan(5)
    c, d = atan(239)
    check(LOW < 16 * a - 4 * d < 16 * b - 4 * c < HIGH, "Machin bounds")
    # Polar radius N is positive. The ECEF norm is bounded even at 2500 m.
    radius = R("6378.137")
    e = R("0.00669437999014")
    check(
        radius**2 < 6400**2 * (1 - e)
        and 6403 * 361 * HIGH / (180 * 86400) < R(".47") < SPEED,
        "unique crossing",
    )
    slo, _, _, chi = trig(43)
    _, shi, clo, _ = trig(45)
    check(4500 < (radius - R(".1")) * clo and R("6402.5") * chi < 4690, "rho")
    check(4310 < (radius * (1 - e) - R(".1")) * slo and R("6402.5") * shi < 4540, "z")
    dec = 21 + R(30, 60) + R("9.398") / 3600
    s1, s2, c1, c2 = trig(dec)
    check(0 < s1 < s2 < R(".38") and R(".92") < c1 < c2 < R(".94"), "declination")
    s1, s2, c1, _ = trig(R("1.10"))
    check(R(".019") < s1 < s2 < R(".020") and R(".999") < c1, "position angle")
    # The north projection is positive. Bound its positive contribution in magnitude.
    lower = (4310 * R(".92") - 4690 * R(".38")) * R(".019")
    upper = 4540 * R(".94") * R(".020")
    check(41 < lower < upper < 86, "north term")
    check(
        trig(R("4.08"))[1] < R(".072") and trig(R("6.22"))[1] < R(".109"), "east bounds"
    )
    check(
        trig(R("5.98"))[0] > R(".102") and trig(R("3.84"))[0] > R(".065"),
        "witness directions",
    )


def hours(t, lon):
    delta = PRINTED - datetime.fromisoformat("2000-01-01T12:00:00+00:00")
    days = R(delta // MICRO, 86400 * 10**6) + t / 86400
    right = 15 * (6 + R(38, 60) + R("36.5928") / 3600)
    return R("280.46061837") + R("360.98564736629") * days + lon - right - 360 * 9880


def proof(record):
    def fixed(name, tag):
        blob = (ROOT / name).read_bytes()
        check(hashlib.sha256(blob).hexdigest() == tag, "input " + name)

    fixed(
        "chart.json", "8a037f9c76c148fbcd955e5390f482357026ee99794141a0a330ea3d5fd1e6e3"
    )
    fixed(
        "targets.json",
        "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    )
    fixed("north-plan.md", PLAN)
    check(
        record["coordinates"]
        == {
            "latitude_N": [43, 45],
            "longitude_E": [-105, -95],
            "height_m": [-100, 2500],
            "epoch_shift_us": [-800000, 0],
        }
        and record["plan"] == PLAN
        and record["event"] == 111927
        and record["grid_s"] == 15
        and record["printed"] == PRINTED.isoformat()
        and record["approved_sites"] == 0
        and record["status"] == "ABSTAIN"
        and record["field_credit"] is False,
        "scope",
    )
    verify_box()
    start, end = (
        datetime.fromisoformat("2026-12-23T" + t + "+00:00") for t in record["utc"]
    )
    check(
        all((t - ZERO) // MICRO % (15 * 10**6) == 0 for t in (start, end))
        and (end - start) // MICRO == record["duration_s"] * 10**6,
        "recording grid",
    )
    a = R((start - PRINTED) // MICRO, 10**6) + 130
    z = R((end - PRINTED) // MICRO, 10**6) - 131
    check(-35 <= a <= z <= 35, "endpoint range")
    check(
        -R("4.08") < hours(R(-35), -105) < hours(R(35), -95) < R("6.22"), "hour angles"
    )
    # X is strictly increasing. Its largest value at a is negative. Its
    # smallest value at z is positive. All roots obey both requested pads.
    start_upper = 4690 * R(".109") - 41 + SPEED * (a + R(".8"))
    end_lower = -4690 * R(".072") - 86 + SPEED * z
    check(start_upper < 0 < end_lower, "guarded endpoints")
    # On the early and late challenge meridians use the table epoch.
    for name, lon in (("start", -95), ("end", -105)):
        w = record["witnesses"][name]
        check(w["point"] == [43, lon, -100] and w["shift_us"] == -800000, "witness")
    check(
        hours(a + 15, -95) > R("5.98") and hours(z - 15, -105) < -R("3.84"),
        "challenge angle",
    )
    late_start_lower = 4500 * R(".102") * R(".999") - 86 + SPEED * (a + 15 + R(".8"))
    early_end_upper = -4500 * R(".065") * R(".999") - 41 + SPEED * (z - 15 + R(".8"))
    check(late_start_lower > 0 > early_end_upper, "one endpoint could be shortened")
    return start_upper, end_lower, late_start_lower, early_end_upper


if __name__ == "__main__":
    obj = json.loads((ROOT / "north.json").read_bytes())
    print("Signed endpoint bounds (km)", *[str(v) for v in proof(obj)])
    print("Verified shortest common UTC grid interval", *obj["utc"], "ABSTAIN")
