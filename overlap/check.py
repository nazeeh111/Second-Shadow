"""Prove the submitted integers. Run independently with Python's standard library.

No solver code, numerical trig, phase grid, coordinate list or floating point is
used. The upper neighbor tests concern this sufficient inequality only.
"""

import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from functools import lru_cache
from math import factorial, isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PIN = "feb4f28c81978bb564d7bcb613f00252035bee41"
FILES = {
    "overlap/plan.md": "896916f1aebdb366a116954c38f888d81492570ba14508bcc5aeb8cf3dbf6414",
    "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "cone/plan.md": "9958fac31a223197519ec283892fc04aa93493f1dc094a5d4348c90329ce264d",
    "cone/density/plan.md": "5e4190ca4813e0319e3a5c460b84571bb07a3685ec28022ca5751c029d6beed3",
    "regional/window.json": "ec1ee3bedd3fbf2bcc4e9db06a6da17f429d6526e769784d7e3caedfcd9b71e8",
}
M = 10**6
G = F("6.67430e-11")
V = F("14.50")
W = F("0.47")
A = F("0.00004")
D = 10**22


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def evidence():
    docs = {}
    for name, pin in FILES.items():
        raw = (BASE / name).read_bytes()
        need(hashlib.sha256(raw).hexdigest() == pin, "different source " + name)
        if name.endswith(".json"):
            docs[name] = json.loads(raw, parse_float=F)
    return docs


