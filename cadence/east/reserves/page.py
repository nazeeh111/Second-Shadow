"""Rebuild and compare the one-file station failure rehearsal."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from . import study

HERE = Path(__file__).resolve().parent
PAGE = HERE.parents[2] / "docs/coverage30.html"


def text(path):
    return (HERE / path).read_text(encoding="utf8")


def digest(src):
    return base64.b64encode(hashlib.sha256(src.encode()).digest()).decode("ascii")


def data():
    doc = study.source()
    report = study.build()
    study.require(
        (HERE / "reserves.json").read_bytes() == study.encoded(report), "reserve record"
    )
    all_sites, one, two = report["frontier"]
    six = doc["budgets"]["6"]
    data = {
        "field": doc["field"],
        "grid": report["grid_km"],
        "bands": doc["design_outer_mm"],
        "presets": {
            "six": two["initial"]["positions_km"],
            "eight": one["initial"]["positions_km"],
            "all": all_sites["initial"]["positions_km"],
            "five": doc["budgets"]["5"]["minimax"]["positions_km"],
            "uniform": six["uniform"]["positions_km"],
            "stagger": six["Arrokoth_adaptation"]["positions_km"],
            "empty": [],
        },
    }
    study.require(data["presets"]["six"] == six["minimax"]["positions_km"], "tie rule")
    lines = []
    for row in reversed(report["frontier"]):
        values = [
            row["minimum_active"],
            row["maximum_reserves"],
            row["instruments_including_reserves"],
        ]
        entries = "".join(f"<td>{v}</td>" for v in values)
        label = "Advance" if values[1] else "None"
        lines.append(f"<tr><td>{label}</td>{entries}</tr>")
    return data, "\n".join(lines)


def render():
    payload, rows = data()
    js = json.dumps(payload, separators=(",", ":"), sort_keys=True).replace(
        "<", "\\u003c"
    )
    engine = text("engine.cjs")
    ui = text("screen.js")
    study.require(ui.count("SS_REHEARSAL") == 1, "placeholder count")
    code = engine + "\n" + ui.replace("SS_REHEARSAL", js)
    css = text("style.css")
    body = (
        text("page.in.html")
        .replace("@@ROWS@@", rows)
        .replace("@@CODE@@", code)
        .replace("@@HASH@@", digest(code))
        .replace("@@CSS@@", css)
        .replace("@@STYLE@@", digest(css))
    )
    study.require(
        "@@" not in body and body.count("</script>") == body.count("</style>") == 1,
        "unresolved or extra content",
    )
    return body.encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    raw = render()
    if args.write and (not PAGE.exists() or raw != PAGE.read_bytes()):
        study.require(not PAGE.is_symlink(), "unexpected output")
        PAGE.write_bytes(raw)
    study.require(raw == PAGE.read_bytes(), "rehearsal differs from checked source")
    print(PAGE.name, len(raw), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
