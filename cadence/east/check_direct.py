"""Replay the finer geocentric test from 3D directions and the two signed tangent offsets."""

import hashlib
from decimal import Decimal as D
from decimal import localcontext
from itertools import pairwise

from track.independent import (
    AU,
    PI,
    add,
    ensure,
    foot,
    norm,
    scalar,
    scale,
    size,
    triad,
    trig,
    unit,
)

from . import check_bearing as angles
from . import check_orbit as orbit

PINS = {
    "direct-catalogue.json": "74ecc0288e6afc702743f08ac07e81136f53b0a4dfdea9b3036a5ff04d758f1a",
    "direct-rays.json": "a32799c53d6225951462e0d98b657e8c1cdf538581991a985616656dc01b499b",
    "direct-plan.md": "de26885e80c930f6fed3e27159412e1e9c4f5bbcb9651f18277cfede49c07986",
    "bearing.json": "d0858c0dd2511b1cdd56cfeb7a164a7f8178f24b2777b5ff33a038198de207e7",
}
DIRECTIONS = ("printed", "example", "dr3", "dr4_association")


def close(x, y, unit, label):
    ensure(type(x) in (D, int) and abs(x - y) < D("0.52") * D(unit), label)


def valid_flag(flag, expected):
    ensure(flag is bool(expected), "qualification flag")


def xyz(a, d, r):
    return scale(AU * D(r), triad(D(a), D(d))[0])


def in_frame(ray):
    # Form east and north with cross products, independently of any
    # right ascension difference in the original calculation.
    x, y, z = unit(ray)
    east = unit((-y, x, D(0)))
    north = (-z * east[1], z * east[0], x * east[1] - y * east[0])
    return (x, y, z), east, north


def near_offsets(frame, ref, offsets):
    # Verify RA and Dec offsets jointly as a direction.
    center = angles.ray(ref, offsets)[0]
    ensure(
        norm(orbit.minus(frame[0], center)) < D("0.00000052") * PI / 648000000,
        "offsets",
    )


def fits(record, coordinates, frame, positions, epoch, spacings, body_inside):
    approx = coordinates[0]
    offsets = record["star_offsets"]
    near_offsets(frame, approx, offsets)
    pa, sep = record["bearing_deg"], record["distance_mas"]
    angles.check_pair(frame, epoch, pa, sep)
    star = [abs(offsets[0]) < 50, abs(offsets[1]) < D(".5")]
    rel = [D("1.075") < pa < D("1.085"), D("151.5") < sep < D("152.5")]
    for key, expected in (
        ("star_bins", star),
        ("object_bins", body_inside),
        ("relative_bins", rel),
    ):
        for val, truth in zip(record[key], expected, strict=True):
            valid_flag(val, truth)
    valid_flag(record["all_display_bins"], all(star + rel + body_inside))
    step, base = spacings
    path = orbit.project(positions, frame[0])
    (impact, t, v, k, closest), _ = foot(path, step)
    ensure(
        k == {1: 1, 15: 12}[step] and step * k < t < step * (k + 1), "selected segment"
    )
    close(record["time_after_printed_s"], t - base, "1e-8", "time")
    close(record["speed_kms"], v, "1e-7", "speed")
    close(record["impact_km"], impact, "1e-7", "impact")
    angles.close_angle(
        scalar(closest, frame[1]),
        scalar(closest, frame[2]),
        record["normal_deg"],
        D("0.000000051"),
    )
    valid_flag(
        record["in_earlier_lead_interval"], 99318 <= (t - base) * 10**6 <= 105823
    )


