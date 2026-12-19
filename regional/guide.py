"""Render the regional web and print clock guide from verified public meridians."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from .bounds import HERE, ROOT, clock_enclosure, need

DATA = ROOT / "cadence/meridians.csv"
WEB = ROOT / "docs"
PDF = WEB / "us-east.pdf"
PAGE = WEB / "us-east.html"
CHECK = HERE / "guide.json"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def meridians():
    info = clock_enclosure()
    need(
        info == json.loads((HERE / "window.json").read_bytes())
        and info["outer_utc"] == ["00:43:44", "00:44:30"]
        and info["star_altitude_bounds_deg"] == [15, 27]
        and info["duration_s"] == 315
        and info["status"] == "ABSTAIN",
        "clock review",
    )
    raw = DATA.read_bytes()
    need(
        digest(raw)
        == "35fac3514fc0d35c8e8c1e823d7924b89f24cc09f63e902666d524151291f7a9",
        "meridian table",
    )
    rows = []
    for row in csv.DictReader(io.StringIO(raw.decode())):
        if not (
            row["event"] == "gm21"
            and row["kind"] == "reference"
            and -85 <= float(row["lon_E"]) <= -75
        ):
            continue
        need(
            row["field"] == "ABSTAIN"
            and row["deployment"] == "NONE"
            and row["dark30"] == "withhold",
            "scope",
        )
        t = datetime.fromisoformat(row["geometric_utc"]) + timedelta(milliseconds=500)
        need(t.date().isoformat() == "2026-12-21", "date")
        rows.append(
            (
                -int(row["lon_E"]),
                Decimal(row["lat_N"]),
                t.strftime("%H:%M:%S"),
                int(10 * Decimal(row["star_floor_deg"])) / 10,
            )
        )
    need([r[0] for r in rows] == list(range(85, 74, -1)), "grid")
    return rows


def chart(rows):
    parts = [
        '<svg viewBox="0 0 420 323" role="img" aria-labelledby="refTitle refInfo" xmlns="http://www.w3.org/2000/svg">',
        '<title id="refTitle">Reference crossings, west to east</title>',
        '<desc id="refInfo">Sea level, latitude and longitude grid only. The example track rises from 34.37 degrees north at 85 west to 37.93 north at 75 west.</desc>',
        '<rect x="45" y="22" width="350" height="245" fill="#edf3ed"/>',
        '<g font-size="13" fill="#36525c" text-anchor="middle">',
    ]
    for i in range(11):
        x = 45 + 35 * i
        parts.append(f'<path d="M{x} 22v245" stroke="#c5d4cd"/>')
        if not i % 2:
            parts.append(f'<text x="{x}" y="289">{85 - i}° W</text>')
    for k in range(8):
        y = 22 + k * 35
        parts.append(
            f'<path d="M45 {y}h350" stroke="#c5d4cd"/><text x="19" y="{y + 4}">{40 - k}°</text>'
        )
    parts.append(
        '</g><text x="45" y="14" font-size="13" fill="#36525c">Latitude north</text>'
    )
    points = [
        (45 + 35 * (85 - lon), float(22 + 35 * (40 - lat))) for lon, lat, _, _ in rows
    ]
    path = " ".join(f"{x},{y:.3f}" for x, y in points)
    parts.append(
        f'<polyline points="{path}" fill="none" stroke="#026660" stroke-width="3"/>'
    )
    for x, y in points:
        parts.append(
            f'<circle cx="{x}" cy="{y:.3f}" r="4.6" stroke="white" stroke-width="1.6" fill="#09645e"/>'
        )
    parts.extend(
        [
            '<g fill="#12394a" font-weight="650" font-size="14">',
            f'<text x="56" y="246">{rows[0][2]} UTC</text>',
            f'<text x="383" y="109" text-anchor="end">{rows[-1][2]} UTC</text>',
            '<text x="68" y="57">System reference</text><text x="68" y="76" font-size="13" font-weight="400">Nominal westward motion</text>',
            '<path d="M159 91h-90m9 -5l-9 5 9 5" fill="none" stroke="#09645e" stroke-width="2"/>',
            '<text x="386" y="246" text-anchor="end" fill="#913d17" font-size="13">No sites selected</text></g></svg>',
        ]
    )
    return "\n".join(parts)


def sources():
    rows = meridians()
    values = "\n".join(
        f"<tr><td>{lon}°</td><td>{lat:.2f}°</td><td>{t}</td><td>{alt:.1f}°</td></tr>"
        for lon, lat, t, alt in rows
    )
    html = (
        (HERE / "page.html.in")
        .read_text()
        .replace("%%CHART%%", chart(rows))
        .replace("%%DATA%%", values)
    )
    display = "\n".join(
        rf"\({lon}^\circ\) & \({lat:.2f}^\circ\) & {t} & \({alt:.1f}^\circ\) \\"
        for lon, lat, t, alt in rows[::2]
    )
    tex = (HERE / "sheet.tex.in").read_text().replace("%%ROWS%%", display)
    need(
        html.count("<circle ") == 11
        and html.count("<tr>") == 12
        and "%%" not in html + tex
        and "<script" not in html
        and "<form" not in html,
        "public fields",
    )
    for term in (
        "00:41:30",
        "00:46:45",
        "00:43:44",
        "00:44:30",
        "3378935816413954176",
        "ABSTAIN",
    ):
        need(term in html and term in tex, "missing " + term)
    return html.encode(), tex.encode()


def build(tex, engine, offline):
    base = ROOT / ".work" / "us-clock"
    base.mkdir(exist_ok=True, parents=True)
    out = Path(tempfile.mkdtemp(prefix="typeset-", dir=base))
    print(out, flush=True)
    (out / "guide.tex").write_bytes(tex)
    env = {
        **os.environ,
        "SOURCE_DATE_EPOCH": "1797638400",
        "FORCE_SOURCE_DATE": "1",
        "TZ": "UTC",
    }
    cmd = [engine]
    if engine == "tectonic":
        cmd.append("--keep-logs")
        if offline:
            cmd.append("-C")
    else:
        cmd.extend(["-halt-on-error", "-interaction=nonstopmode"])
    for _ in range(1 if engine == "tectonic" else 2):
        subprocess.run([*cmd, "guide.tex"], cwd=out, env=env, check=True)
    log = (out / "guide.log").read_text(errors="replace")
    need(
        not re.search(r"Overfull|Missing character|undefined references", log),
        "print layout",
    )
    pdf = out / "guide.pdf"
    info = subprocess.check_output(["pdfinfo", pdf], text=True)
    need(re.search(r"(?m)^Pages:\s+1$", info), "expected one sheet")
    text = subprocess.check_output(["pdftotext", "-layout", pdf, "-"], text=True)
    need(
        all(
            k in text
            for k in (
                "00:41:30",
                "00:46:45",
                "3378935816413954176",
                "ABSTAIN",
                "Private log",
                "7:41:30",
                "7:46:45",
            )
        ),
        "print content",
    )
    need(all(r[2] in text for r in meridians()[::2]), "reference times")
    ls = subprocess.check_output(["pdffonts", pdf], text=True).splitlines()[2:]
    need(
        ls
        and all(
            "Type 3" not in line
            and re.search(r"\s+yes\s+(?:no|yes)\s+(?:no|yes)\s+\d+\s+\d+\s*$", line)
            for line in ls
        ),
        "embed fonts",
    )
    return pdf.read_bytes()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=("tectonic", "pdflatex"))
    p.add_argument("--offline", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    html, tex = sources()
    if a.write:
        need(a.engine == "tectonic", "reference engine required for revision")
    doc = build(tex, a.engine, a.offline) if a.engine else None
    if a.write:
        for target in (PAGE, PDF, CHECK, HERE / "guide.tex"):
            need(not target.is_symlink(), "unexpected link")
        PAGE.write_bytes(html)
        PDF.write_bytes(doc)
        (HERE / "guide.tex").write_bytes(tex)
        record = {"html": digest(html), "source": digest(tex), "pdf": digest(doc)}
        CHECK.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    pdf = PDF.read_bytes()
    need(
        json.loads(CHECK.read_bytes())
        == {"html": digest(html), "source": digest(tex), "pdf": digest(pdf)}
        and PAGE.read_bytes() == html
        and (HERE / "guide.tex").read_bytes() == tex,
        "guide mismatch",
    )
    need(a.engine != "tectonic" or doc == pdf, "different print output")
    print(
        "11 public meridians, one US clock sheet, no station or field credit.",
        digest(pdf),
    )


if __name__ == "__main__":
    main()
