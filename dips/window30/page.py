"""Build the self-contained observer rehearsal from pinned public results."""

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path

from . import audit, delays

HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[1] / "docs" / "response30.html"


def content(name):
    return (HERE / name).read_text(encoding="utf-8")


def js(value):
    text = json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=True)
    return text.replace("<", "\\u003c")


def token(body):
    return base64.b64encode(hashlib.sha256(body.encode()).digest()).decode("ascii")


def payload():
    archive = {}
    for source in audit.SOURCES:
        result = audit.decode((HERE / f"{source}.json.z").read_bytes())
        audit.validate(result, source)
        for b, item in result["windows"].items():
            original = item["screen"]
            # Only publish aggregate results and the fixed arrival gaps. The
            # preview derives a decision for the selected delay each time.
            archive[f"{source}-{b}"] = {
                k: original[k]
                for k in (
                    "blank_tags_us",
                    "field",
                    "field_credit",
                    "fractions_by_denominator",
                )
            }
    if set(archive) != {"ctio-0", "ctio-626626", "ctio-659626", "fgs-4"}:
        raise ValueError("archive selection changed")
    return archive


def render():
    engine = content("engine.cjs")
    css = content("style.css")
    # Permit only constant, literal guidance. Never display arbitrary errors.
    errors = sorted(set(re.findall(r'"([A-Z][^"\n]+[.])"', engine)))
    code = engine + "\n" + (
        content("screen.js")
        .replace("SS_PUBLIC_DATA", js(payload()))
        .replace("SS_OPTICAL_LEVELS", js(delays.least_drop()))
        .replace("SS_INPUT_ERRORS", js(errors))
    )
    page = (
        content("page.in.html")
        .replace("@@CSS@@", css)
        .replace("@@STYLE@@", token(css))
        .replace("@@CODE@@", code)
        .replace("@@HASH@@", token(code))
    )
    if (
        "@@" in page
        or "SS_" in page
        or page.count("</script>") != 1
        or page.count("</style>") != 1
    ):
        raise ValueError("unresolved or extra content")
    return page.encode("utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    data = render()
    if args.write and (not TARGET.exists() or TARGET.read_bytes() != data):
        if TARGET.is_symlink():
            raise ValueError("unexpected output path")
        TARGET.write_bytes(data)
    if TARGET.read_bytes() != data:
        raise ValueError("observer page differs from its inputs")
    print(audit.digest(data), len(data), TARGET.name)
