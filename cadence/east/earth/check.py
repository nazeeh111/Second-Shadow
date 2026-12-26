"""Independent terrestrial contact replay. Standard library, no project imports."""

import hashlib
import json
import sys
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = HERE.parents[2]
S = 10**16
BILLION = 10**9
P0, P1 = F("3.141592653589793238"), F("3.141592653589793239")
PIN = {
    "cadence/east/earth/plan.md": "abba35ad0ad7193246aae2f2a7a78c239715659c2d3bf38982cdd85c10d4f582",
    "cadence/east/forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "cadence/east/clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
}


def check(expression, message):
    if not expression:
        raise ValueError(message)


def floor(value):
    return value.numerator // value.denominator


def ceil(value):
    return -floor(-value)


def references():
    # 16 atan(1/5) - 4 atan(1/239) by the tangent addition formula.
    def series(d, k):
        return sum(F((-1) ** i, (2 * i + 1) * d ** (2 * i + 1)) for i in range(k))

    check(
        16 * series(5, 16) - 4 * series(239, 17) > P0
        and 16 * series(5, 17) - 4 * series(239, 16) < P1,
        "pi",
    )
    rate = F("360.98564736629") * P1 / (180 * 86400)
    check(
        F("6378.137") + 4 < 6400
        and 6400 * rate < F("0.47")
        and 6400 * rate * rate < F("0.00004"),
        "terrestrial envelope",
    )


def read(folder):
    result = {}
    for path, code in PIN.items():
        source = folder / path
        data = source.read_bytes()
        check(
            not source.is_symlink() and hashlib.sha256(data).hexdigest() == code,
            "source " + path,
        )
        if path.endswith(".json"):
            result[path] = json.loads(data, parse_float=F)
    x = result["cadence/targets.json"]
    f = result["cadence/east/forecast.json"]
    definition = folder / "protocol.md"
    check(
        not definition.is_symlink()
        and hashlib.sha256(definition.read_bytes()).hexdigest()
        == f["inputs"]["protocol.md"],
        "source protocol.md",
    )
    check(
        x["gm30"]["velocity_kms"] == "-14.95"
        and x["half_window_s"] == 600
        and f["star_dr3"] == x["gm30"]["star"] == "3376075917951396096"
        and f["event"] == 111934
        and f["confirmed_deployments"] == 0
        and not f["exclusions"],
        "field contract",
    )
    return result


def families(data, wide):
    # Reconstruct the two *diameters* and the physical axis before evaluation.
    e = data["event.json"]
    for w in e["windows"]:
        fields = dict(zip(e["window_columns"], w, strict=True))
        t = fields["period_h"] - (fields["sigma_h"] if wide else 0)
        for b in ("1", "2"):
            a = fields["a" + b + "_km"]
            r = F(fields["D" + b + "_km"]) / 2
            R = F(e["primary_km"]) / 2
            if wide:
                h = fields["sigma_a" + b]
                check(R + r + 1 <= a + h and h >= 0, "empty radius range")
                a += h
            yield f"GM{fields['id']}.{b}", (R, R), r / R, a / R, 3600 * t
    g = data["dr4-protocol.json"]
    for j, k in enumerate(g["relative_radii"]):
        ratio = g["ratios"][j]
        for name in ("area_equivalent", "primary"):
            den = 1 + ratio**2 if name == "area_equivalent" else F(1)
            radius2 = g["primary_radius_km"] ** 2 / den
            root = isqrt(floor(radius2 * S**2))
            bounds = (F(root, S), F(root + 1, S))
            check(bounds[0] ** 2 <= radius2 < bounds[1] ** 2, "radius")
            times = g["periods_h"]
            errors = data["cadence/targets.json"]["dr4_period_error_h"]
            for i, P in enumerate(times):
                if wide:
                    P -= F(errors[i])
                yield f"DR4.{j + 1}.{name}.{i + 1}", bounds, ratio, k, 3600 * P


