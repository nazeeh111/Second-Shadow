"""Assemble the two-page handout using only the frozen public simulation."""

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .catalog import HERE, digest, encode, event, require

ROOT = HERE.parent
TARGET = ROOT / "docs" / "field-sheet.pdf"
RECEIPT = HERE / "handout.json"
TEMPLATE = HERE / "handout.tex.in"
TABLE = "3260bac62b907c78b4bbbb2127da01a47373bb81704e7e265984d6fea4a1f943"
CERT = "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81"


def chart(rows, lo, hi, name):
    def y(lat):
        return 7 + 104 * (lat - lo) / (hi - lo)

    v = [r"\begin{picture}(231,145)", rf"\put(0,132){{\textbf{{{name}}}}}"]
    for x, text in [(88, "A"), (195, "B")]:
        v.append(rf"\put({x},117){{\marker{{{text}}}}}")
        v.append(rf"\put({x},6){{\color{{line}}\rule{{0.35pt}}{{106pt}}}}")
    for i in range(5):
        lat = lo + (hi - lo) * i / 4
        pos = y(lat)
        v.append(rf"\put(19,{pos - 2:.3f}){{\marker{{\({lat:.2f}^\circ\)}}}}")
        v.append(rf"\put(42,{pos:.3f}){{\color{{line}}\rule{{49pt}}{{0.35pt}}}}")
        v.append(rf"\put(192,{pos:.3f}){{\color{{line}}\rule{{35pt}}{{0.35pt}}}}")
    for value, a, b in rows:
        if not lo < float(a["lat_N"]) < hi:
            continue
        left, right = y(float(a["lat_N"])), y(float(b["lat_N"]))
        require(5 < right < 113, "alternate outside map")
        v.extend(
            [
                rf"\put(88,{left:.3f}){{\color{{sea}}\makebox(0,0){{\large$\bullet$}}}}",
                rf"\put(105,{left - 2.5:.3f}){{\marker{{\({value:+d}\)}}}}",
                rf"\put(192,{right - 3:.3f}){{\color{{alert}}\rule{{6pt}}{{6pt}}}}",
                rf"\put(178,{right - 2.5:.3f}){{\marker{{\({value:+d}\)}}}}",
            ]
        )
    v.append(r"\end{picture}")
    return "\n".join(v)


def table():
    event()
    data = (ROOT / "sites.csv").read_bytes()
    cert = (ROOT / "certificate.json").read_bytes()
    require(
        digest(data) == TABLE and digest(cert) == CERT, "different public rehearsal"
    )
    plan = json.loads(cert)
    layout = plan["hypothetical"]["layout"]
    require(plan["field"] == "ABSTAIN" and len(layout) == 9, "wrong decision")
    sites = {d["ID"]: d for d in csv.DictReader(io.StringIO(data.decode("ascii")))}
    require(all(v["status"] == "SIMULATED" for v in sites.values()), "only simulation")
    return [(i, *[sites[f"{x}{i:+d}"] for x in ("A", "B")]) for i in reversed(layout)]


def source():
    rows = table()
    charts = (
        chart(rows, 50.70, 50.82, "North")
        + r"\hfill"
        + chart(rows, 49.09, 49.21, "South")
    )
    lines = []
    for n, a, b in rows:
        if n == -85:
            lines.append(r"\addlinespace[3pt]")
        entries = [rf"\({n:+d}\)"]
        for r in [a, b]:
            lat, lon = r["lat_N"], r["lon_E"]
            url = rf"https://www.openstreetmap.org/?mlat={lat}\&mlon={lon}\#map=15/{lat}/{lon}"
            entries.extend(
                [
                    rf"\href{{{url}}}{{\color{{sea}}\({float(lat):.5f}^\circ\)}}",
                    r["nominal_UTC"],
                ]
            )
        lines.append(" & ".join(entries) + r"\\")
    tex = (
        TEMPLATE.read_text()
        .replace("%%ROWS%%", "\n".join(lines))
        .replace("%%CHARTS%%", charts)
    )
    require(
        tex.count("openstreetmap.org/") == 18 and tex.count(r"\bullet") == 9, "grid"
    )
    return tex.encode()


def build(src, offline):
    work = ROOT / ".work" / "field-sheet"
    work.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=work))
    print("TeX work directory", base, flush=True)
    (base / "sheet.tex").write_bytes(src)
    if shutil.which("tectonic"):
        cmd = ["tectonic", "--keep-logs"]
        if path := os.environ.get("SECOND_SHADOW_TEX_BUNDLE"):
            cmd.extend(["--bundle", str(Path(path).resolve())])
        if offline:
            cmd.append("-C")
        subprocess.run([*cmd, "sheet.tex"], cwd=base, check=True)
    else:
        subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "sheet.tex"],
            cwd=base,
            check=True,
        )
    info = subprocess.check_output(["pdfinfo", "sheet.pdf"], cwd=base, text=True)
    require(re.search(r"(?m)^Pages:\s+2\s*$", info), "expected two pages")
    log = (base / "sheet.log").read_text(errors="replace")
    require(
        not re.search(r"Overfull|Missing character|undefined references", log),
        "check typesetting",
    )
    text = subprocess.check_output(
        ["pdftotext", "-layout", "sheet.pdf", "-"], cwd=base, text=True
    )
    a, b, _ = text.split("\f")
    links = subprocess.check_output(
        ["pdfinfo", "-url", "sheet.pdf"], cwd=base, text=True
    )
    got = [
        line.split()[-1]
        for line in links.splitlines()
        if "www.openstreetmap.org/" in line
    ]
    correct = []
    for _, v, w in table():
        for r in (v, w):
            lat, lon = r["lat_N"], r["lon_E"]
            correct.append(
                f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=15/{lat}/{lon}"
            )
            require(
                f"{float(r['lat_N']):.5f}" in a and r["nominal_UTC"] in a,
                "missing map entry",
            )
    require(len(got) == 18 and sorted(got) == sorted(correct), "incorrect map links")
    for sheet in (a, b):
        require(
            all(k in sheet for k in ("00:36:00", "00:40:01", "UTC", "2026")),
            "missing instructions",
        )
    pdf = (base / "sheet.pdf").read_bytes()
    TARGET.write_bytes(pdf)
    RECEIPT.write_bytes(
        encode({"source_sha256": digest(src), "pdf_sha256": digest(pdf)})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    content = source()
    if args.write:
        build(content, args.offline)
    require(
        json.loads(RECEIPT.read_bytes())
        == {
            "source_sha256": digest(content),
            "pdf_sha256": digest(TARGET.read_bytes()),
        },
        "stale handout",
    )
    print("Verified 18 simulated map points and two-page receipt.")
