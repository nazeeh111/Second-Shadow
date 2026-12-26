"""Change both directions together before comparing apparent positions."""

import argparse
import hashlib
import json
import math
import subprocess
from decimal import Decimal as D
from pathlib import Path

from .. import bearing, direct

HOME = Path(__file__).resolve().parent
EAST = HOME.parent
REG = "00c73bd873bc66d245abcf011a6ad0010c1005f2"
ROOT = "9915ba38c9365f8b0738269b8c2ac1fdd5f8dee3"
PLAN = "8f993fd89e561e30c4338817aad22790a7ee011517bda7fd22b4091ba2f2af02"
FRAMES = ("iau2006", "iau1976")
STARS = ("chart", "dr3", "dr4_association")
MAS = math.radians(1.0 / 3600000.0)
# Both east residuals use the *same* reference declination.
DEC0 = math.radians(float(bearing.parse(bearing.DATE)[1]))
COS = math.cos(DEC0)
RAW = HOME / "vectors.json"
OUT = HOME / "comparison.json"


def check(value, label):
    if not value:
        raise ValueError(label)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def encode(doc):
    return (json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def pinned():
    check(sha(HOME / "plan.md") == PLAN, "comparison protocol")
    check(
        sha(EAST / "clock.json")
        == "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
        "clock",
    )
    check(
        sha(EAST / "forecast.json")
        == "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
        "forecast",
    )
    check(
        sha(EAST / "direct.json")
        == "1cb00bfacffe69f7532db9839813bc4855996434855395086d3a831f6de59bb1",
        "previous check",
    )
    _, samples, fits = direct.inputs()
    return samples, fits


def radians(pair):
    return [math.radians(float(x)) for x in pair]


def cases(samples, fits):
    for t, row in zip((-1, 0, 1), samples, strict=True):
        yield t, "chart", radians(bearing.parse(bearing.ICRF)), 0
        for tag in STARS[1:]:
            yield t, tag, radians(direct.catalogue_star(fits[tag])), 0
        yield t, "jpl", radians(row[1:3]), float(row[5])
        yield t, "infinite", radians(row[1:3]), 0
        if t == 0:
            # Synthetic in-bin counterexample, added after the nominal comparison.
            yield (
                0,
                "rounding_example",
                radians(bearing.shift(bearing.ICRF, (-10, -0.30))),
                0,
            )
            yield 0, "printed", radians(bearing.parse(bearing.AST)), float(row[5])
            for label, source, depth, step in (
                ("south", bearing.ICRF, 0, "-0.25"),
                ("north", bearing.AST, float(row[5]), "0.25"),
            ):
                a, d = bearing.parse(source)
                yield 0, label, radians([a, d + D(step) / 3600000]), depth


def evaluate(exe, samples, fits):
    rows = list(cases(samples, fits))
    request = "".join(f"{t} {a:.17g} {d:.17g} {r:.17g}\n" for t, _, (a, d), r in rows)
    answer = subprocess.check_output(
        [str(exe.resolve())], input=request, text=True, timeout=45
    )
    out = {}
    for actual, (t, key, _, r) in zip(answer.splitlines(), rows, strict=True):
        v = list(map(float, actual.split()))
        check(len(v) == 35 and v[0] == t and all(map(math.isfinite, v)), "ERFA shape")
        context = {
            "jd_tt": v[1:3],
            "sun_distance": v[3],
            "reciprocal_gamma": v[4],
            "sun_to_earth": v[5:8],
            "barycentric_v_over_c": v[8:11],
            "iau2006": v[11:20],
            "iau1976": v[20:29],
        }
        block = out.setdefault(str(t), {"context": context, "directions": {}})
        check(block["context"] == context, "changed context within an epoch")
        entry = {"iau2006": v[29:31], "iau1976": v[31:33], "distant_via_cirs": v[33:35]}
        if r == 0:
            check(
                max(
                    abs(x - y)
                    for x, y in zip(entry["iau2006"], entry["distant_via_cirs"])
                )
                < MAS * 0.000002,
                "CIRS check",
            )
        block["directions"][key] = entry
    return {"erfa": ROOT, "registration": REG, "samples": out}


def same_vectors(stored, observed):
    """Permit platform differences in the final few floating-point bits."""
    if type(stored) is dict:
        check(
            type(observed) is dict and stored.keys() == observed.keys(), "vector labels"
        )
        for key in stored:
            same_vectors(stored[key], observed[key])
    elif type(stored) is list:
        for x, y in zip(stored, observed, strict=True):
            same_vectors(x, y)
    elif type(stored) is float:
        check(type(observed) is float and abs(stored - observed) < 3e-14, "ERFA replay")
    else:
        check(stored == observed, "identity")


def diff(body, star):
    return ((body[0] - star[0]) * COS / MAS, (body[1] - star[1]) / MAS)


def angles(body, star):
    a = body[0] - star[0]
    d = body[1] - star[1]
    east = math.cos(body[1]) * math.sin(a)
    north = (
        math.sin(d) + 2 * math.cos(body[1]) * math.sin(star[1]) * math.sin(a / 2) ** 2
    )
    return math.asin(math.hypot(east, north)) / MAS, math.degrees(
        math.atan2(east, north)
    )


def measure(body, star):
    return compact(angles(body, star))


def compact(xs):
    return [round(x, 5) for x in xs]


def subtract(v, w):
    return [x - y for x, y in zip(v, w, strict=True)]


def witness(body, star):
    """Chebyshev center of two residuals, separately in RA and declination."""
    shift = [-(x + y) / 2 for x, y in zip(body, star, strict=True)]
    slack = [
        h - max(abs(x + s), abs(y + s))
        for x, y, h, s in zip(body, star, (0.75 * COS, 0.5), shift, strict=True)
    ]
    return {
        "translation_mas": compact(shift),
        "remaining_mas": compact(slack),
        "both_strictly_inside": min(slack) > 0.0001,
    }


def round_test(star, body, out_star, out_body):
    """Half a display bin on each of four pairs. Use RA time before scaling."""
    checks = {}
    for key, proposed, printed in [
        ("star_icrf", star, bearing.ICRF),
        ("object_icrf", body, bearing.AST),
        ("star_date", out_star, bearing.DATE),
        ("object_date", out_body, bearing.APP),
    ]:
        a, d = radians(bearing.parse(printed))
        east = (proposed[0] - a) / MAS / 0.015
        north = (proposed[1] - d) / MAS
        checks[key] = [east, north]
    reserve = min(
        1 - abs(v) / half
        for diff in checks.values()
        for v, half in zip(diff, (50, 0.5), strict=True)
    )
    separation, pa = angles(out_body, out_star)
    return {
        "residuals_us_mas": {k: compact(v) for k, v in checks.items()},
        "smallest_fraction_left": round(reserve, 5),
        "all_eight_inside": reserve > 0.0001,
        "angle_inside": 1.075 < pa < 1.085,
        "separation_inside": 151.5 < separation < 152.5,
    }


def round_inputs(samples, fits, current, mode):
    input_rays = {tag: xy for t, tag, xy, _ in cases(samples, fits) if t == 0}
    return {
        tag: round_test(
            input_rays[s], input_rays[p], current[s][mode], current[p][mode]
        )
        for tag, s, p in (
            ("centers", "chart", "printed"),
            ("quarter", "south", "north"),
            ("dr3", "dr3", "jpl"),
            ("dr4_association", "dr4_association", "jpl"),
            ("rounding_example", "rounding_example", "jpl"),
        )
    }


def score(raw, samples, fits):
    chart, target = [radians(bearing.parse(s)) for s in (bearing.DATE, bearing.APP)]
    astrometric = [radians(bearing.parse(s)) for s in (bearing.ICRF, bearing.AST)]
    current = raw["samples"]["0"]["directions"]
    jpl = radians(samples[1][3:5])
    summary = {
        "event": 111934,
        "action": "ABSTAIN",
        "registered_at": REG,
        "plan_sha256": PLAN,
        "erfa": ROOT,
        "raw_sha256": hashlib.sha256(encode(raw)).hexdigest(),
        "utc": "2026-12-30T15:57:13Z",
        "abscissa": "east at printed apparent star declination",
        "offset_units": ["east mas", "north mas"],
        "angle_units": ["separation mas", "bearing deg east of north"],
        "field_validation": False,
        "path_correction": False,
        "confirmed_sites": 0,
        "exclusions": [],
        "provider_method_identified": False,
        "astrometric_printed": measure(astrometric[1], astrometric[0]),
        "apparent_printed": measure(target, chart),
        "jpl_apparent_minus_printed_body": compact(diff(jpl, target)),
        "mixed_jpl_and_printed": measure(jpl, chart),
        "systems": {},
    }
    for mode in FRAMES:
        s = current["chart"][mode]
        a = current["printed"][mode]
        body, star = diff(a, target), diff(s, chart)
        central = witness(body, star)
        adjust = witness(
            diff(current["north"][mode], target), diff(current["south"][mode], chart)
        )
        record = {
            "printed_body_residual": compact(body),
            "printed_star_residual": compact(star),
            "body_minus_star_residual": compact(subtract(body, star)),
            "printed_pair_transformed": measure(a, s),
            "witness_at_centers": central,
            "witness_plus_minus_quarter_mas": adjust,
            "jpl_body_residual": compact(diff(current["jpl"][mode], target)),
            "jpl_pair_residual": compact(
                subtract(diff(current["jpl"][mode], target), star)
            ),
            "example_apparent": measure(
                current["jpl"][mode], current["rounding_example"][mode]
            ),
            "example_astrometric": measure(
                radians(samples[1][1:3]),
                radians(bearing.shift(bearing.ICRF, (-10, -0.30))),
            ),
            "untranslated": round_inputs(samples, fits, current, mode),
            "one_second": {},
        }
        for t, row in zip((-1, 0, 1), samples, strict=True):
            src = raw["samples"][str(t)]["directions"]
            p = src["jpl"][mode]
            h = radians(row[3:5])
            record["one_second"][str(t)] = {
                "erfa_minus_horizons": compact(diff(p, h)),
                "finite_minus_infinite": compact(diff(p, src["infinite"][mode])),
                "same_frame": {tag: measure(p, src[tag][mode]) for tag in STARS},
                "mixed_with_horizons": {
                    tag: measure(h, src[tag][mode]) for tag in STARS
                },
            }
        summary["systems"][mode] = record
    return summary


def run(binary=None, write=False):
    samples, fits = pinned()
    if write:
        check(
            binary is not None and not RAW.exists() and not OUT.exists(),
            "initial capture only",
        )
        raw = evaluate(binary, samples, fits)
        result = score(raw, samples, fits)
        with RAW.open("xb") as fp:
            fp.write(encode(raw))
        with OUT.open("xb") as fp:
            fp.write(encode(result))
    raw = json.loads(RAW.read_bytes())
    check(encode(raw) == RAW.read_bytes(), "canonical input")
    if binary:
        same_vectors(raw, evaluate(binary, samples, fits))
    result = score(raw, samples, fits)
    check(encode(result) == OUT.read_bytes(), "paired result changed")
    print(
        "Aeolia 111934 paired directions",
        result["systems"]["iau2006"]["body_minus_star_residual"],
        "mas. ABSTAIN.",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    run(args.binary, args.capture)
