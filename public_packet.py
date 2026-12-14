"""Render only the public, hash-verified field sheet and simulated coordinates."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "docs"
PROJECT = "https://github.com/nazeeh111/Second-Shadow"
SNAPSHOT = "d47f8415e1ce4641970605460bca925fcf46ab84"


def public_files():
    recorded = {
        name: digest
        for digest, name in (
            line.split() for line in (ROOT / "SHA256SUMS").read_text().splitlines()
        )
    }

    def read(name):
        path = ROOT / name
        content = path.read_bytes()
        if path.is_symlink() or hashlib.sha256(content).hexdigest() != recorded[name]:
            raise ValueError("unexpected public input " + name)
        return content

    if len(read("coverage.csv").splitlines()) != 1:
        raise ValueError("only a blank return form may be distributed")
    points = read("sites.csv")
    if {r["status"] for r in csv.DictReader(points.decode().splitlines())} != {
        "SIMULATED"
    }:
        raise ValueError("public points must be simulations")
    field = read("observe.html").decode()
    proof = json.loads(read("attrition.json"))
    if proof["field"] != "ABSTAIN" or len(proof["ideal_after"]) != 9:
        raise ValueError("forecast mismatch")
    # The observer view must stay useful with scripting disabled and without cookies.
    field = field.replace('href="RUN.md"', f'href="{PROJECT}/blob/{SNAPSHOT}/RUN.md"')
    # Retain the column associations after the narrow CSS layout groups each
    # station latitude with its own time. Explicit roles preserve table semantics.
    for tag, role in (
        ("table", "table"),
        ("thead", "rowgroup"),
        ("tbody", "rowgroup"),
        ("tr", "row"),
        ("td", "cell"),
    ):
        field = field.replace(f"<{tag}>", f'<{tag} role="{role}">')
    top, rows = field.split("</thead>")
    field = (
        top.replace("<th>", '<th scope="col" role="columnheader">')
        + "</thead>"
        + rows.replace("<th>", '<th scope="row" role="rowheader">')
    )
    field = field.replace(
        '<table role="table">',
        '<table role="table" aria-label="Simulated latitudes and nominal UTC crossings">',
    )
    body = f"""
<nav aria-label="Observing packet">
<a href="field-sheet.pdf">Print map and run log</a>
<a href="{PROJECT}/tree/{SNAPSHOT}/field">Check the star</a>
<a href="{PROJECT}/archive/{SNAPSHOT}.zip">Download offline packet</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/dips/disc/README.md#private-camera-rehearsal">Camera rehearsal</a>
<a href="chords.html">Try a station loss</a>
<a href="calendar.html">Compare dates</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/paper/aeolia.pdf">Research note</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/RESEARCH.md">Why abstain</a>
<a href="{PROJECT}/tree/{SNAPSHOT}/epochs">Two-night test</a>
<a href="{PROJECT}">Code and evidence</a>
</nav>"""
    field = field.replace("</header>", "</header>" + body)
    field = field.replace(
        "</style>",
        """nav{display:flex;flex-wrap:wrap;gap:7px 20px;font-size:14px;margin:15px 0}
nav a{font-weight:600}a:focus-visible{outline:3px solid #b65412;outline-offset:4px}
@media screen and (max-width:520px){
  table,thead,tbody{display:block}
  tr{display:grid;grid-template-columns:23% 1fr 1fr;align-items:center;border-bottom:1px solid #becac7}
  td,th{border:0;padding:4px 0;text-align:center;white-space:nowrap}
  tr>*:first-child{grid-area:1/1/3/2;text-align:left}
  tr>*:nth-child(2){grid-area:1/2}
  tr>*:nth-child(3){grid-area:2/2}
  tr>*:nth-child(4){grid-area:1/3}
  tr>*:nth-child(5){grid-area:2/3}
  tr>*:nth-child(2n){padding:8px 0 2px}
  tr>*:nth-child(3),tr>*:nth-child(5){padding:0 0 8px}
  tbody tr:nth-child(odd){background:#edf1ec}
  tbody a{font-weight:600;display:block}
  thead th:nth-child(3),thead th:nth-child(5){font-size:12px;letter-spacing:.1em}
}
@media print{nav{display:none}h1{font-size:26pt}section{grid-template-columns:1fr 1fr}svg{max-height:170px}}
</style>""",
    )
    field = (
        field.replace('<html lang="en">', '<html lang="en"><head>')
        .replace("</style><main>", "</style></head><body><main>")
        .replace("</main></html>", "</main></body></html>")
    )
    if field.count("<nav ") != 1 or field.count("openstreetmap.org/") != 18:
        raise ValueError("public map lost required links")
    return {
        "index.html": field.encode(),
        "map.kml": read("map.kml"),
        "coverage.csv": read("coverage.csv"),
        "sites.csv": points,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    for name, content in public_files().items():
        dest = WEB / name
        if dest.is_symlink():
            raise ValueError("linked public file")
        if args.check:
            if dest.read_bytes() != content:
                raise ValueError("stale " + name)
        else:
            dest.write_bytes(content)
    print("Verified public map, 18 simulation links and blank form")


if __name__ == "__main__":
    main()
