"""Second Shadow. Exact continuous interval optimization and a site-independent veto."""

import csv
import json
import math
from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta
from fractions import Fraction
from functools import lru_cache
from itertools import combinations

from geometry import base, event, generate, local

# km. An integer station covers the two adjacent open unit cells plus endpoints.
modes = ((-91, -85), (65, 73))
grid = sorted({*range(-92, -82), *range(64, 75), *range(-91, 70, 20)})
cells = [(j, x) for j, (a, b) in enumerate(modes) for x in range(a - 1, b + 1)]
masks = {
    y: sum(1 << i for i, (_, x) in enumerate(cells) if x <= y <= x + 1) for y in grid
}
full = (1 << len(cells)) - 1


def hidden(R, d, a, p):
    # Treat the reported decimal values as inputs. All omitted terms in
    # asin(x) are nonnegative. Avoid platform libm variation at the last bit.
    radius, diameter, axis, period = (Fraction(str(v)) for v in (R, d, a, p))
    x = max(0, (radius - diameter / 2) / axis)
    if x > Fraction(1, 4) or min(axis, period, diameter, radius) <= 0:
        raise ValueError("outside the frozen phase calculation domain")
    arc = sum(
        Fraction(math.comb(2 * k, k), 4**k * (2 * k + 1)) * x ** (2 * k + 1)
        for k in range(14)
    )
    f = 2 * arc / Fraction("3.141592653589793239") - 2 / (3 * period)
    lower = max(0, math.floor(f * 10**14)) / 10**14
    return dict(
        R=R,
        d=d,
        a=a,
        h=p,
        uniform_lower=lower if lower else 0,
        worst_lower=int(lower > 0),
    )


def veto():
    rows = {}
    for w in event["windows"]:
        for j in (4, 8):
            rows[f"GM{w[0]}.{j // 4}"] = hidden(
                event["primary_km"] / 2, w[j + 2], w[j], w[1]
            )
    g = json.loads((base / "gaia/scales.json").read_text())
    spec = json.loads((base / "dr4-protocol.json").read_text())
    for s in g["conditional_scales"]:
        for i, period in enumerate(spec["periods_h"]):
            key = f"DR4.{s['branch']}.{s['radius_convention']}.{i + 1}"
            j = int(s["branch"]) - 1
            k = spec["ratios"][j]
            R = spec["primary_radius_km"]
            if s["radius_convention"] == "area_equivalent":
                R /= math.hypot(1, k)
            rows[key] = hidden(
                R,
                2 * k * R,
                R * spec["relative_radii"][j],
                period,
            )
    return rows


@lru_cache(None)
def mass(mask):
    # 2x trapezoid area, common path U[-1,1] convolved with each uniform mode.
    w = [0, 0]
    for i, (j, x) in enumerate(cells):
        if mask >> i & 1:
            a, b = modes[j]
            w[j] += 1 if x in (a - 1, b) else 3 if x in (a, b - 1) else 4
    return tuple(w[j] / (4 * (b - a)) for j, (a, b) in enumerate(modes))


def score(ys):
    one = two = 0
    for y in ys:
        two |= one & masks[y]
        one |= masks[y]
    return one, mass(one), sum(mass(two)) / 2


