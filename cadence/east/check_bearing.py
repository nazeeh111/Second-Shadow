"""Recover both examples from Cartesian directions and audit the required lead."""

import hashlib
from decimal import Decimal as D
from decimal import localcontext

from track.independent import (
    AU,
    PI,
    add,
    ensure,
    foot,
    norm,
    scalar,
    scale,
    triad,
    trig,
    unit,
)

from . import check_orbit as prior

PLAN = "02effd4da9bd31f5fadae7e340674fe0db7ffbb9f58232a66f5a46abe41a0582"
REV = "2f38cda32fdab7b4809f0d6fa269d9001fe9ffb1"
BODY = "06 29 50.6177 +21 33 00.170"
APPARENT = "06 31 30.0127 +21 31 53.100"


def ray(text, offset=(0, 0)):
    h, m, s, d, a, b = map(D, text.split())
    x, y = offset
    return triad(
        15 * (h + (m + (s + x * D("1e-6")) / 60) / 60),
        d + (a + (b + y * D("0.001")) / 60) / 60,
    )


def close_angle(x, y, deg, precision):
    # Compare unit vectors directly. No inverse trigonometric function is required.
    ensure(type(deg) is D and D(0) < deg < 2, "bearing range and encoding")
    cosine, sine = trig(PI * deg / 180)
    delta = prior.minus(unit((x, y)), (sine, cosine))
    ensure(norm(delta) < precision * PI / 180, "bearing direction")


def check_pair(star, body, pa, mas):
    r, e, n = star
    close_angle(scalar(body, e), scalar(body, n), pa, D("0.000000051"))
    ensure(
        type(mas) is D and 100 < mas < 200 and scalar(r, body) > 0, "angular distance"
    )
    chord = norm(prior.minus(r, unit(body)))
    expected = 2 * trig(mas * PI / (2 * 180 * 3600000))[1]
    ensure(
        abs(chord - expected) < D("0.00000051") * PI / (180 * 3600000),
        "angular separation",
    )


def member(angles, example):
    for key in ("star_offsets", "object_offsets"):
        x, y = example[key]
        ensure(
            all(type(q) is D for q in (x, y)) and abs(x) < 50 and abs(y) < D("0.5"),
            "coordinate bin",
        )
    frame = ray(angles[0], example["star_offsets"])
    body = ray(angles[1], example["object_offsets"])[0]
    angle = example["bearing_deg"]
    dist = example["separation_mas"]
    ensure(
        abs(angle - D("1.08")) < D("0.005") and abs(dist - 152) < D("0.5"),
        "joint example",
    )
    return frame, body, angle, dist


def verify(data):
    motion = prior.load("geocenter.json")
    prior.verify(motion)
    base = prior.BASE
    ensure(
        data["motion_sha256"]
        == hashlib.sha256((base / "geocenter.json").read_bytes()).hexdigest()
        and data["plan_sha256"]
        == PLAN
        == hashlib.sha256((base / "bearing-plan.md").read_bytes()).hexdigest()
        and data["plan_commit"] == REV
        and data["page_sha256"] == prior.load("chart.json")["page_sha256"],
        "evidence identity",
    )
    stamp = prior.load("../targets.json")["gm30"]
    table = prior.load("../chart.json")["gm30"]
    frames = {
        "astrometric": [stamp["astrometric"], BODY],
        "apparent": [table["apparent"], APPARENT],
    }
    ensure(
        data["event"] == 111934
        and data["dr3"] == stamp["star"]
        and data["source"] == stamp["url"]
        and data["directions"] == frames
        and data["offset_units"]
        == ["microsecond of RA time", "milliarcsecond of declination"]
        and data["action"] == "ABSTAIN"
        and data["exclusions"] == []
        and data["path_update"] is False
        and data["provider_convention_established"] is False
        and all(
            motion[k] == data[k]
            for k in ["clock_sha256", "forecast_sha256", "recording_utc"]
        ),
        "scope",
    )
    centers = data["centers_deg_mas"]
    for key, (s, b) in frames.items():
        check_pair(ray(s), ray(b)[0], *centers[key])
    check_pair(*member(frames["apparent"], data["apparent_pair_only"]))

    rows = prior.load("horizons.json")["samples"]
    xyz = [scale(D(r) * AU, triad(D(a), D(b))[0]) for _, a, b, r, *_ in rows]
    epoch = add(xyz[12], scale(D(13) / 15, prior.minus(xyz[13], xyz[12])))
    check_pair(ray(stamp["astrometric"]), epoch, *centers["jpl_at_printed_second"])
    star, published, pa, sep = member(frames["astrometric"], data["at_printed_second"])
    # The stored offsets are rounded to 1e-6 mas in declination and
    # 1e-6 microseconds of time in right ascension.
    ensure(
        norm(prior.minus(published, unit(epoch)))
        < D("0.00000052") * PI / (180 * 3600000),
        "same interpolated asteroid",
    )
    check_pair(star, epoch, pa, sep)
    path = prior.project(xyz, star[0])
    (impact, time, _, segment, closest), _ = foot(path, 15)
    fit = data["closest_for_same_star"]
    ensure(
        segment == 12
        and abs(time - 193 - fit["time_after_printed_s"]) < D("0.00000001")
        and abs(impact - fit["impact_km"]) < D("0.0000001"),
        "moving minimum",
    )
    close_angle(
        scalar(closest, star[1]),
        scalar(closest, star[2]),
        fit["normal_deg"],
        D("0.00000001"),
    )

    # Use the independently checked perturbation envelope. Test the two
    # endpoint rays against the short and long time limits by cross product.
    nominal = motion["grid"][0]
    errors = motion["sample_and_star_print_limits"]
    v, b = nominal["speed_kms"], nominal["distance_km"]
    dv, db = errors["speed_kms"], errors["impact_km"]
    jitter = D("0.003")
    ensure(dv / (v - D("1e-7")) < trig(jitter * PI / 180)[1], "acute rotation bound")
    ensure(
        errors["time_s"] + abs(nominal["delta_time_s"]) + D("0.5") < 2,
        "bracket remains valid across a half second",
    )
    bound = data["necessary_lead"]
    a = bound["min_lead_us"]
    z = bound["max_lead_us"]
    ensure(
        type(a) is int
        and type(z) is int
        and 50000 < a < z < 500000
        and a < (time - 193) * 10**6 < z,
        "epoch alternatives",
    )
    dv += D("1e-7")
    db += D("1e-7")
    normal = nominal["normal_deg"]
    jitter += D("1e-7")
    low, high = D("1.075") - normal - jitter, D("1.085") - normal + jitter
    c, s = trig(PI * low / 180)
    ensure(c * (v + dv) * a < 10**6 * s * (b - db), "lower time bound")
    c, s = trig(PI * high / 180)
    ensure(c * (v - dv) * z > 10**6 * s * (b + db), "upper time bound")
    ensure(
        bound["nearest_20ms_grid_compatible"] is False
        and bound["nearest_tenth_compatible"] is False
        and bound["nearest_second_ruled_out_by_bound"] is False,
        "timing conclusions",
    )


def audit(data):
    with localcontext() as ctx:
        ctx.prec = 54
        verify(data)


if __name__ == "__main__":
    audit(prior.load("bearing.json"))
    print("Two coordinate pairs, interpolated ray and timing bracket checked. ABSTAIN.")
