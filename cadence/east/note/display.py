"""Vector illustration and printed data generated from the verified model rows."""

from fractions import Fraction
from math import pi, sin

from ...field23 import check as prior
from .. import check, check_clock, check_two
from ..map_layer import vector

BANDS = ("nominal", "expanded")
GOALS = ("protrude", "disjoint")
WIDTHS = (0, 600, 780)
COLORS = ("0.015 0.39 0.38", "0.69 0.265 0.082")


def require(ok, label):
    if not ok:
        raise ValueError("study figure " + label)


def floor_value(model, theta, half):
    # For the illustration only. Paper tables come from signed enclosures.
    k = float(Fraction(model["protrude"]["radius_fraction"]))
    a = sum(model["axis_trillionths_km"]) * 0.5e-12
    value = 1.0
    for x in model["period_ms"]:
        p = x / 1000
        alpha = max(0.0, abs(2 * 16817 / p - 1) - theta - 4 * half / p) / 2
        value = min(value, sin(pi * alpha))
    return a * (value - k)


def trace(doc, band):
    q = sum(doc["ray_angle_trillionths_deg"]) / (360 * 10**12)
    data = doc["groups"][band]
    cases = data["models"]
    actual = data["full_family"]["protrude"]

    def value(h):
        return min(floor_value(m, q, h) for m in cases.values())

    for h in WIDTHS:
        lo, hi = actual["windows"][str(h)]["margin_mm"]
        require(lo <= 1e6 * value(h) <= hi, "sampled sag")
    h = actual["last_integer_s"]
    require(value(h) > 0 > value(h + 1), "verified edge")
    points = [(t, value(t)) for t in range(0, 1501, 5)]
    require(all(-10 < y < 15 for _, y in points), "figure range")
    return points


def plot(doc):
    # This PDF contains paths only. All text is set by the LaTeX engine.
    def x(t):
        return 30 + 0.22 * t

    def y(km):
        return 72 + 5 * km

    cmds = ["0.79 0.84 0.845 RG 0.45 w"]
    for h in range(0, 1501, 300):
        cmds.append(f"{x(h):g} 22 m {x(h):g} 147 l S")
    for k in range(-10, 16, 5):
        cmds.append(f"30 {y(k):g} m 360 {y(k):g} l S")
    cmds.append("0.145 0.216 0.25 RG 0.85 w 30 72 m 360 72 l S")
    for j, band in enumerate(BANDS):
        pts = trace(doc, band)
        cmds.extend([f"{COLORS[j]} RG 1.7 w 1 J 1 j", "[5 3.5] 0 d" if j else "[] 0 d"])
        for i, (t, v) in enumerate(pts):
            cmds.append(f"{x(t):.2f} {y(v):.3f} " + ("l" if i else "m"))
        cmds.append("S")
        h = doc["groups"][band]["full_family"]["protrude"]["last_integer_s"]
        cmds.append(f"[] 0 d {COLORS[j]} rg {x(h) - 2.5:.2f} 69.5 5 5 re f")
    return vector(388, 168, cmds)


def print_table(macro, rows):
    require(all(row for row in rows), "empty row")
    return "\n".join(
        [
            "\\newcommand{\\" + macro + "}{",
            *(" & ".join(map(str, row)) + r" \\" for row in rows),
            "}",
            "",
        ]
    )


def signed(pair):
    # The entire enclosure must round to the same printed digit.
    labels = [f"{n / 1e6:+.3f}" for n in pair]
    require(labels[0] == labels[1], "rounding")
    return "$" + labels[0] + "$"


def tables(doc):
    n = check_two.verify(doc)
    require(n == 300, "orbit count")
    early = prior.validate()
    late = check.validate()
    require(late["event"] == 111934 and early["event"] == 111927, "clock labels")
    clock = check_clock.run()
    require(
        clock["early_us"] == (-17205322, -17205321)
        and clock["late_us"] == (50347214, 50347215),
        "site time",
    )

    def family(band):
        return doc["groups"][band]["full_family"]

    margins = []
    for label, band in zip(("Fixed", "Expanded"), BANDS, strict=True):
        for h in WIDTHS:
            margins.append(
                [
                    label,
                    h,
                    *(
                        signed(family(band)[key]["windows"][str(h)]["margin_mm"])
                        for key in GOALS
                    ),
                ]
            )
    tags = [
        ("G1 small", "GM1.1"),
        ("G1 large", "GM1.2"),
        ("G2 small", "GM2.1"),
        ("G2 large", "GM2.2"),
        ("D1 short", "DR4.1.primary.1"),
        ("D1 long", "DR4.1.primary.2"),
        ("D2 short", "DR4.2.primary.1"),
        ("D2 long", "DR4.2.primary.2"),
    ]
    limits = []
    for title, label in tags:
        columns = []
        for b in BANDS:
            data = doc["groups"][b]["models"]
            alias = (
                label.replace("primary", "area_equivalent")
                if label.startswith("DR4")
                else label.replace("GM1", "GM3").replace("GM2", "GM4")
            )
            for key in GOALS:
                row = data[label][key]
                require(
                    row["zero_us"] == data[alias][key]["zero_us"], "copied threshold"
                )
                val = row["last_integer_s"]
                columns.append("---" if val is None else f"{val:,}")
        limits.append([title, *columns])
    require(
        [family(k)["protrude"]["last_integer_s"] for k in BANDS] == [1221, 442]
        and all(family(k)["disjoint"]["last_integer_s"] is None for k in BANDS),
        "common range",
    )
    checks = []
    for date, body, T, prob in (
        (
            "23 Dec",
            early,
            "330.8",
            early["tilt_checks"]["whole_branch_recording_padded"],
        ),
        ("30 Dec", late, "331.0", late["whole_branch_recording_padded"]),
    ):
        require(
            body["station_minimum"] is None and body["null_action"] == "ABSTAIN",
            "decision",
        )
        checks.append(
            [
                date,
                T,
                *(
                    f"{x / 1e7:.7f}"
                    for x in (
                        body["witness_72_km_ppb"]["recording_padded"][0],
                        body["largest_orbit_ppb"]["recording_padded"][0],
                        prob["uniform_lower_ppb"],
                    )
                ),
            ]
        )
    return (
        print_table("WholeFamily", margins)
        + print_table("ClassLimits", limits)
        + print_table("OneStar", checks)
    ).encode("ascii")
