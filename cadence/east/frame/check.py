"""Isolated reader. Reconstruct the effects from saved Earth vectors and rotations.

Run with python3 -IB cadence/east/frame/check.py.  This code has no imports
from the project or ERFA.  The Earth ephemeris and rotation matrices remain
external inputs, verified by a separate rebuild of the pinned C library.
"""

import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
R = math.pi / 648000000
SUN = 1.97412574336e-8
PINS = {
    "frame/plan.md": "8f993fd89e561e30c4338817aad22790a7ee011517bda7fd22b4091ba2f2af02",
    "frame/vectors.json": "73fe7d6f751964db1226cd721d548bb5b6c58ddef3441b81882e8619ac3cb468",
    "frame/comparison.json": "b9ce2475421f359ac5bafcd6a45d758e666ff91698ebc8b5fc925ae406a93dab",
    "frame/convert.c": "fae2f26e03e128daf14b45c2bcaf6d3fe3e73f2f4a8422291640db9e26113ed9",
    "direct-rays.json": "a32799c53d6225951462e0d98b657e8c1cdf538581991a985616656dc01b499b",
    "direct-catalogue.json": "74ecc0288e6afc702743f08ac07e81136f53b0a4dfdea9b3036a5ff04d758f1a",
    "clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
}
ERFA = "9915ba38c9365f8b0738269b8c2ac1fdd5f8dee3"
PLAN = "00c73bd873bc66d245abcf011a6ad0010c1005f2"
SYS = ("iau1976", "iau2006")
STARS = ("chart", "dr3", "dr4_association")


def demand(ok, msg):
    if not ok:
        raise ValueError(msg)


def near(x, y, tol, why):
    demand(type(x) in (float, int) and abs(x - y) <= tol, why)


def match(actual, target, tol, why):
    demand(len(actual) == len(target), why)
    for x, y in zip(actual, target, strict=True):
        near(x, y, tol, why)


def dot(p, q):
    return math.fsum(x * y for x, y in zip(p, q, strict=True))


def unit(p):
    n = math.hypot(*p)
    return tuple(z / n for z in p)


def cross(p, q):
    a, b, c = p
    x, y, z = q
    return b * z - c * y, c * x - a * z, a * y - b * x


def basis(a, d):
    u, v, s, t = math.cos(a), math.sin(a), math.sin(d), math.cos(d)
    return ((u * t, v * t, s), (-v, u, 0), (-u * s, -v * s, t))


def sky(p):
    return math.atan2(p[1], p[0]), math.atan2(p[2], math.hypot(*p[:2]))


def tangent(p):
    return basis(*sky(p))


def angle(p, q):
    z, x, y = tangent(q)
    return (
        math.atan2(math.hypot(*cross(p, q)), dot(p, z)) / R,
        math.degrees(math.atan2(dot(x, p), dot(y, p))),
    )


def text_ray(hour, minutes, seconds, d, m, s):
    return basis(
        (3600 * hour + 60 * minutes + seconds) * 15000 * R,
        (3600 * d + 60 * m + s) * 1000 * R,
    )[0]


C = text_ray(6, 29, 50.6175, 21, 33, 0.019)
A = text_ray(6, 29, 50.6177, 21, 33, 0.170)
S = text_ray(6, 31, 30.0125, 21, 31, 52.948)
B = text_ray(6, 31, 30.0127, 21, 31, 53.100)
K = math.hypot(*S[:2])


def input_rays(row, fits):
    p = basis(*map(math.radians, map(float, row[1:3])))[0]
    h = basis(*map(math.radians, map(float, row[3:5])))[0]
    rays = {"chart": C, "jpl": p, "infinite": p}
    _, x, y = tangent(C)
    for key in STARS[1:]:
        east = fits[key]["east_mas"] * R
        north = fits[key]["north_mas"] * R
        rays[key] = unit(
            [a + b * east + c * north for a, b, c in zip(C, x, y, strict=True)]
        )
    if row[0].endswith(":13"):
        rays["printed"] = A
        rays["rounding_example"] = text_ray(6, 29, 50.61749, 21, 33, 0.01870)
        for tag, base, sign in (("north", A, 1), ("south", C, -1)):
            rays[tag] = unit(
                [
                    a + sign * 0.25 * R * b
                    for a, b in zip(base, tangent(base)[2], strict=True)
                ]
            )
    return rays, h, float(row[5])


def milliarc(q, center, east=K):
    a, b = sky(q)
    u, v = sky(center)
    return ((a - u) * east / R, (b - v) / R)