@lru_cache(None)
def sin_endpoint(angle, upper):
    """Directed scaled Taylor terms. Use opposite parities at the two ends."""
    check(0 < angle < S, "sine range")
    lo = hi = value = angle
    for j in range(1, 11 if upper else 10):
        den = S * S * (2 * j) * (2 * j + 1)
        lo = lo * angle * angle // den
        hi = -((-hi * angle * angle) // den)
        if j % 2:
            value -= lo if upper else hi
        else:
            value += hi if upper else lo
    return value


def connected(upper, k, t, V):
    n = 2 * P1 / t
    speed = k * upper * n
    lateral = F(47, 100) + speed
    v = V - lateral
    check(v > 0 and 2 * upper / v < 3 and speed / V < F(1, 50), "passage duration")
    change = F(1, 25000) + n * speed
    check(v**2 > change * (2 * upper + 3 * lateral), "convexity")


@lru_cache(None)
def sign(radii, ratio, k, t, V, near, joined, phase, reach, upper):
    # Bound the fixed point of z = sin(pi*p/2 + n*(B+r+a*(z+bc))/V)
    # from outside. No quadratic root or inverse trigonometry.
    check(0 <= phase <= 1 and reach > 0, "domain")
    R = radii[int(upper)]
    pi = P1 if upper else P0
    b, c = (F(1, 100), F(1, 1000)) if near else (F(0), F(0))
    n = 2 * pi / t
    r, a = ratio * R, k * R
    z = S if upper else 0
    for _ in range(10):
        clock = (reach + r + a * (F(z, S) + b * c)) / V
        angle = (pi * phase / 2 + n * clock) * S
        z = sin_endpoint(ceil(angle) if upper else floor(angle), upper)
        check(0 < z < S, "angle iteration")
    z = F(z, S)
    squared = (a * z) ** 2 + (a * c) ** 2 * (1 - z * z)
    if not joined:
        return squared - (R - r) ** 2
    along = a * (z + b * c)
    across = a * (c + b * z)
    ray = (F("0.47") + a * n) / V
    return squared + 2 * r * (along * ray + across) + r**2 - R**2


def interval(pair, low, high):
    check(
        type(pair) is list and len(pair) == 2 and all(type(z) is int for z in pair),
        "interval format",
    )
    a, b = pair
    check(low <= a <= b <= high and b - a <= 1, "precision or domain")
    return a, b


def replay(doc, source=HOME):
    references()
    originals = read(source)
    meta = {
        "event": 111934,
        "contract": "887b83c07b5647233ddbd5e67e07ebadf49cd0e8",
        "inputs": PIN,
        "scope": "Lower bounds for one point star and one shared uniform phase at fixed translation and orbit.",
        "site_reach_km": 6400,
        "motion_limits": ["0.47", "0.00004"],
        "alignment_rad": "0.010",
        "pole_cosine": "0.001",
        "threshold_ppb": 50000000,
        "positive_bound_worst_phase_miss_ppb": BILLION,
        "decision": "ABSTAIN",
        "field_credit": False,
        "exclusions": [],
    }
    special = "GM2.1_expanded_near_joined_5pct_reach_m"
    check(
        type(doc) is dict and set(doc) == set(meta) | {special, "phase_bound_ppb"},
        "inventory",
    )
    check(
        json.dumps({k: doc[k] for k in meta}, sort_keys=True)
        == json.dumps(meta, sort_keys=True),
        "scope changed",
    )
    table = doc["phase_bound_ppb"]
    speeds = {"14.95", "14.50"}
    check(
        set(table) == {"central", "expanded"} and set(doc[special]) == speeds,
        "comparisons",
    )
    n = 0
    keys = originals["cadence/east/forecast.json"]["nominal_ppb"].keys()
    for setting, rows in table.items():
        check(len(rows) == 16 and rows.keys() == keys, "model list")
        for label, bounds, ratio, k, t in families(originals, setting == "expanded"):
            row = rows[label]
            check(
                row.keys() == speeds and 0 < ratio < 1 and k > 1 + ratio and t > 0,
                "model conditions",
            )
            for key, tests in row.items():
                V = F(key)
                connected(bounds[1], k, t, V)
                check(
                    set(tests)
                    == {"edge_nested", "edge_joined", "near_nested", "near_joined"},
                    "tests",
                )
                params = (bounds, ratio, k, t, V)
                for test, limits in tests.items():
                    args = (*params, test.startswith("near"), test.endswith("joined"))
                    a, b = interval(limits, 0, BILLION)
                    if a:
                        check(
                            sign(*args, F(a, BILLION), 6400, True) < 0, "lower endpoint"
                        )
                    check(sign(*args, F(b, BILLION), 6400, False) > 0, "upper endpoint")
                    n += 1
                if setting == "expanded" and label == "GM2.1":
                    lower, upper = interval(doc[special][key], 1, 20000000)
                    check(
                        sign(*params, True, True, F(1, 20), F(lower, 1000), True) < 0
                        and sign(*params, True, True, F(1, 20), F(upper, 1000), False)
                        > 0,
                        "reach",
                    )
                    check(
                        tests["near_joined"][0] > 50000000 > tests["near_nested"][1],
                        "registered comparison",
                    )
    check(n == 256, "incomplete family")
    return n


def parse(data):
    result = json.loads(data)
    check(
        (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        == data,
        "noncanonical result",
    )
    return result


if __name__ == "__main__":
    check(len(sys.argv) == 1, "no private inputs")
    count = replay(parse((HERE / "bounds.json").read_bytes()))
    print(
        count, "contact and containment intervals plus two Earth-reach limits. ABSTAIN."
    )
