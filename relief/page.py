"""Rebuild or verify the local planning page from the audited solver."""

import argparse
import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = HERE.parent / "docs/relief.html"


def render():
    raw = (HERE / "desk.html").read_text(encoding="utf8").strip()
    cases = {
        key: (HERE / (key + ".csv")).read_text(encoding="ascii")
        for key in ("grid", "notice", "precision")
    }
    cases["active"] = (HERE / "active.txt").read_text(encoding="ascii").splitlines()
    code = "\n".join(
        (HERE / file).read_text(encoding="utf8").strip()
        for file in ("engine.cjs", "export.cjs", "screen.js")
    )
    fields = {
        "licenses": (HERE / "zip-license.txt").read_text(encoding="utf8").strip()
        + "\n"
        + (HERE.parent / "LICENSE").read_text(encoding="utf8").strip(),
        "mit": base64.b64encode((HERE.parent / "LICENSE").read_bytes()).decode("ascii"),
        "reader": base64.b64encode((HERE / "check.py").read_bytes()).decode("ascii"),
        "examples": json.dumps(cases, sort_keys=True, ensure_ascii=True),
        "styles": (HERE / "desk.css").read_text(encoding="utf8").strip(),
        "scripts": code,
    }
    for key, data in fields.items():
        mark = "{{" + key + "}}"
        if (
            raw.count(mark) != 1
            or "</script" in data.lower()
            or "</style" in data.lower()
        ):
            raise ValueError(key)
        raw = raw.replace(mark, data)
    return (raw + "\n").encode("utf8")


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--build", action="store_true")
    args = cmd.parse_args()
    body = render()
    if args.build and (not DOC.exists() or DOC.read_bytes() != body):
        DOC.write_bytes(body)
    if DOC.read_bytes() != body:
        raise ValueError("Rebuild the planning page")
    print("Standalone reserve planner matches its sources.", len(body), "bytes.")
