"""Read the immutable PDS4 bundle. All geometry is retrospective development only."""

import csv
import datetime as dt
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from math import atan2, cos, degrees, hypot, radians, sin, sqrt
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parent / "data"
R = 6378.137  # WGS84 equatorial radius, km


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(z, table_name):
    stem = "smallbodiesoccultations_V4_0/data/" + table_name + "_2024Mar."
    root = ET.fromstring(z.read(stem + "xml"))
    fields = [x.findtext("{*}name") for x in root.findall(".//{*}Field_Delimited")]
    rows = z.read(stem + "psv").decode("utf-8").splitlines()
    if rows.pop(0).split("|") != fields or len(rows) != int(
        root.findtext(".//{*}records")
    ):
        raise ValueError("record count")
    return [dict(zip(fields, row.split("|"), strict=True)) for row in rows]


def xy(event, row, edge, linus):
    """Projected station minus cubic path offset in km, east and north."""

    def dms(prefix):
        return radians(
            sum(
                float(row["OBS_" + prefix + "_" + k]) / v
                for k, v in zip(["DEG", "MIN", "SEC"], [1, 60, 3600])
            )
        )

    lon, lat = dms("LONGITUDE"), dms("LATITUDE")  # Japan only, both positive
    altitude = float(row["OBS_ALTITUDE"]) / 1000
    e2 = 0.00669437999014
    n = R / sqrt(1 - e2 * sin(lat) ** 2)
    rho = (n + altitude) * cos(lat)
    z = (n * (1 - e2) + altitude) * sin(lat)
    sec = sum(
        float(row[edge + "_" + k]) * v
        for k, v in zip(["HR", "MIN", "SEC"], [3600, 60, 1])
    )
    days = (
        (dt.date.fromisoformat(event["OBS_DATE"]) - dt.date(2000, 1, 1)).days
        - 0.5
        + sec / 86400
    )
    ha = (
        radians(
            280.46061837 + 360.98564736629 * days - 15 * float(event["STAR_RA_APPT"])
        )
        + lon
    )
    dec = radians(float(event["STAR_DEC_APPT"]))
    station = rho * sin(ha), z * cos(dec) - rho * cos(ha) * sin(dec)
    delay = (rho * cos(ha) * cos(dec) + z * sin(dec)) / 299792.458
    hours = (sec + delay) / 3600 - float(event["TIME_ZERO"])

    def motion(axis, sat):
        coeff = "AST_" + axis + "_MOTION"
        km = R * sum(
            float(event[coeff + suffix]) * hours**j
            for j, suffix in enumerate(["", "_2ND", "_3RD"], 1)
        )
        if linus:
            km += (
                float(event["SAT_D" + sat + "_1"])
                * hours
                * R
                / (1000 * float(event["AST_PARALLAX"]))
            )
        return km

    return sec, station[0] - motion("EAST", "RA"), station[1] - motion("NORTH", "DEC")


def solve(matrix):
    for i in range(len(matrix)):
        p = max(range(i, len(matrix)), key=lambda j: abs(matrix[j][i]))
        matrix[i], matrix[p] = matrix[p], matrix[i]
        matrix[i] = [a / matrix[i][i] for a in matrix[i]]
        for j in range(len(matrix)):
            if i != j:
                matrix[j] = [a - matrix[j][i] * b for a, b in zip(matrix[j], matrix[i])]
    return [row[-1] for row in matrix]


def fit(samples, circle):
    """Algebraic least squares on recentered contacts. No catalog size prior."""
    x0, y0 = [mean(p[i] for p in samples) for i in (0, 1)]
    equations = []
    for x, y, w in samples:
        x, y = x - x0, y - y0
        basis = (
            [x, y, 1, -x * x - y * y] if circle else [x * x, 2 * x * y, y * y, x, y, 1]
        )
        equations.append([sqrt(w) * b for b in basis])
    beta = solve(
        [
            [sum(r[i] * r[j] for r in equations) for j in range(len(equations[0]))]
            for i in range(len(equations[0]) - 1)
        ]
    )
    if circle:
        a, b, c, d, e, f = 1, 0, 1, *beta
    else:
        a, b, c, d, e, f = *beta, -1
    u, v = solve([[2 * a, 2 * b, -d], [2 * b, 2 * c, -e]])
    k = -f - (u * d + v * e) / 2
    l1, l2 = sorted(((a + c + s * hypot(a - c, 2 * b)) / (2 * k) for s in (-1, 1)))
    residual = [
        abs(
            sqrt(
                (
                    a * (x - x0 - u) ** 2
                    + 2 * b * (x - x0 - u) * (y - y0 - v)
                    + c * (y - y0 - v) ** 2
                )
                / k
            )
            - 1
        )
        for x, y, w in samples
    ]
    return dict(
        east=x0 + u,
        north=y0 + v,
        major_km=2 / sqrt(l1),
        minor_km=2 / sqrt(l2),
        major_pa_deg=None
        if circle
        else (-degrees(atan2(2 * b / k, (a - c) / k)) / 2) % 180,
        mean_abs_fractional_radial_error=mean(residual),
    )


