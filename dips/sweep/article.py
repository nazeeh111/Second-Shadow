"""Compile the sealed single-source companion and verify quantitative claims."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from paper.build import pack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work/arrival-paper"
TEX = HERE / "main.tex"
SOURCE = HERE / "arrival-source.tar.gz"
PDF = HERE / "arrival.pdf"
REFS = (
    "10.1093/mnras/stac032",
    "10.1016/j.icarus.2023.115474",
    "10.1086/521396",
    "10.1093/biomet/26.4.404",
)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect_source(bundle):
    with tarfile.open(fileobj=io.BytesIO(bundle), mode="r:gz") as tar:
        (entry,) = tar.getmembers()
        need(entry.name == "main.tex" and entry.isfile(), "archive membership")
        data = tar.extractfile(entry).read()
    need(data == TEX.read_bytes(), "different manuscript")
    tex = data.decode()
    need(tuple(re.findall(r"\\doi\{([^}]+)\}", tex)) == REFS, "citation index")
    citations = {
        v
        for group in re.findall(r"\\cite(?:\[[^]]*\])?\{([^}]+)\}", tex)
        for v in group.split(",")
    }
    refs = re.findall(r"\\bibitem\{([^}]+)\}", tex)
    need(
        citations == set(refs) and len(refs) == len(citations) == 5,
        "bibliography coverage",
    )
    return data


def seconds(u):
    return str(u // 1000000) + "." + f"{u % 1000000:06d}"


def verify_rows():
    from . import audit, direct, sharp

    text = TEX.read_text()
    need(
        text.count(r"\newpage") == 4
        and not re.search(
            r"\\(?:input|include|write18|includegraphics|author)\b", text
        ),
        "single unbranded root",
    )
    raw = (HERE / "decisions.json").read_bytes()
    record = json.loads(raw)
    need(
        sha(raw) == audit.ORIGINAL and record["summary"]["primary_forecast"] == "met",
        "changed study",
    )
    cells = record["summary"]
    for name in ("primary", "repeat"):
        row = cells[name]
        outcomes = row["outcomes"]["files"]
        data = [
            outcomes["scheduled"],
            row["files"],
            row["eligible_blocks"],
            len(row["successes"]),
            outcomes["failed"],
        ]
        need(" & " + " & ".join(map(str, data)) + r"\\" in text, "cohort row")
    totals = cells["all"]
    for f in "124":
        for policy, label in zip(
            ("local", "one", "two"), ("Local", "One peak", "Two peaks"), strict=True
        ):
            c = totals["cells"][f]["tests"][policy]
            vals = [
                c[k] for k in ("matched", "away_from_control", "misplaced", "silent")
            ]
            line = label + " & " + " & ".join(f"{v:,}" for v in vals) + r"\\"
            need(
                c["n"] == 15360
                and sum((vals[0], vals[2], vals[3])) == 15360
                and text.count(line) == 1,
                "trial table",
            )
    primary = cells["primary"]["cells"]["2"]["tests"]["local"]
    need(
        primary["matched"] == 8098
        and primary["matched"] - primary["away_from_control"] == 537
        and "8,098 of 8,192" in text
        and "537 were" in text,
        "control overlap",
    )
    need(
        totals["alarms_on_blank"] == {"local": 16, "one": 12, "two": 12}
        and totals["cells"]["2"]["local_only"] == 2737
        and totals["cells"]["2"]["two_only"] == 1,
        "paired return",
    )
    audit.endpoint(1024, 990165)
    result = json.loads((HERE / "direct.json").read_bytes())
    direct.validate(result)
    base = sharp.source_record()
    lows = []
    for width in ("250", "25"):
        subset = result["results"][width]["records"]
        for index in (0, 1):
            arr = [v[index] for v in subset.values()]
            a = sum(v[0][0] for v in arr)
            h = sum(v[0][3] for v in arr)
            b = sum(v[2] for v in arr)
            m = sum(v[3] for v in arr)
            q = sum(v[4] for v in arr)
            need(b == m and a + m + q == h and len(arr) == 3, "both choices")
            line = (
                " & ".join(
                    [width, str(250 * index), *map(seconds, (a, 705000000 - h, b, q))]
                )
                + r"\\"
            )
            need(line in " ".join(text.split()), "duration table")
            lows.append((a, h, b))
    target = sum(
        v["coverage"][3][1][1][1] - v["coverage"][3][1][0][1] for v in base.values()
    )
    need(
        target == 571997250
        and 2 * lows[0][2] - target == 2751250
        and lows[3][0] - lows[2][1] == 150759100
        and lows[2][2] == 292570950,
        "refinement",
    )
    need(
        "1.375625" in text and "150.759100" in text and text.count("292.57095") >= 2,
        "reported measurements",
    )


def print_checks(path):
    info = subprocess.check_output(["pdfinfo", path], text=True)
    need(re.search(r"^Pages:\s+5$", info, re.MULTILINE), "unexpected page count")
    fonts = subprocess.check_output(["pdffonts", path], text=True).splitlines()[2:]
    need(
        fonts
        and all(
            re.search(r"\s+yes\s+(?:no|yes)\s+(?:no|yes)\s+\d+\s+\d+\s*$", s)
            and "Type 3" not in s
            for s in fonts
        ),
        "font embedding",
    )
    text = subprocess.check_output(["pdftotext", "-layout", path, "-"], text=True)
    need("??" not in text and "\ufffd" not in text, "missing glyph or reference")
    pages = text.split("\f")
    for k, word in enumerate(
        (
            "Abstract",
            "Bounds for every",
            "Paired injections",
            "How much can",
            "References",
        )
    ):
        need(word in pages[k], "missing section " + word)
    print(sha(path.read_bytes()), "5 pages with embedded fonts")


def build(data, engine, offline, render=False):
    WORK.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="bundle-", dir=WORK))
    print("Source build in", stage, flush=True)
    (stage / "main.tex").write_bytes(data)
    env = {
        **os.environ,
        "SOURCE_DATE_EPOCH": "1797465600",
        "TZ": "UTC",
        "FORCE_SOURCE_DATE": "1",
    }
    if engine == "tectonic":
        cmd = [engine, "--keep-logs"]
        if env.get("SECOND_SHADOW_TEX_BUNDLE"):
            cmd.extend(
                ["--bundle", str(Path(env["SECOND_SHADOW_TEX_BUNDLE"]).resolve())]
            )
        if offline:
            cmd.append("--only-cached")
        subprocess.run(cmd + ["main.tex"], cwd=stage, env=env, check=True)
    else:
        for _ in range(3):
            subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
                cwd=stage,
                env=env,
                check=True,
            )
    log = (stage / "main.log").read_text(errors="replace")
    need(
        not re.search(
            r"Overfull|Missing character|undefined (references|citations)|multiply defined",
            log,
            re.IGNORECASE,
        ),
        "typesetting or reference error",
    )
    doc = stage / "main.pdf"
    print_checks(doc)
    if render:
        subprocess.run(
            ["pdftoppm", "-scale-to", "1080", "-png", doc, stage / "preview"],
            check=True,
        )
    return doc.read_bytes()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=("tectonic", "pdflatex"))
    p.add_argument("--offline", action="store_true")
    p.add_argument("--write", action="store_true")
    p.add_argument(
        "--preview", action="store_true", help="compile a draft only, no publication"
    )
    p.add_argument(
        "--pdf", action="store_true", help="check the retained file with Poppler"
    )
    p.add_argument("--render", action="store_true")
    a = p.parse_args()
    need(
        not (a.write and a.preview) and (a.engine or not (a.preview or a.write)),
        "choose one build",
    )
    if not a.preview:
        verify_rows()
    payload = pack(TEX.read_bytes()) if a.write or a.preview else SOURCE.read_bytes()
    data = inspect_source(payload)
    if a.engine:
        pdf = build(data, a.engine, a.offline, a.render)
        if a.preview:
            return
        if a.write:
            SOURCE.write_bytes(payload)
            PDF.write_bytes(pdf)
        elif a.engine == "tectonic":
            need(pdf == PDF.read_bytes(), "different Tectonic output")
    doc = PDF.read_bytes()
    need(
        doc.startswith(b"%PDF-") and doc.rstrip().endswith(b"%%EOF"),
        "damaged retained PDF",
    )
    if a.pdf:
        print_checks(PDF)
    print(sha(payload), SOURCE.name, sha(doc), PDF.name)


if __name__ == "__main__":
    main()
