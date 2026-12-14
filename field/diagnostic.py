"""Estimate the scale of catalog disagreement. No position correction or clearance."""

import argparse
from datetime import datetime, timezone
from itertools import combinations
import json
import math

from . import catalog as cat
from .catalog import require, number


MAS = math.pi / (180 * 3600 * 1000)
RINGS = (1, 2, 3, 5, 10)
AXES = ("ra", "dec", "pmra", "pmdec")


def julian_year(utc):
    origin = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)
    return 2000 + (datetime.fromisoformat(utc) - origin).total_seconds() / (
        86400 * 365.25
    )


def plane(ra, dec, u=cat.RA, v=cat.DEC):
    """Gnomonic coordinates about a catalog direction in mas, east then north."""
    require(0 <= ra < 360 and -90 <= dec <= 90, "invalid direction")
    a, d, e = map(math.radians, (ra - u, dec, v))
    z = math.sin(d) * math.sin(e) + math.cos(d) * math.cos(e) * math.cos(a)
    require(z > 0.999, "outside search region")
    x = math.cos(d) * math.sin(a)
    y = math.sin(d - e) + math.cos(d) * math.sin(e) * 2 * math.sin(a / 2) ** 2
    return x / (z * MAS), y / (z * MAS)


def separation(a, b):
    """Great-circle distance (arcsec), valid before the local projection cut."""
    for ra, dec in (a, b):
        require(0 <= ra < 360 and -90 <= dec <= 90, "invalid direction")
    x, y = map(math.radians, (a[1], b[1]))
    da = math.radians(math.remainder(a[0] - b[0], 360))
    sd = math.sin(da / 2)
    east = math.cos(x) * math.sin(da)
    north = math.sin(x - y) + 2 * math.cos(x) * math.sin(y) * sd**2
    dot = math.sin(x) * math.sin(y) + math.cos(x) * math.cos(y) * math.cos(da)
    return math.degrees(math.atan2(math.hypot(east, north), dot)) * 3600


def covariance(row):
    """Formal fit correlations only, in the index order in AXES."""
    e = [number(row[k + "_error"]) for k in AXES]
    if any(v is None for v in e):
        return None
    require(min(e) > 0, "invalid uncertainty")
    corr = [[float(i == j) for j in range(4)] for i in range(4)]
    for i, j in combinations(range(4), 2):
        v = number(row[AXES[i] + "_" + AXES[j] + "_corr"])
        if v is None:
            return None
        require(abs(v) <= 1, "invalid correlation")
        corr[i][j] = corr[j][i] = v
    # Require a positive real factorization. Never clip a negative variance.
    lower = [[0.0] * 4 for _ in e]
    for i in range(4):
        for j in range(i + 1):
            r = corr[i][j] - math.fsum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                require(r > 0, "invalid catalog covariance")
                lower[i][j] = math.sqrt(r)
            else:
                lower[i][j] = r / lower[j][j]
    return [[corr[i][j] * v * w for j, w in enumerate(e)] for i, v in enumerate(e)]


def project(row, yr, pa, scale):
    xy = position(row)
    east, north = plane(*xy)
    t = number(row["ref_epoch"])
    mu, nu = number(row["pmra"]), number(row["pmdec"])
    out = {
        "delta_east_mas": None,
        "delta_north_mas": None,
        "cross_scale_km": None,
        "formal_cross_sigma_mas": None,
        "formal_cross_sigma_km": None,
    }
    if None in (t, mu, nu):
        return out
    require(1990 < t < 2040, "wrong reference epoch")
    a, b = math.sin(math.radians(pa)), math.cos(math.radians(pa))
    dt = yr - t
    # The small-angle expansion keeps the local axes fixed across the tiny offset.
    x, y = east + dt * mu, north + dt * nu
    out.update(
        delta_east_mas=round(x, 4),
        delta_north_mas=round(y, 4),
        cross_scale_km=round((a * x + b * y) * scale, 4),
    )
    m = covariance(row)
    if m is None:
        return out
    f = (a, b, a * dt, b * dt)
    sig = math.sqrt(
        math.fsum(m[i][j] * f[i] * f[j] for i in range(4) for j in range(4))
    )
    out.update(
        formal_cross_sigma_mas=round(sig, 5),
        formal_cross_sigma_km=round(sig * scale, 5),
    )
    return out


def position(row):
    ra, dec = number(row["ra"]), number(row["dec"])
    require(None not in (ra, dec), "absent coordinates")
    return ra, dec