def development(e, rows):
    contacts = []
    for r in rows:
        codes = r["D_EVENTCODE"] + r["R_EVENTCODE"]
        if codes not in ("DR", "GB") or any(
            r[k + "_PLOTCODE"] or r[k + "_WEIGHT"] == "0" for k in "DR"
        ):
            continue
        for edge in "DR":
            sec, x, y = xy(e, r, edge, codes == "GB")
            contacts.append(
                dict(
                    body=codes,
                    obs_num=r["OBS_NUM"],
                    method=r["OBS_METHOD"],
                    edge=edge,
                    utc_s_from_midnight=sec,
                    east_km=x,
                    north_km=y,
                )
            )
    with (DATA / "archive_contacts.csv").open("w", newline="") as f:
        # Release only translated, rounded points. Omit clocks, report numbers
        # and station coordinates. The shift drops out of the separation.
        x0, y0 = (mean(p[k] for p in contacts) for k in ("east_km", "north_km"))
        writer = csv.DictWriter(f, fieldnames=["body", "video", "edge", "x_km", "y_km"])
        writer.writeheader()
        for p in contacts:
            writer.writerow(
                dict(
                    body=p["body"],
                    edge=p["edge"],
                    video=int(p["method"] == "a"),
                    x_km=round(p["east_km"] - x0, 3),
                    y_km=round(p["north_km"] - y0, 3),
                )
            )
    fits = {}
    for video_weight in [5, 1]:

        def body(codes, video_weight=video_weight):
            return fit(
                [
                    (
                        p["east_km"],
                        p["north_km"],
                        video_weight if p["method"] == "a" else 1,
                    )
                    for p in contacts
                    if p["body"] == codes
                ],
                codes == "GB",
            )

        main, sat = body("DR"), body("GB")
        dx, dy = sat["east"] - main["east"], sat["north"] - main["north"]
        fits[str(video_weight)] = dict(
            primary=main,
            linus=sat,
            separation_mas=hypot(dx, dy) * float(e["AST_PARALLAX"]) * 1000 / R,
            pa_deg=degrees(atan2(dx, dy)) % 360,
        )
    plot(contacts, fits["5"])
    return fits


def plot(contacts, fit5):
    """Independent panel scales, north up and east to the right."""
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="510" viewBox="0 0 880 510">',
        '<rect width="880" height="510" fill="#faf9f6"/>',
        '<g font-family="Helvetica, sans-serif" fill="#182e41" font-size="16">',
        '<text x="28" y="34" font-size="22">7 November 2006   /   Recorded chords in the shadow plane</text>',
        '<text x="28" y="60">North up · East right · Separate centres and scales · PDS v4 event 996</text>',
    ]
    for x0, scale, body, code, bar in [
        (225, 1.7, "primary", "DR", 50),
        (655, 9, "linus", "GB", 10),
    ]:
        m = fit5[body]
        pa = m["major_pa_deg"] or 0
        a, b = m["major_km"] * scale / 2, m["minor_km"] * scale / 2
        elements.append(
            f'<ellipse cx="{x0}" cy="260" rx="{b:.3f}" ry="{a:.3f}" transform="rotate({pa:.3f} {x0} 260)" fill="#dfebec" stroke="#183448" stroke-width="2"/>'
        )
        for d, r in zip(contacts[::2], contacts[1::2]):
            if d["body"] != code:
                continue
            colour = "#01636e" if d["method"] == "a" else "#a04913"
            p, q = [
                (
                    x0 + scale * (x["east_km"] - m["east"]),
                    260 - scale * (x["north_km"] - m["north"]),
                )
                for x in (d, r)
            ]
            elements.append(
                f'<path d="M {p[0]:.2f} {p[1]:.2f} L {q[0]:.2f} {q[1]:.2f}" stroke="{colour}" stroke-width="1.8"/>'
            )
            for x, y in (p, q):
                elements.append(
                    f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{colour}"><title>Recorded {body} contact</title></circle>'
                )
        name = "Kalliope" if body == "primary" else "Linus"
        elements.append(
            f'<text x="{x0 - 155}" y="452" font-weight="bold">{name}</text><path d="M{x0 - 10} 447 h{scale * bar}" stroke="#182e41" stroke-width="3"/><text x="{x0 + 90}" y="452">{bar} km</text>'
        )
    elements.append(
        '<text x="70" y="491" fill="#01636e">● Video</text><text x="185" y="491" fill="#a04913">● Visual</text><text x="330" y="491">Outline · weighted fit to complete pairs only</text></g></svg>'
    )
    (DATA / "archive.svg").write_text("\n".join(elements) + "\n")


