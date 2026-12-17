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
from fractions import Fraction
from pathlib import Path

from paper.build import pack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work/dip-note"
TEX = HERE / "main.tex"
SOURCE = HERE / "timing-source.tar.gz"
PDF = HERE / "timing.pdf"
REFS = (
    "10.17189/1518768",
    "10.17189/1518633",
    "10.17189/1518610",
    "10.17189/1518640",
    "10.17189/1519116",
    "10.17189/1518642",
    "10.17189/1518643",
    "10.17189/1518635",
    "10.17189/1518627",
    "10.17189/1518634",
    "10.1093/biomet/26.4.404",
    "10.1086/521396",
    "10.1093/mnras/stac032",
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
        v for group in re.findall(r"\\cite\{([^}]+)\}", tex) for v in group.split(",")
    }
    refs = re.findall(r"\\bibitem\{([^}]+)\}", tex)
    need(
        citations == set(refs) and len(refs) == len(citations) == 6,
        "bibliography coverage",
    )
    return data


def verify_rows():
    from dips.nights import weights

    tex = TEX.read_text()
    ground = json.loads((HERE.parent / "nights/results.json").read_bytes())
    masks = json.loads((HERE.parent / "nights/masks.json").read_bytes())
    steps = [b[2] for v in masks["timing"].values() for b in v["eligible"]]
    need(len(steps) == 87 and max(steps) == 20000, "observed step maximum")
    pairs = json.loads((HERE.parent / "gaps/results.json").read_bytes())
    need(sum(v["vetoed"] for v in pairs["cells"]) == 0, "paired control claim")
    w = json.loads((HERE.parent / "nights/weights.json").read_bytes())
    rows = {
        r[0]: r[1:]
        for r in [
            re.sub(r"\s+", "", line.rstrip()[:-2]).split("&")
            for line in tex.splitlines()
            if line.rstrip().endswith(r"\\") and "&" in line
        ]
    }
    for k, v in ground["tables"].items():
        if "blocks" not in v:
            continue
        values = [str(v["blocks"]), str(v["blank_first"]) + "/" + str(v["blank_extra"])]
        for column in ("first", "second_only", "off_time_only"):
            values.append("/".join(str(v[q][column]) for q in ("full", "half")))
        tag = k.split("_")[0].upper()
        need(rows[tag] == values, "ground table " + tag)
    for phase in pairs["phase"]:
        t = phase["gap_us"]
        values = [v for v in pairs["cells"] if v["gap_us"] == t]
        need(len(values) == 8, "spacecraft settings")
        selected = []
        for kind in ("eligible", "joint", "scored"):
            a, b = min(r[kind] for r in values), max(r[kind] for r in values)
            selected.append(str(a) if a == b else f"{a}--{b}")
        score = min(v["lower_ppm"] for v in values)
        selected.append(
            str(score // 10000)
            if score == 0
            else f"{score // 10000}.{score % 10000:04}"
        )
        key = "1000,4000" if t >= 1000000 else f"{t / 1000:g}"
        if t < 0:
            key = "$" + key + "$"
        need(rows[key] == selected, "paired table " + key)
    key = weights.FOCUS
    proof = w["uncredited_localization"][key]["full"]
    for i, label in enumerate((r"Minimumworstrisk(\%)", r"Maximumworstrisk(\%)"), 1):
        values = []
        for data in proof["grid"]:
            scaled = Fraction(*data[i]) * 100000
            endpoint = (
                int(scaled) if i == 1 else -(-scaled.numerator // scaled.denominator)
            )
            values.append(f"{endpoint // 1000}.{endpoint % 1000:03d}")
        need(rows[label] == values, "weight table " + label)
    for k in ["through_upper_at_5pct", "above_lower_exceeds_5pct"]:
        need(str(Fraction(*proof["exact"][k])) in tex, "transition " + k)
    need(
        pairs["field_credit"] is False and ground["field_false_exclusion_rate"] is None,
        "misstated evidence",
    )


def print_checks(path):
    info = subprocess.check_output(["pdfinfo", path], text=True)
    need(re.search(r"^Pages:\s+4$", info, re.MULTILINE), "unexpected page count")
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
    for k, word in enumerate(("An alarm", "troublesome", "baseline", "References")):
        need(word in pages[k], "missing section " + word)
    print(sha(path.read_bytes()), "4 pages with embedded fonts")


def build(data, engine, offline):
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
        pdf = build(data, a.engine, a.offline)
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
