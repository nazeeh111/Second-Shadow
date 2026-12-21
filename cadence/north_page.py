"""Check or build the separate field packet. Distribute only public model samples."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from . import north_table as table

WEB = table.WEB
BASE = Path(__file__).resolve().parent
CODE = "3379109745411574528"
STEM = "aeolia23"


def plot(points):
    positions = [
        (74 + 53 * (105 - r["west_deg"]), 220 - 735 * (r["north_deg"] - 43.60))
        for r in points
    ]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 276" role="img" aria-labelledby="tt dd">',
        '<title id="tt">Simulated center line across the central US, 23 December</title>',
        '<desc id="dd">Nominal motion is westward from 95 west at 07:15:00 to 105 west at 07:15:54 UTC. The latitude axis is expanded. Select a longitude or open the table for values.</desc>',
        '<rect x="60" y="10" width="564" height="224" rx="3" fill="#e7eee9"/>',
        '<g font-size="18" fill="#3b5a62">',
    ]
    for y, t in ((220, "43.6"), (146.5, "43.7"), (73, "43.8")):
        out.append(
            f'<path d="M60 {y}H624" stroke="#bdcec9"/><text x="55" y="{y + 6}" text-anchor="end">{t}°</text>'
        )
    for i, v in enumerate((105, 103, 101, 99, 97, 95)):
        x = 74 + i * 106
        out.append(
            f'<path d="M{x} 10V234" stroke="#bdcec9"/><text x="{x}" y="260" text-anchor="middle">{v}° W</text>'
        )
    out.append("</g>")
    path = " ".join(f"{x:.3f},{y:.3f}" for x, y in positions)
    out.append(
        f'<polyline points="{path}" fill="none" stroke="#00675f" stroke-width="3.4"/>'
    )
    for i, (point, (x, y)) in enumerate(zip(points, positions, strict=True)):
        mark = (
            '<circle r="5.7" fill="#005f58"/>'
            if point["kind"] == "reference"
            else '<path d="M0 -7L7 0 0 7 -7 0Z" fill="#a14416"/>'
        )
        out.append(
            f'<g id="tick{i}" transform="translate({x:.3f} {y:.3f})" stroke="white" stroke-width="1.5">{mark}</g>'
        )
    out.extend(
        [
            '<g id="activePoint" transform="translate(339 82.2)"><circle r="11" fill="none" stroke="#182f42" stroke-width="2.5"/></g>',
            '<g font-size="18" font-weight="600" fill="#173d4b">',
            '<text x="99" y="112">07:15:54</text><text x="591" y="194" text-anchor="end" dx="-17">07:15:00</text>',
            '<path d="M80 65L96 94M581 200L597 200" fill="none" stroke="#607c7d" stroke-width="1.6"/>',
            '<text x="155" y="190">Westward motion</text>',
            '<path d="M305 202H158l12 -6m-12 6l12 6" stroke="#1e4b51" stroke-width="2.4" fill="none"/></g></svg>',
        ]
    )
    return "\n".join(out)


def contents():
    for key, raw in table.assets().items():
        table.require((WEB / key).read_bytes() == raw, "geographic inputs")
    points = table.grid()
    base_style = (WEB / "moving.css").read_bytes()
    table.require(
        sha256(base_style).hexdigest()
        == "b33c2dec5d97156f3e74064ca7a2ea346f51ef9a78e967889dc425e661c43672",
        "review the common observer stylesheet",
    )
    html = (
        (BASE / "north.html.in")
        .read_text()
        .replace("%%BASE_CSS%%", base_style.decode())
    )
    tex = (BASE / "north.tex.in").read_text("ascii")
    options = []
    rows = []
    printed = []
    for i, r in enumerate(points):
        west = r["west_deg"]
        lat = r["north_deg"]
        mid = r["nominal_utc"]
        alt = west in table.ALT
        label = "Alternate" if alt else "Reference"
        choose = " selected" if west == 100 else ""
        options.append(f'<option value="{i}"{choose}>{west}° W · {label}</option>')
        rows.append(
            f'<tr data-alt="{str(alt).lower()}"><td>{west}°</td><td>{lat:.5f}°</td><td>{mid}</td>'
            f"<td>{r['target_floor_deg']:.2f}°</td><td>−{-r['sun_ceiling_deg']:.2f}°</td></tr>"
        )
        printed.append(
            f"{west} & {lat:.5f} & {mid} & {'Alt.' if alt else 'Line'}" + r" \\"
        )
    html = (
        html.replace("%%TABLE%%", "\n".join(rows))
        .replace("%%OPTIONS%%", "\n".join(options))
        .replace("%%GRAPH%%", plot(points))
    )
    tex = tex.replace("%%ROWS%%", "\n".join(printed))
    for word in [CODE, "07:12:45", "07:18:15", "ABSTAIN", "111927"]:
        table.require(word in html and word in tex, "lost observer label")
    table.require(
        "%%" not in html + tex
        and "3378935816413954176" not in html + tex
        and "<form" not in html,
        "verify target",
    )
    return html.encode(), tex.encode("ascii")


def build(tex, engine):
    scratch = table.ROOT / ".work/aeolia23"
    scratch.mkdir(exist_ok=True, parents=True)
    dest = Path(tempfile.mkdtemp(prefix="print-", dir=scratch))
    print(dest.relative_to(table.ROOT), flush=True)
    (dest / "clock.tex").write_bytes(tex)
    args = (
        [engine, "--keep-logs", "-C"]
        if engine == "tectonic"
        else [engine, "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode"]
    )
    for _ in range(1 if engine == "tectonic" else 2):
        subprocess.run(
            [*args, "clock.tex"],
            cwd=dest,
            check=True,
            timeout=450,
            env={
                **os.environ,
                "SOURCE_DATE_EPOCH": "1797811200",
                "FORCE_SOURCE_DATE": "1",
                "TZ": "UTC",
            },
        )
    log = (dest / "clock.log").read_text(errors="replace")
    table.require(
        not re.search(
            "Missing character|Overfull|undefined references|^!", log, re.MULTILINE
        ),
        "page layout",
    )
    txt = subprocess.check_output(
        ["pdftotext", "-layout", "clock.pdf", "-"], cwd=dest, text=True
    )
    table.require(
        len([p for p in txt.split("\f") if p.strip()]) == 1, "one printed sheet"
    )
    table.require(
        all(
            s in txt
            for s in [
                CODE,
                "ABSTAIN",
                "07:12:45",
                "07:18:15",
                "Private log",
                *(p["nominal_utc"] for p in table.grid()),
            ]
        ),
        "print labels",
    )
    subprocess.run(
        ["pdftoppm", "-png", "-singlefile", "-scale-to", "1210", "clock.pdf", "page"],
        cwd=dest,
        check=True,
    )
    return (dest / "clock.pdf").read_bytes()


def publish(write=False, engine=None):
    html, tex = contents()
    pdf = WEB / (STEM + ".pdf")
    table.require(
        not write or engine == "tectonic", "publication requires the cached print build"
    )
    result = build(tex, engine) if engine else None
    outputs = {
        WEB / (STEM + ".html"): html,
        BASE / "north.tex": tex,
        pdf: result if write else pdf.read_bytes(),
    }
    report = {f.name: sha256(data).hexdigest() for f, data in outputs.items()}
    outputs[BASE / "north-guide.json"] = (
        json.dumps(report, sort_keys=True, indent=2) + "\n"
    ).encode()
    for path, value in outputs.items():
        if write:
            path.write_bytes(value)
        table.require(path.read_bytes() == value, "different output " + path.name)
    if engine == "tectonic":
        table.require(pdf.read_bytes() == result, "print digest")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("pdflatex", "tectonic"))
    parser.add_argument("--publish", action="store_true")
    options = parser.parse_args()
    publish(options.publish, options.engine)
