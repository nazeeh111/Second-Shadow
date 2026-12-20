"""Check manuscript numbers and independently typeset the sole archived source."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import unicodedata
from pathlib import Path

from paper.build import pack

from . import check as c
from . import contacts, limits

ROOT = c.BASE
HERE = c.HERE
PDF = HERE / "contact.pdf"
BUNDLE = HERE / "contact-source.tar.gz"
INDEX = HERE / "paper.json"
REVISION = "6e085311d2f5c28e2b7f12de1f095bcfbcfb7bef"
REFS = {
    "herald": "https://doi.org/10.1093/mnras/staa3077",
    "event": "https://gaiamoons.imcce.fr/occ.php?p=111926",
    "gaia": "https://arxiv.org/abs/2612.04628v1",
    "tables": "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_detections/",
    "G": "https://physics.nist.gov/cuu/pdf/all.pdf",
}
PHYSICAL = "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_phys_model/"
PAGES = (
    "Abstract",
    "A sufficient condition",
    "An arc guaranteed",
    "Three windows",
    "References",
)
STUDY = (
    "plan.md",
    "check.py",
    "contacts.py",
    "bounds.json",
    "limits.py",
    "solve.py",
    "test_overlap.py",
)
STAMP = 1797724800


def sha(data):
    return hashlib.sha256(data).hexdigest()


def widths(data):
    """Hold p=0.05 and find the adjacent integer milliseconds that bracket the cutoff."""
    result = {}
    for tag, *model in c.models(c.evidence()):
        if not tag.startswith("D2-large-stress-"):
            continue
        c.scale(data["models"][tag], *model)
        lo, hi = 241000, 645000
        while hi - lo > 1:
            m = (lo + hi) // 2
            if c.margin(50000, *model, m, True, True, True) > 0:
                lo = m
            else:
                hi = m
        c.need(
            c.margin(50000, *model, lo, True, True, True) > 0
            and c.margin(50000, *model, hi, True, True, False) < 0,
            "duration cutoff",
        )
        result[tag] = [lo, hi]
    c.need(len(result) == 2, "missing radius choice")
    return result


def numbers(text):
    raw = (HERE / "bounds.json").read_bytes()
    c.need(c.check(raw) == 492, "phase verification")
    doc = json.loads(raw)
    models = doc["models"]
    for label, case, window in (
        ("72 km", "G2-small-72", "whole"),
        ("104.78 km", "G2-small-central", "whole"),
        ("Small, central", "D1-small-central-area", "whole"),
        ("Large, central", "D2-large-central-area", "german"),
        ("Large, stress", "D2-large-stress-area", "german"),
        ("Large, stress", "D2-large-stress-area", "both"),
        ("Large, stress", "D2-large-stress-area", "whole"),
    ):
        data = models[case]["coverage_ppm"][window]
        counts = [
            data["edge"]["nested"],
            data["edge"]["joined"],
            data["near"]["joined"],
        ]
        t0, t1 = doc["intervals_ms_from_geocentre"][window]
        fields = [
            label,
            str((t1 - t0) // 1000),
            *[f"{p / 1e4:.4f}" if p else "0" for p in counts],
        ]
        c.need(text.count(" & ".join(fields) + r"\\") == 1, "phase table")
    for k, (a, b) in widths(doc).items():
        c.need(f"{a / 1000:.3f}" in text and f"{b / 1000:.3f}" in text, k)
    mu = models["D2-large-stress-primary"]
    c.need(
        mu["coverage_ppm"]["german"]["near"]["joined"] == 54295 and r"5.4295\%" in text,
        "German bound",
    )
    c.need(
        mu["density_floor_kg_m3"] == 2785 and "2.785" in text and "2.786" in text,
        "density",
    )
    for name, ts in limits.run().items():
        label, p = (
            ("Central", "0.049999") if "central" in name else ("Stress", "0.054316")
        )
        line = " & ".join([label, p, *[f"{float(c.F(t)):.2f}" for t in ts]]) + r"\\"
        c.need(line in text, "ray table")
    for d in (19.0, 21.5):
        count = contacts.fixed(d)["gap_us"]
        c.need(f"{count / 1000:+.3f}" + r"\ms" in text, "gap")
    trials = sum(
        (64 if key == "near" else 16)
        for obj in models.values()
        for region in obj["coverage_ppm"].values()
        for key, p in region.items()
        if p["joined"]
    )
    c.need(
        trials == 7312 and "7,312" in text and "492 bounds" in text,
        "numerical examples",
    )
    return widths(doc)


def read_archive(package):
    with tarfile.open(mode="r:gz", fileobj=io.BytesIO(package)) as src:
        (file,) = src.getmembers()
        c.need(
            file.isfile() and file.name == "main.tex" and 0 < file.size <= 60000,
            "source inventory",
        )
        body = src.extractfile(file).read()
    c.need(body == (HERE / "main.tex").read_bytes(), "unreleased manuscript")
    tex = body.decode("ascii")
    keys = re.findall(r"\\bibitem\{(\w+)\}", tex)
    cited = {
        k for line in re.findall(r"\\cite\{([^}]+)\}", tex) for k in line.split(",")
    }
    c.need(
        len(keys) == len(REFS) and set(keys) == set(REFS) == cited, "missing reference"
    )
    for key, link in REFS.items():
        target = tex.split("\\bibitem{" + key + "}")[1].split("\\bibitem")[0]
        c.need(link in target, "mismatched source")
    c.need(PHYSICAL in tex and REVISION in tex, "missing evidence")
    return body, numbers(tex)


def compile_source(body, args):
    parent = ROOT / ".work/contact-paper"
    parent.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(dir=parent, prefix="source-"))
    print(path.relative_to(ROOT), flush=True)
    (path / "main.tex").write_bytes(body)
    env = {
        **os.environ,
        "TZ": "UTC",
        "SOURCE_DATE_EPOCH": str(STAMP),
        "FORCE_SOURCE_DATE": "1",
    }

    def run(*cmd):
        p = subprocess.run(
            cmd,
            cwd=path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=3600,
            check=False,
        )
        output = p.stdout.decode(errors="replace")
        c.need(p.returncode == 0, output[-1500:])
        return output

    if args.engine == "pdflatex":
        for _ in range(3):
            run(
                "pdflatex",
                "-no-shell-escape",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "main.tex",
            )
    else:
        command = ["tectonic", "--keep-logs"]
        if args.offline:
            command.append("--only-cached")
        if env.get("SECOND_SHADOW_TEX_BUNDLE"):
            command.extend(
                ("--bundle", str(Path(env["SECOND_SHADOW_TEX_BUNDLE"]).resolve()))
            )
        run(*command, "main.tex")
    log = (path / "main.log").read_text(errors="replace")
    flags = [
        s
        for s in log.splitlines()
        if re.search(
            r"Overfull|Missing character|LaTeX (Error|Warning: Citation)|undefined (references|citations)|multiply defined|Rerun to get",
            s,
        )
    ]
    c.need(not flags, "layout " + str(flags[:8]))
    # Poppler can return a TeX ligature as one compatibility character.
    text = unicodedata.normalize("NFKC", run("pdftotext", "-layout", "main.pdf", "-"))
    pages = [p.strip() for p in text.split("\f") if p.strip()]
    print("Page lengths", list(map(len, pages)), flush=True)
    c.need(
        len(pages) == len(PAGES) and "??" not in text and "\ufffd" not in text,
        "page count or glyph",
    )
    for anchor, page in zip(PAGES, pages, strict=True):
        c.need(anchor in page and len(page) > 1600, "page content " + anchor)
    fonts = run("pdffonts", "main.pdf").splitlines()[2:]
    c.need(
        fonts and all(s.split()[-5] == "yes" and "Type 3" not in s for s in fonts),
        "font embedding",
    )
    if args.render:
        run("pdftoppm", "-png", "-scale-to", "1200", "main.pdf", "page")
        c.need(len(list(path.glob("page-*.png"))) == len(PAGES), "page previews")
    return (path / "main.pdf").read_bytes()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--from-package", action="store_true")
    mode.add_argument("--check", action="store_true")
    cli.add_argument("--engine", choices=("pdflatex", "tectonic"), default="tectonic")
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--render", action="store_true")
    cli.add_argument("--exact", action="store_true")
    args = cli.parse_args()
    if args.exact and not args.from_package:
        cli.error("--exact requires --from-package")
    package = (
        pack((HERE / "main.tex").read_bytes()) if args.publish else BUNDLE.read_bytes()
    )
    source, lengths = read_archive(package)
    data = {k: sha((HERE / k).read_bytes()) for k in STUDY}
    if args.publish:
        for k, pin in data.items():
            c.need(
                sha(
                    subprocess.check_output(
                        [
                            "git",
                            "--no-replace-objects",
                            "show",
                            f"{REVISION}:overlap/{k}",
                        ],
                        cwd=ROOT,
                    )
                )
                == pin,
                "changed analysis " + k,
            )
    product = PDF.read_bytes() if args.check else compile_source(source, args)
    if args.publish:
        BUNDLE.write_bytes(package)
        PDF.write_bytes(product)
    release = {
        "study_revision": REVISION,
        "inputs": data,
        "references": {**REFS, "physical": PHYSICAL},
        "source_sha256": sha(source),
        "archive_sha256": sha(package),
        "pdf_sha256": sha(PDF.read_bytes()),
        "pages": len(PAGES),
        "contact_cutoffs_ms": lengths,
        "field_decision": "ABSTAIN",
        "credited_stations": 0,
        "source_date_epoch": STAMP,
    }
    record = (json.dumps(release, sort_keys=True, indent=2) + "\n").encode()
    if args.publish:
        INDEX.write_bytes(record)
    c.need(INDEX.read_bytes() == record, "different article, cases or references")
    if args.exact:
        c.need(PDF.read_bytes() == product, "PDF bytes changed")
    print("contact bundle", sha(package), "PDF", sha(product))


if __name__ == "__main__":
    main()