def physics(ray, environment, rng):
    """Use the vector triple product and radial/transverse velocity split."""
    e = environment["sun_to_earth"]
    r = environment["sun_distance"]
    q = (
        ray
        if rng == 0
        else unit([r * a + rng * b for a, b in zip(e, ray, strict=True)])
    )
    den = dot(q, q) + dot(q, e)
    demand(den > 1, "deflection near limb outside this test")
    w = SUN / (r * den)
    pq, pe = dot(ray, q), dot(ray, e)
    p = [a + w * (b * pq - c * pe) for a, b, c in zip(ray, e, q, strict=True)]
    v = environment["barycentric_v_over_c"]
    beta2 = dot(v, v)
    inverse = math.sqrt(1 - beta2)
    near(environment["reciprocal_gamma"], inverse, 1e-14, "Lorentz factor")
    vdot = dot(p, v)
    # (1 - inverse) / beta^2 = 1 / (1 + inverse)
    return unit(
        [
            a * (inverse - SUN / r * vdot)
            + b * (1 + vdot * (1 - inverse) / beta2 + SUN / r)
            for a, b in zip(p, v, strict=True)
        ]
    )


def rotation(context, system):
    a = context[system]
    demand(len(a) == 9, "matrix size")
    r = [a[0:3], a[3:6], a[6:9]]
    for i, u in enumerate(r):
        for j, v in enumerate(r):
            near(dot(u, v), float(i == j), 3e-14, "orthogonal")
    match(cross(*r[:2]), r[2], 3e-14, "handedness")
    return r


def rebuild(block, row, fits, second):
    ctx = block["context"]
    near(ctx["jd_tt"][0], 2461404.5, 0, "TT day")
    near(
        ctx["jd_tt"][1] * 86400,
        15 * 3600 + 57 * 60 + 13 + second + 69.184,
        1e-8,
        "TT offset",
    )
    near(math.hypot(*ctx["sun_to_earth"]), 1, 1e-12, "solar direction")
    demand(
        0.98 < ctx["sun_distance"] < 1.02
        and 9.5e-5 < math.hypot(*ctx["barycentric_v_over_c"]) < 1.1e-4,
        "Earth data",
    )
    rays, h, au = input_rays(row, fits)
    demand(rays.keys() == block["directions"].keys(), "missing ray")
    actual = {}
    for k in SYS:
        matrix = rotation(ctx, k)
        actual[k] = {}
        for name, p in rays.items():
            finite = au if name in ("jpl", "printed", "north") else 0
            b = physics(p, ctx, finite)
            apparent = tuple(dot(r, b) for r in matrix)
            data = block["directions"][name]
            match(sky(apparent), data[k], R * 0.000003, "aberration or rotation")
            if k == "iau2006":
                distant = physics(p, ctx, 0)
                cirs = sky([dot(r, distant) for r in matrix])
                match(
                    cirs, data["distant_via_cirs"], R * 0.000003, "equation of origins"
                )
            actual[k][name] = apparent
    return rays, h, actual


def verify_translation(row, star, body):
    # Intersect allowable intervals for one correction on each axis.
    for i, half in enumerate((0.75 * K, 0.5)):
        a, b = milliarc(star, S)[i], milliarc(body, B)[i]
        low, high = max(-half - a, -half - b), min(half - a, half - b)
        near(row["translation_mas"][i], (low + high) / 2, 1e-5, "shift")
        near(row["remaining_mas"][i], (high - low) / 2, 1e-5, "bin intersection")
    demand(
        row["both_strictly_inside"] is (min(row["remaining_mas"]) > 0.0001),
        "false simultaneous classification",
    )


def bins(row, rays, apparent, s, p):
    reserve = 1.0
    for tag, v, ref in (
        ("star_icrf", rays[s], C),
        ("object_icrf", rays[p], A),
        ("star_date", apparent[s], S),
        ("object_date", apparent[p], B),
    ):
        east, north = milliarc(v, ref, 1)
        match(
            row["residuals_us_mas"][tag],
            (east / 0.015, north),
            0.0001,
            "coordinate residual",
        )
        reserve = min(reserve, 1 - abs(east) / 0.75, 1 - abs(north) / 0.5)
    near(row["smallest_fraction_left"], reserve, 6e-6, "rounding slack")
    sep, pa = angle(apparent[p], apparent[s])
    demand(
        row["all_eight_inside"] is (reserve > 0.0001)
        and row["separation_inside"] is (151.5 < sep < 152.5)
        and row["angle_inside"] is (1.075 < pa < 1.085),
        "display classification",
    )


def delta(p, q):
    return [x - y for x, y in zip(milliarc(p, B), milliarc(q, S), strict=True)]


