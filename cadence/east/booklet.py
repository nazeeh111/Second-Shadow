"""Build the East Asia observer sheet, vector map and log without a network."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import map_layer, table
from .table import require

HERE = Path(__file__).resolve().parent
PDF = table.WEB / "aeolia30.pdf"
MANIFEST = HERE / "booklet.json"


def source():
    points = table.grid()
    body = (HERE / "sheet.tex.in").read_text("ascii")
    coast, labels = map_layer.to_pdf(points)
    rows = []
    for r in points:
        x = r["east_deg"]
        mark = "$^*$" if r["kind"] == "alternate" else ""
        flag = "Land" if r["mask"] == "land" else r"\textbf{Water}"
        rows.append(
            f"{x}{mark} & {r['north_deg']:.5f} & {r['nominal_utc']} & {flag}" + r" \\"
        )
    for label, txt in (
        ("LABELS", labels),
        ("FIRST", "\n".join(rows[:7])),
        ("LAST", "\n".join(rows[7:])),
    ):
        slot = "%%" + label + "%%"
        require(body.count(slot) == 1, "template slot")
        body = body.replace(slot, txt)
    require(
        "%%" not in body and len(rows) == 14 and "3379109745411574528" not in body,
        "form identity",
    )
    return {
        "sheet.tex": body.encode("ascii"),
        "coast.pdf": coast,
        "finder.pdf": map_layer.finder(),
    }, points


def build(files, points, engine):
    parent = table.ROOT / ".work" / "east-print"
    parent.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="two-pages-", dir=parent))
    print(directory.relative_to(table.ROOT), flush=True)
    for name, data in files.items():
        (directory / name).write_bytes(data)
    args = (
        [engine, "--keep-logs", "-C"]
        if engine == "tectonic"
        else [engine, "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode"]
    )
    env = {
        **os.environ,
        "TZ": "UTC",
        "SOURCE_DATE_EPOCH": "1798070400",
        "FORCE_SOURCE_DATE": "1",
    }
    for _ in range(1 if engine == "tectonic" else 2):
        subprocess.run(
            [*args, "sheet.tex"], cwd=directory, check=True, timeout=600, env=env
        )
    content = (directory / "sheet.log").read_text(errors="replace")
    require(
        not re.search(
            r"Overfull|^!|Missing character|undefined reference|undefined citation",
            content,
            re.MULTILINE,
        ),
        "typesetting",
    )
    text = subprocess.check_output(
        ["pdftotext", "-layout", "sheet.pdf", "-"], cwd=directory, text=True
    )
    pages = [p for p in text.split("\f") if p.strip()]
    require(
        len(pages) == 2
        and all(
            all(
                t in page
                for t in (
                    "3376075917951396096",
                    "15:54:45",
                    "16:00:15",
                    "ABSTAIN",
                    "111934",
                )
            )
            for page in pages
        ),
        "print identifiers",
    )
    require(
        "Private log" in pages[1]
        and all(point["nominal_utc"] in pages[0] for point in points),
        "print times",
    )
    subprocess.run(
        ["pdftoppm", "-scale-to", "1250", "-png", "sheet.pdf", "page"],
        cwd=directory,
        check=True,
        timeout=180,
    )
    return (directory / "sheet.pdf").read_bytes()


def publish(engine, write):
    files, points = source()
    made = build(files, points, engine) if engine else None
    if write:
        require(
            engine == "tectonic" and made, "use local TeX cache for the public build"
        )
        PDF.write_bytes(made)
    if engine == "tectonic":
        require(PDF.read_bytes() == made, "changed print build")
    hashes = {
        n: hashlib.sha256(data).hexdigest()
        for n, data in {**files, "aeolia30.pdf": PDF.read_bytes()}.items()
    }
    raw = (json.dumps(hashes, indent=2, sort_keys=True) + "\n").encode("ascii")
    if write:
        MANIFEST.write_bytes(raw)
    require(MANIFEST.read_bytes() == raw, "check the guide sources")
    print(hashes)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--engine", choices=("tectonic", "pdflatex"))
    cli.add_argument("--publish", action="store_true")
    args = cli.parse_args()
    publish(args.engine, args.publish)