def arrays(n):
    G = set(grid)
    for a, b in combinations(grid, 2):
        step = b - a
        u = tuple(range(a, a + n * step, step))
        if G.issuperset(u):
            yield "uniform", u
        # Equal subteams on common pitch, with a half-step phase shift.
        if step % 2:
            continue
        left = tuple(a + i * step for i in range(n // 2))
        if not G.issuperset(left):
            continue
        for c in grid:
            if (c - a) % step != step // 2:
                continue
            both = left + tuple(c + i * step for i in range(n - n // 2))
            if G.issuperset(both):
                yield "stagger", tuple(sorted(both))


def optimize(n):
    best = {}

    def try_layout(name, u):
        mask, m, two = score(u)
        mean = sum(m) / 2
        k = (
            (min(m), mean, two)
            if name in ("minimax", "uniform")
            else (mean, two, min(m))
        )
        if name not in best or k > best[name][0]:
            best[name] = (
                k,
                dict(
                    km=u,
                    mean_hit=mean,
                    two_hit=two,
                    mean_miss_by_mode=[1 - x for x in m],
                    worst_P0_bound=0.04 if mask == full else 1,
                ),
            )

    # Null-coverage locations never improve either unconstrained objective.
    for u in combinations([y for y in grid if masks[y]], n):
        try_layout("minimax", u)
        try_layout("detection_first", u)
    for name, u in arrays(n):
        if name == "uniform":
            try_layout("uniform", u)
            try_layout("uniform_mean", u)
        try_layout("Arrokoth_adaptation", u)
    return {k: r for k, (_, r) in best.items()}


def minimum(available):
    # First uncovered coordinate forces an interval. Farthest-reaching wins by exchange.
    layout = []
    for _, x in cells:
        if any(x <= y <= x + 1 for y in layout):
            continue
        options = [y for y in available if x <= y <= x + 1]
        if not options:
            return None
        layout.append(max(options))
    return layout


def uncovered(centers, r):
    gaps = []
    for a, b in modes:
        cursor = a - 1
        for c in sorted(centers):
            if c - r > cursor:
                gaps.append([cursor, min(b + 1, c - r)])
            cursor = max(cursor, c + r)
            if cursor >= b + 1:
                break
        if cursor < b + 1:
            gaps.append([cursor, b + 1])
    return gaps


NUMBERS = (
    "lat",
    "lon",
    "height_m",
    "start_s_CA",
    "end_s_CA",
    "max_frame_s",
    "max_clock_s",
    "snr",
)
ATTESTATIONS = ("continuous", "injection_audited", "blend_cleared", "clock_audited")
FIELDS = ["ID", "outcome", *NUMBERS, *ATTESTATIONS]
LOSSES = {"lost", "cloud", "missing"}


class ReturnError(ValueError):
    """A correction prompt safe to print without echoing submitted data."""


def recording_offsets():
    """Use the frozen UTC boundaries, including the geocenter's fractional second."""
    doc = json.loads((base / "forecast.json").read_bytes())
    closest = datetime.fromisoformat(doc["event_utc"])
    start, end = [datetime.fromisoformat(v) for v in doc["record_utc"]]
    if closest != datetime.fromisoformat(event["ca_utc"]) or end - start != timedelta(
        seconds=241
    ):
        raise ValueError("Inconsistent prediction times")
    return tuple(
        Decimal((v - closest) // timedelta(microseconds=1)) / 10**6
        for v in (start, end)
    )


START, END = recording_offsets()


def return_cli(parser, fn, *args):
    """Supply the same private error handling to both aggregate entry points."""
    try:
        return fn(*args)
    except ReturnError as exc:
        parser.error(str(exc))
    except (UnicodeError, csv.Error):
        parser.error(
            "Invalid CSV. Use UTF-8 and check the header, quoting and field lengths."
        )
    except OSError:
        parser.error("Cannot read reports. Check the local path and file permissions.")


def _number(row, key, line):
    token = row[key]
    # Decimal removes underscores anywhere, even in malformed cells like 1__0.
    if "_" in token:
        raise ReturnError(f"Enter a number without underscores in {key} on line {line}.")
    try:
        value = Decimal(token)
    except InvalidOperation:
        value = Decimal("NaN")
    if not value.is_finite() or not math.isfinite(float(value)):
        raise ReturnError(f"Enter a finite number in {key} on line {line}.")
    return value


def _review(row, offset, line):
    """Classify an attestation, without interpreting any video or signal."""
    outcome = row["outcome"]
    detail = {"id": row["ID"], "offset_km": offset, "outcome": outcome}
    if outcome in LOSSES:
        return dict(detail, status="discarded", reasons=[outcome])
    if outcome != "null" or row["blend_cleared"] != "yes":
        reason = outcome if outcome != "null" else "unresolved blend"
        return dict(detail, status="veto", reasons=[reason])

    # Compare written decimal cutoffs before converting coordinates to the
    # existing floating-point projection. Do not round a shortfall into a pass.
    lat, lon, h, t0, t1, frame, clock, snr = (
        _number(row, key, line) for key in NUMBERS
    )
    reasons = [key + " unconfirmed" for key in ATTESTATIONS if row[key] != "yes"]
    if t0 > START:
        reasons.append(f"start later than {START} s")
    if t1 < END:
        reasons.append(f"end earlier than +{END} s")
    if not 0 < frame <= Decimal("0.025"):
        reasons.append("frame interval outside (0, 0.025] s")
    if not 0 <= clock <= Decimal("0.005"):
        reasons.append("clock error outside [0, 0.005] s")
    if snr < 10:
        reasons.append("S/N below 10")
    if not (
        47 < lat < 53 and Decimal("7.95") <= lon <= Decimal("8.3") and -50 < h < 1500
    ):
        reasons.append("outside projection region")
    else:
        t, z, _ = local(float(lat), float(lon), float(h))
        if abs(z - offset) > 0.05:
            reasons.append("cross-track offset exceeds 50 m")
        if abs(t) >= 35:
            reasons.append("local crossing outside ±35 s")
        detail["projected_km"] = z
    return dict(detail, status="discarded" if reasons else "credited", reasons=reasons)


def replay(path, *, frame_gate=None):
    """An optional independent timing gate may discard a null, never promote one."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        return review_stream(f, frame_gate=frame_gate)


def review_stream(f, *, frame_gate=None):
    """Check the exact report bytes read by either the ordinary or the blinded reader."""
    with (base / "sites.csv").open() as stream:
        offsets = {r["ID"]: int(r["offset_km"]) for r in csv.DictReader(stream)}
    reports = {}
    rows = csv.DictReader(f, strict=True)
    if rows.fieldnames != FIELDS:
        raise ReturnError("Expected exactly the coverage.csv header in order.")
    for row in rows:
        line = rows.line_num
        if (
            None in row
            or not row["outcome"]
            or (row["outcome"] == "null" and None in row.values())
        ):
            raise ReturnError(f"Check column count and outcome on line {line}.")
        if row["outcome"] not in LOSSES | {"null", "candidate", "ambiguous"}:
            raise ReturnError(f"Unknown outcome on line {line}.")
        name = row["ID"]
        if name not in offsets or name in reports:
            raise ReturnError(f"Unknown or repeated ID on line {line}.")
        report = _review(row, offsets[name], line)
        if frame_gate is not None and report["status"] == "credited":
            if not frame_gate(
                name,
                _number(row, "max_frame_s", line),
                _number(row, "max_clock_s", line),
            ):
                report.update(
                    status="discarded", reasons=["independent frame check"]
                )
        reports[name] = report
    # Sort the whole decision, keeping each projection attached to its ID.
    decisions = sorted(reports.values(), key=lambda r: (r["offset_km"], r["id"]))
    usable = [r for r in decisions if r["status"] == "credited"]
    vetoes = [r["id"] for r in decisions if r["status"] == "veto"]
    actual = [r["projected_km"] for r in usable]
    # Match the independently computed depth in comparison/selective.py.
    # The projection itself remains an approximate local model.
    exact_gaps = uncovered([Fraction(str(x)) for x in actual], Fraction(19, 20))
    gaps = [[float(l), float(r)] for l, r in exact_gaps]
    return dict(
        action="REFER FOR INDEPENDENT REDUCTION" if vetoes else "ABSTAIN",
        usable_offsets=[r["offset_km"] for r in usable],
        projected_km=actual,
        station_checks=decisions,
        vetoes=vetoes,
        conditional_uncovered=gaps,
        conditional_bound=0.04 if not gaps and not vetoes else 1,
        field="ABSTAIN",
        reason="geometric veto survives all site reports",
    )


def run():
    generate(grid)
    plan = minimum(grid)
    out = dict(
        field="ABSTAIN",
        threshold=0.05,
        edge_on_bounds=veto(),
        density_check=hidden(19.7, 4.30, 72, 14.27),
        hypothetical=dict(
            grid=grid,
            layout=plan,
            lower_by_length=len(cells) / 2,
            budgets={str(n): optimize(n) for n in (6, len(plan))},
        ),
    )
    (base / "certificate.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "reports",
        nargs="?",
        help="Local coverage CSV. Omit to regenerate the simulation.",
    )
    parser.add_argument(
        "--private-detail",
        action="store_true",
        help="include local station checks, IDs, projections and gap endpoints. Keep this output private",
    )
    args = parser.parse_args()
    if args.private_detail and not args.reports:
        parser.error("--private-detail requires a local coverage CSV.")
    if not args.reports:
        print(json.dumps(run(), indent=2))
    else:
        result = return_cli(parser, replay, args.reports)
        if not args.private_detail:
            result = {
                k: result[k] for k in ("action", "field", "conditional_bound", "reason")
            } | {
                "usable_count": len(result["usable_offsets"]),
                "veto_count": len(result["vetoes"]),
                "gap_count": len(result["conditional_uncovered"]),
            }
        print(json.dumps(result, indent=2))