def verify(doc, raw, obs, fits):
    demand(
        doc["registered_at"] == raw["registration"] == PLAN
        and doc["erfa"] == raw["erfa"] == ERFA
        and doc["plan_sha256"] == PINS["frame/plan.md"]
        and doc["raw_sha256"] == PINS["frame/vectors.json"],
        "registration",
    )
    demand(
        doc["event"] == 111934
        and doc["utc"] == "2026-12-30T15:57:13Z"
        and doc["confirmed_sites"] == 0
        and doc["exclusions"] == []
        and doc["action"] == "ABSTAIN"
        and all(
            doc[k] is False
            for k in (
                "field_validation",
                "path_correction",
                "provider_method_identified",
            )
        ),
        "unearned claim",
    )
    demand(
        obs["orbit"] == "JPL79"
        and obs["earth"] == "DE441"
        and obs["frame"] == "geocentric"
        and fits["event"] == 111934
        and not fits["parallax"]
        and not fits["radial_velocity"],
        "inputs",
    )
    demand(
        set(raw["samples"]) == {"-1", "0", "1"} and set(doc["systems"]) == set(SYS),
        "scope",
    )
    match(doc["apparent_printed"], angle(B, S), 1e-5, "apparent printed")
    match(doc["astrometric_printed"], angle(A, C), 1e-5, "astrometric printed")
    all_cases = []
    for t, row in zip((-1, 0, 1), obs["samples"], strict=True):
        demand(row[0] == f"2026-Dec-30 15:57:{13 + t}", "source time")
        rays, h, frames = rebuild(raw["samples"][str(t)], row, fits, t)
        all_cases.append((rays, h, frames))
        for mode, ap in frames.items():
            record = doc["systems"][mode]
            trial = record["one_second"][str(t)]
            p = ap["jpl"]
            match(
                trial["erfa_minus_horizons"],
                milliarc(p, h),
                1e-5,
                "reported displacement",
            )
            match(
                trial["finite_minus_infinite"],
                milliarc(p, ap["infinite"]),
                1e-5,
                "solar deflection",
            )
            for star in STARS:
                match(
                    trial["same_frame"][star],
                    angle(p, ap[star]),
                    1e-5,
                    "paired direction",
                )
                match(
                    trial["mixed_with_horizons"][star],
                    angle(h, ap[star]),
                    1e-5,
                    "inconsistent direction",
                )
            if t != 0:
                continue
            match(doc["mixed_jpl_and_printed"], angle(h, S), 1e-5, "mixed pair")
            match(
                doc["jpl_apparent_minus_printed_body"],
                milliarc(h, B),
                1e-5,
                "mixed object",
            )
            match(
                record["printed_body_residual"],
                milliarc(ap["printed"], B),
                1e-5,
                "body shift",
            )
            match(
                record["printed_star_residual"],
                milliarc(ap["chart"], S),
                1e-5,
                "star shift",
            )
            match(
                record["body_minus_star_residual"],
                delta(ap["printed"], ap["chart"]),
                1e-5,
                "common frame",
            )
            match(
                record["printed_pair_transformed"],
                angle(ap["printed"], ap["chart"]),
                1e-5,
                "printed pair",
            )
            match(record["jpl_body_residual"], milliarc(p, B), 1e-5, "JPL object")
            match(record["jpl_pair_residual"], delta(p, ap["chart"]), 1e-5, "JPL pair")
            verify_translation(record["witness_at_centers"], ap["chart"], ap["printed"])
            verify_translation(
                record["witness_plus_minus_quarter_mas"], ap["south"], ap["north"]
            )
            match(
                record["example_apparent"],
                angle(ap["jpl"], ap["rounding_example"]),
                1e-5,
                "example apparent",
            )
            match(
                record["example_astrometric"],
                angle(rays["jpl"], rays["rounding_example"]),
                1e-5,
                "example astrometric",
            )
            for key, s, b in (
                ("centers", "chart", "printed"),
                ("quarter", "south", "north"),
                ("dr3", "dr3", "jpl"),
                ("dr4_association", "dr4_association", "jpl"),
                ("rounding_example", "rounding_example", "jpl"),
            ):
                bins(record["untranslated"][key], rays, ap, s, b)
    return all_cases


def load():
    for name, goal in PINS.items():
        demand(
            hashlib.sha256((SRC / name).read_bytes()).hexdigest() == goal,
            "changed " + name,
        )
    return [
        json.loads((SRC / f).read_bytes())
        for f in (
            "frame/comparison.json",
            "frame/vectors.json",
            "direct-rays.json",
            "direct-catalogue.json",
        )
    ]


if __name__ == "__main__":
    verify(*load())
    print(
        "Two rotations at three epochs. Eight coordinate checks per pair. No shift applied. ABSTAIN."
    )