def verify(data):
    for name, pin in PINS.items():
        ensure(
            hashlib.sha256((orbit.BASE / name).read_bytes()).hexdigest() == pin, name
        )
    previous = orbit.load("bearing.json")
    angles.verify(previous)
    fits_data = orbit.load("direct-catalogue.json")
    direct = orbit.load("direct-rays.json")
    refs = previous["directions"]
    ensure(
        data["raw_sha256"]
        == {k: PINS["direct-" + k + ".json"] for k in ("catalogue", "rays")}
        and data["examples_sha256"] == PINS["bearing.json"]
        and data["plan_sha256"]
        == PINS["direct-plan.md"]
        == fits_data["plan_sha256"]
        == direct["plan_sha256"]
        and data["reader_commit"] == "ea6070982fa65854c07a703c7c83cf10fc40e227"
        and data["registration"] == "8f3e6d3f213ac6f2db7cf09cd19750b785cff76a"
        and data["star"] == previous["dr3"]
        and data["epoch"] == "2026-12-30T15:57:13Z"
        and data["event"] == 111934
        and data["action"] == "ABSTAIN"
        and data["exclusions"] == []
        and all(
            data[k] is False
            for k in (
                "field_validation",
                "path_correction",
                "provider_method_identified",
            )
        )
        and type(data["confirmed_sites"]) is int
        and data["confirmed_sites"] == 0
        and data["coordinate_offset_units"] == previous["offset_units"]
        and all(
            data[k] == previous[k]
            for k in ("clock_sha256", "forecast_sha256", "recording_utc")
        )
        and data["max_direction_rounding_deg"] == D(".045")
        and data["fixed_star_bearing_margin_deg"] == D(".0016")
        and data["fixed_star_separation_margin_mas"] == D(".004"),
        "identity, precision and scope",
    )

    old = [xyz(r[1], r[2], r[3]) for r in orbit.load("horizons.json")["samples"]]
    interp = add(old[12], scale(D(13) / 15, orbit.minus(old[13], old[12])))
    samples = direct["samples"]
    ensure(
        [r[0] for r in samples] == [f"2026-Dec-30 15:57:{s}" for s in (12, 13, 14)],
        "epochs",
    )
    fine = [xyz(a, d, r) for _, a, d, _, _, r, _ in samples]
    ray, east, north = in_frame(interp)
    target = unit(fine[1])
    mas = PI / 648000000
    components = (
        scalar(target, east),
        scalar(target, north),
        norm(orbit.minus(target, ray)),
    )
    for value, ref in zip(
        data["direct_minus_interpolation_mas"], components, strict=True
    ):
        close(value, ref / mas, "1e-8", "interpolation residual")

    for frame_name, key, index in (
        ("icrf", "astrometric", 1),
        ("apparent", "apparent", 3),
    ):
        ref = refs[key]
        origin = angles.ray(ref[0])
        body = data["body_" + frame_name]
        pos = [xyz(s[index], s[index + 1], s[5]) for s in samples]
        near_offsets(in_frame(pos[1]), ref[1], body["offsets"])
        for i, (q, step, mult, half) in enumerate(
            zip(
                body["offsets"],
                body["half_steps"],
                (240000000, 3600000),
                (D(50), D(".5")),
                strict=True,
            )
        ):
            close(step, size(D(samples[1][index + i])) * mult, "1e-6", "half step")
            label = body["coordinate_bins"][i]
            ensure(
                (label == "inside" and abs(q) + step < half)
                or (label == "outside" and abs(q) - step > half),
                "body coordinate class",
            )
        bounds = []
        for s in samples:
            a, d, r = [D(s[j]) for j in (index, index + 1, 5)]
            da = (size(a) + size(d)) * PI / 180
            bounds.append(AU * (size(r) + da * (r + size(r))))
            ensure(
                da < D(".004") * mas
                and da < trig(150 * mas)[1] * trig(D(".0016") * PI / 180)[1],
                "fixed-star distance and bearing bounds",
            )
        normals = data["normals_at_printed_stars"][frame_name]
        for (x, y), report in zip(pairwise(pos), normals, strict=True):
            move = orbit.minus(y, x)
            e, n = scalar(move, origin[1]), scalar(move, origin[2])
            speed = (e * e + n * n).sqrt()
            close(report["speed_kms"], speed, "1e-7", "normal speed")
            angles.close_angle(n, -e, report["normal_deg"], D("0.000000051"))
            tilt = D(".00125") * PI / 648000
            ensure(
                2 * max(bounds) + norm(move) * tilt
                < speed * trig(D(".04499") * PI / 180)[1],
                "turn",
            )
            ensure(
                report["normal_deg"] + D(".045") < D("1.075"), "normal versus bearing"
            )
            valid_flag(report["possible_printed_angle"], False)

    primary = refs["astrometric"]
    axis, e, n = angles.ray(primary[0])
    ensure(set(data["comparisons"]) == set(DIRECTIONS), "star labels")
    for name in DIRECTIONS:
        pair = data["comparisons"][name]
        if name == "printed":
            frame = axis, e, n
        elif name == "example":
            frame = angles.ray(
                primary[0], previous["at_printed_second"]["star_offsets"]
            )
        else:
            item = fits_data[name]
            offset = add(
                scale(mas * item["east_mas"], e), scale(mas * item["north_mas"], n)
            )
            frame = in_frame(add(axis, offset))
        for val in (interp, fine[1]):
            # Both asteroid coordinates are strictly in their display bins.
            r0 = angles.ray(primary[1])[0]
            cos_dec = norm(r0[:2])
            ensure(
                norm(orbit.minus(unit(val), r0)) < mas and cos_dec > D(".9"),
                "body proximity",
            )
            x, y, z = unit(val)
            a, d, f = r0
            ensure(
                abs(a * y - d * x) < cos_dec * norm((x, y)) * trig(D(".75") * mas)[1]
                and abs(cos_dec * z - f * norm((x, y))) < trig(D(".5") * mas)[1],
                "asteroid bins",
            )
        fits(pair["15s"], primary, frame, old, interp, (15, 193), [True, True])
        fits(pair["1s"], primary, frame, fine, fine[1], (1, 1), [True, True])
        item = pair["1s"]
        errors = [abs(item["bearing_deg"] - D("1.08")), abs(item["distance_mas"] - 152)]
        for value, half, margin, label in zip(
            errors,
            (D(".005"), D(".5")),
            (D(".0016"), D(".004")),
            pair["one_second_bins_at_fixed_star"],
            strict=True,
        ):
            ensure(
                (label == "outside" and value - margin > half)
                or (label == "inside" and value + margin < half),
                "fixed-star qualification",
            )


def audit(data):
    with localcontext() as ctx:
        ctx.prec = 54
        verify(data)


if __name__ == "__main__":
    audit(orbit.load("direct.json"))
    print(
        "Three epochs, four directions of motion, two catalogue alternatives and two examples checked. ABSTAIN."
    )