def aperture(rows, star):
    center = position(star)
    mag = number(star["phot_g_mean_mag"])
    neighbours = []
    for entry in rows:
        if entry["source_id"] == star["source_id"]:
            continue
        neighbours.append(
            (separation(position(entry), center), number(entry["phot_g_mean_mag"]))
        )
    summary = []
    for radius in RINGS:
        nearby = [m for d, m in neighbours if d <= radius]
        unknown = nearby.count(None)
        ratio = (
            None
            if mag is None or unknown
            else math.fsum(10 ** (0.4 * (mag - m)) for m in nearby)
        )
        summary.append(
            dict(
                arcsec=radius,
                count=len(nearby),
                missing_g=unknown,
                other_over_target=None if ratio is None else round(ratio, 6),
            )
        )
    return summary


def summarize(records, pins):
    v = cat.event()
    year = julian_year(v["ca_utc"])
    km = 149597870.7 * v["distance_au"] * MAS
    result = dict(
        plan=cat.SEAL,
        event=cat.EVENT,
        inputs=pins,
        km_per_mas=round(km, 7),
        seconds_per_mas=round(km / abs(v["speed_kms"]), 7),
        action="ABSTAIN",
        blend_cleared=False,
        path_update=False,
        catalog_layers={},
        multiplicity_records=len(records["nss"]),
    )
    links = {
        r["source_id"]: cat.bit(r["probable_match"])
        for r in records["dr3_neighbourhood"]
    }
    require(
        links and len(links) == len(records["dr3_neighbourhood"]),
        "non-unique association",
    )
    multi = {v["source_id"]: int(v["number_of_pairs"]) for v in records["nss"]}
    require(
        multi.keys() <= links.keys() and all(k >= 0 for k in multi.values()),
        "unexpected relation",
    )
    for layer in ("dr3", "dr4"):
        field = records[layer]
        index = {r["source_id"]: r for r in field}
        require(
            len(field) == len(index)
            and all(
                separation(position(r), (cat.RA, cat.DEC)) <= 180.000001 for r in field
            ),
            "unexpected field",
        )
        reports = []
        for key in [cat.DR3] if layer == "dr3" else sorted(links):
            require(key in index, "missing target association")
            row = index[key]
            report = dict(
                source_digest=cat.digest(key.encode()),
                ruwe_above_two=None
                if number(row["ruwe"]) is None
                else number(row["ruwe"]) > 2,
                multiple_peak_percent_nonzero=None
                if number(row["ipd_frac_multi_peak"]) is None
                else number(row["ipd_frac_multi_peak"]) > 0,
                aperture=aperture(field, row),
                linear_projection=project(row, year, v["pa_deg"], km),
            )
            if layer == "dr3":
                report.update(
                    ruwe_matches_forecast=number(row["ruwe"]) is not None
                    and round(number(row["ruwe"]), 2) == v["ruwe"],
                    listed_nss=number(row["non_single_star"]) not in (None, 0)
                    if number(row["non_single_star"]) is not None
                    else None,
                    duplicate=cat.bit(row["duplicated_source"]),
                )
            else:
                report.update(
                    probable_association=links[key],
                    multiplicity_entry=key in multi,
                    nss_pairs=multi.get(key),
                    has_blend_flag=None
                    if number(row["blended"]) is None
                    else number(row["blended"]) != 0,
                    unreliable_astrometry=cat.bit(row["unreliable_astrometry"]),
                    unreliable_g_photometry=cat.bit(row["unreliable_g_photometry"]),
                )
            reports.append(report)
        result["catalog_layers"][layer] = reports
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = summarize(*cat.load(args.fetch))
    summary = cat.encode(result)
    file = cat.WORK / "summary.json"
    if file.is_file():
        require(summary == file.read_bytes(), "use separate working directories")
    else:
        with file.open("xb") as stream:
            stream.write(summary)
    print("FIELD_SCALES", json.dumps(result, sort_keys=True, separators=(",", ":")))
    print("FIELD_HASH", cat.digest(summary))
    if args.check:
        old = json.loads((cat.HERE / "summary.json").read_bytes())
        # Query response bytes may change due to order. Still bind all canonical rows.
        for obj in (old, result):
            for entry in obj["inputs"].values():
                for raw in ("data", "control"):
                    entry.pop(raw)
        require(
            old == result,
            "different field, source, precision or provider, review before use",
        )