def audit(rows):
    counts = Counter()
    for r in rows:
        code = r["D_EVENTCODE"] + "/" + r["R_EVENTCODE"]
        counts["rows"] += 1
        counts["codes_" + code] += 1
        if code == "M/M":
            counts["M/M_identical_time_strings"] += int(
                all(r["D_" + a] == r["R_" + a] for a in ("HR", "MIN", "SEC"))
            )
        if r["OBS_NAME1"].upper() == "PREDICTION" or code in ("P/P", "e/f"):
            continue
        counts["other_rows"] += 1
        for a in ["SN", "OBS_TIMESRC", "TRANSPARENCY", "FREE_TEXT"]:
            counts[a + "_filled"] += bool(r[a].strip())
        counts["both_uncert_filled"] += bool(r["D_UNCERT"] and r["R_UNCERT"])
    return counts


def main():
    meta = dict(
        bundle=digest(DATA / "pds.zip"), protocol=digest(DATA / "archive_protocol.txt")
    )
    if (
        meta["protocol"]
        != "c4c7b6313241209c4668ce8a4a99b84272cc35aeb68ce623abf306fc59960d27"
    ):
        raise ValueError("archival split changed")
    if (
        meta["bundle"]
        != "751e562971b7f4ba5dd90880c305eef5737c7c173bfad7d66d56d0c50bbfc169"
    ):
        raise ValueError("review new bundle first")
    with zipfile.ZipFile(DATA / "pds.zip") as z:
        events, rows = table(z, "Asteroid"), table(z, "AsteroidTimes")
    by_event = defaultdict(list)
    for r in rows:
        by_event[r["SEQ_NUM"]].append(r)
    key = "996"
    dev = next(e for e in events if e["SEQ_NUM"] == key)
    if (dev["OBS_DATE"], dev["AST_DESIG"]) != ("2006-11-07", "22"):
        raise ValueError("wrong event")
    meta["development"] = development(dev, by_event[key])
    meta["development_rows"] = audit(by_event[key])
    # Check the first necessary condition before evaluating any labels.
    fields = list(rows[0])
    recording_fields = {"RECORD_START_UTC", "RECORD_END_UTC", "GOOD_INTERVALS"}
    if recording_fields.intersection(fields):
        raise ValueError("schema changed, review windows")
    meta["fields"] = fields
    held = [e["SEQ_NUM"] for e in events if e["OBS_DATE"] >= "2023-01-01"]
    result = {k: "ABSTAIN_NO_STRUCTURED_WINDOW" for k in held}
    positive = [
        k
        for k in held
        if any(
            r["D_EVENTCODE"] in {"G", "g"} or r["R_EVENTCODE"] in {"B", "b"}
            for r in by_event[k]
        )
    ]
    meta["holdout"] = dict(
        events=len(held),
        satellite_flag=positive,
        decisions=Counter(result.values()),
        flagged_exclusions=sum(result[k] == "REJECT" for k in positive),
        rows=audit(r for k in held for r in by_event[k]),
    )
    meta["all_rows"] = audit(rows)
    meta["events"] = len(events)
    meta["unlinked"] = sorted(set(by_event) - {e["SEQ_NUM"] for e in events})
    out = json.dumps(meta, indent=2, sort_keys=True)
    (DATA / "archive.json").write_text(out + "\n")
    print(out)


if __name__ == "__main__":
    main()