def pi_range():
    def atan(q):
        t = sum(F((-1) ** i, (2 * i + 1) * q ** (2 * i + 1)) for i in range(20))
        return t, t + F(1, 41 * q**41)

    a, b = atan(5)
    c, d = atan(239)
    return F((16 * a - 4 * d) * D // 1, D), F(-(-(16 * b - 4 * c) * D // 1), D)


PI = pi_range()


def radical(val):
    lo = isqrt(val * D**2 // 1)
    return F(lo, D), F(lo + 1, D)


@lru_cache(maxsize=2048)
def sine(x, above):
    need(F(0) <= x <= 1, "outside first radian")
    # Stop after a positive term above or a negative term below.
    y = sum(
        (-1) ** i * x ** (2 * i + 1) / factorial(2 * i + 1)
        for i in range(9 if above else 8)
    )
    return F(-(-y * D // 1) if above else y * D // 1, D)


def intervals(doc):
    event = doc["event.json"]
    ref = datetime.fromisoformat(event["ca_utc"])
    need(event["ephemeris"] == "JPL79" and -event["speed_kms"] == V, "wrong event")
    times = [
        datetime.fromisoformat(t) - ref
        for t in doc["forecast.json"]["record_utc"]
        + doc["regional/window.json"]["recording_utc"]
    ]
    t = [x // timedelta(milliseconds=1) for x in times]
    need(t == [-136200, 104800, 193800, 508800], "clock changed")
    return {"german": t[:2], "both": [t[0], t[3]], "whole": [-600000, 600000]}


def models(doc):
    """Work in primary-radius units, independently of any printed km values."""
    event = doc["event.json"]
    R = event["primary_km"] / 2
    for entry in event["windows"]:
        row = dict(zip(event["window_columns"], entry, strict=True))
        for size, i in (("small", "1"), ("large", "2")):
            k = row["D" + i + "_km"] / (2 * R)
            separation = row["a" + i + "_km"]
            error = row["sigma_a" + i]
            choices = {
                "max": separation + error,
                "central": separation,
                "min": max((1 + k) * R + 1, separation - error),
            }
            if (row["id"], i) == (2, "1"):
                need(choices["min"] < 72 < choices["max"], "72 outside original range")
                choices["72"] = F(72)
            for label, x in choices.items():
                name = f"G{row['id']}-{size}-{label}"
                yield name, k, x / R, 3600 * row["period_h"], (R, R)

    d = doc["dr4-protocol.json"]
    J = d["primary_radius_km"]
    # Separate endpoints specified in cone/plan.md. No pole condition.
    for t, P in enumerate(d["periods_h"], 1):
        for j, label in enumerate(("small", "large")):
            for scope in ("central", "stress"):
                if scope == "central":
                    k, s = d["ratios"][j], d["relative_radii"][j]
                else:
                    k, s = ((F(".0988"), F("3.69")), (F(".8728"), F("4.43")))[j]
                for convention, r in (
                    ("area", radical(J * J / (1 + k * k))),
                    ("primary", (J, J)),
                ):
                    yield f"D{t}-{label}-{scope}-{convention}", k, s, P * 3600, r


def dynamics():
    # WGS84, constant sidereal rate in the printed model, height up to 2.1 km.
    omega = 2 * PI[1] * F("360.98564736629") / (360 * 86400)
    extent = F("6378.137") / (1 - F(".00669437999014")) + F("2.1")
    need(extent * omega < W and extent * omega**2 < A, "rotation outside envelope")


def passage(orbital_speed, orbital_accel, radius):
    """The same bounds apply to the primary and moon for all mass fractions."""
    cross = W + orbital_speed
    vmin = V - cross
    need(0 < radius < 20 and vmin > 0 and 2 * radius < 3 * vmin, "three-second guard")
    # Between two contacts, |x| <= radius and |y| <= radius + 3 cross.
    norm_bound = 2 * radius + 3 * cross
    need(vmin**2 > norm_bound * (A + orbital_accel), "squared distance convexity")


def scale(item, k, s, P, radii):
    lo, hi = radii
    need(0 < k < 1 and s > 1 + k and 0 < P and 0 < lo <= hi, "body scale")
    need(
        all(type(x) is int for key, x in item.items() if key != "coverage_ppm"),
        "noninteger scale",
    )
    rate = 2 * PI[1] / P
    passage(hi * s * rate, hi * s * rate**2, hi)
    need(item["period_milliseconds"] == 1000 * P, "period")
    for field, q in (("primary_mm", 1), ("moon_mm", k), ("orbit_mm", s)):
        need(
            round(q * lo * M) == round(q * hi * M) == item[field], "different " + field
        )
    rho = 3 * s**3 / (G * P**2 * (1 + k**3))
    need(
        (rho * PI[0]) // 1 == (rho * PI[1]) // 1 == item["density_floor_kg_m3"],
        "density",
    )


def margin(units, k, s, P, radii, duration, neighborhood, joined, high):
    """hi=True maximizes the left hand side, minimizing the remaining margin."""
    pi = PI[int(high)]
    c = F(int(neighborhood), 1000)
    b = 10 * c
    elapsed = F(duration, 2000) + 3 * int(joined)
    turns = F(units, 4 * M) + elapsed / P
    z = sine(2 * pi * turns, high)
    sep2 = (s * c) ** 2 + s * s * (1 - c * c) * z * z
    if not joined:
        return (1 - k) ** 2 - sep2
    # |q.x| <= r*(W+orbital_speed)/V by perpendicularity at the minimum.
    skew = (W + radii[int(high)] * s * 2 * pi / P) / V
    return 1 - k * k - sep2 - 2 * k * s * ((skew + b) * z + c * (1 + b * skew))


def certify(item, k, s, P, radii, spans):
    need(
        set(item)
        == {
            "coverage_ppm",
            "primary_mm",
            "moon_mm",
            "orbit_mm",
            "period_milliseconds",
            "density_floor_kg_m3",
        },
        "model fields",
    )
    scale(item, k, s, P, radii)
    cover = item["coverage_ppm"]
    need(set(cover) == set(spans), "window set")
    for w, (left, right) in spans.items():
        need(set(cover[w]) == {"edge", "near"}, "orientation set")
        for angle, pair in cover[w].items():
            need(set(pair) == {"nested", "joined"}, "metric set")
            for test, n in pair.items():
                need(type(n) is int and 0 <= n < M, "phase units")
                params = k, s, P, radii, right - left, angle == "near", test == "joined"
                if n:
                    need(margin(n, *params, True) > 0, "unproved lower bound")
                else:
                    # All reported zeros have a negative margin even at zero.
                    need(margin(0, *params, False) < 0, "positive arc omitted")
                need(margin(n + 1, *params, False) < 0, "unverified rounding")


def verify(data):
    docs = evidence()
    spans = intervals(docs)
    models_data = data["models"]
    header = {
        "closest_passage_pad_s": 3,
        "intervals_ms_from_geocentre": spans,
        "control": "ABSTAIN",
        "stations_credited": 0,
        "trials_sampled": 0,
        "plan": PIN,
        "meaning": "lower bounds on the phase fraction without a separate geometric moon interval",
        "models": models_data,
    }
    need(
        json.dumps(header, sort_keys=True) == json.dumps(data, sort_keys=True)
        and len(models_data) == 41,
        "unexpected cases or claim",
    )
    dynamics()
    count = 0
    for tag, *case in models(docs):
        need(tag in models_data, "absent orbit " + tag)
        item = models_data[tag]
        try:
            certify(item, *case, spans)
        except ValueError as err:
            raise ValueError(f"{tag} {err}") from err
        count += 1
    need(count == 41, "model count")
    return 12 * count


def check(raw):
    data = json.loads(raw)
    need(
        (json.dumps(data, indent=2, sort_keys=True) + "\n").encode() == raw,
        "duplicate or noncanonical fields",
    )
    return verify(data)


if __name__ == "__main__":
    print(
        "PASS",
        check((HERE / "bounds.json").read_bytes()),
        "directed phase bounds. No credited deployment. ABSTAIN",
    )
