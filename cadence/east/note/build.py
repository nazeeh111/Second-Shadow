"""Rebuild the self-contained two-star paper and verify its public inputs."""

import argparse
import gzip
import json
import os
import re
import subprocess
import tarfile
import tempfile
import unicodedata
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from .display import plot, require, tables

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
DOC = HERE.parent / "two.json"
REV = "69fab6af754f9333ba29e0cd85357d98b96712c9"
TIME = 1798070400
BUNDLE = HERE / "two-stars-source.tar.gz"
PUBLISHED = HERE / "two-stars.pdf"
META = HERE / "publication.json"
NAMES = ("main.tex", "limits.tex", "sensitivity.pdf")
PAGES = (
    "Abstract",
    "Two events and one orbit",
    "An exact bound for two windows",
    "How much timing freedom remains?",
    "Why the array still has to abstain",
    "Observing limits and reproduction",
)
CITES = {
    "herald": "https://doi.org/10.1093/mnras/staa3077",
    "buie": "https://doi.org/10.3847/1538-3881/ab6ced",
    "sora": "https://doi.org/10.1093/mnras/stac032",
    "east": "https://gaiamoons.imcce.fr/occ.php?p=111934",
    "india": "https://iota-india.in/predictions/2026/december/2026-12-30-396-aeolia-tyc-1340-02064-1/",
    "north": "https://gaiamoons.imcce.fr/occ.php?p=111927",
    "tanga": "https://arxiv.org/abs/2612.04628v1",
    "periods": "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_detections/",
    "scales": "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_phys_model/",
}
OTHER = (
    "cadence/east/two.py",
    "cadence/east/check_two.py",
    "cadence/east/two.json",
    "cadence/east/vectors.py",
    "cadence/east/test_two.py",
    "cadence/compare.py",
    "epochs/geometry.py",
    "cadence/east/clock.json",
    "cadence/east/check_clock.py",
    "cadence/east/check.py",
    "cadence/east/history.json",
    "cadence/east/stellar.json",
    "cadence/east/map_layer.py",
    "cadence/field23/forecast.json",
    "cadence/field23/check.py",
    "cadence/field23/after.json",
    "field/after.json",
    "docs/aeolia30.csv",
    "cadence/chart.json",
    "protocol.md",
)


def digest(data):
    return sha256(data).hexdigest()


def inputs(doc, history):
    verify = {
        **doc["source"],
        **{path: digest((BASE / path).read_bytes()) for path in OTHER},
    }
    for path, value in verify.items():
        require(digest((BASE / path).read_bytes()) == value, "published input " + path)
        if history:
            original = subprocess.check_output(
                ["git", "--no-replace-objects", "show", REV + ":" + path], cwd=BASE
            )
            require(digest(original) == value, "source revision " + path)

    def read(name):
        return json.loads((BASE / name).read_bytes())

    region = read("cadence/east/stellar.json")
    returned = read("cadence/field23/after.json")
    first = read("field/after.json")
    require(
        returned["as_of_utc"] == "2026-12-24T12:42:03Z"
        and returned["usable_recordings"] == 0
        and returned["false_exclusion_rate"] is None
        and first["coverage_rows"] == 0
        and first["claim_of_no_dip"] is False
        and returned["primary_residual_s"] is None
        and returned["claim_of_no_dip"] is False,
        "unknown outcomes",
    )
    require(
        region["dr3"]["nearest_arcsec"] == 7.98387
        and region["dr3"]["aperture"][-1]["other_over_target"] == 0.009395
        and region["blend_cleared"] is False,
        "field limits",
    )
    return verify


def bundle(source):
    data = BytesIO()
    with (
        gzip.GzipFile(fileobj=data, mode="wb", mtime=0) as stream,
        tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive,
    ):
        for name in NAMES:
            entry = tarfile.TarInfo(name)
            entry.mode = 0o644
            entry.size = len(source[name])
            entry.mtime = TIME
            archive.addfile(entry, BytesIO(source[name]))
    return data.getvalue()


def contents(data):
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
        members = archive.getmembers()
        require(tuple(entry.name for entry in members) == NAMES, "archive order")
        require(
            all(
                entry.isfile()
                and entry.mtime == TIME
                and entry.mode == 0o644
                and 0 < entry.size <= 65000
                for entry in members
            ),
            "unusual member",
        )
        return {entry.name: archive.extractfile(entry).read() for entry in members}


def references(tex):
    body = tex.decode("ascii")
    bib = re.findall(
        r"\\bibitem\{(\w+)\}(.+?)(?=\\bibitem|\\end\{thebibliography\})",
        body,
        re.DOTALL,
    )
    uses = {
        key
        for group in re.findall(r"\\cite\{([^}]+)\}", body)
        for key in group.split(",")
    }
    require(
        len(bib) == len(CITES) and set(CITES) == set(dict(bib)) == uses,
        "missing reference",
    )
    for key, target in bib:
        require(CITES[key] in target, "reference " + key)
    require(
        REV in body and r"\input{limits}" in body and "{sensitivity.pdf}" in body,
        "manifest",
    )
    require(
        all(
            x in body
            for x in (
                r"\OneStar",
                r"\ClassLimits",
                r"\WholeFamily",
                "1,221",
                "442",
                "44,886",
                "45,783",
            )
        ),
        "thresholds or tables",
    )


def compile_source(source, opt):
    root = BASE / ".work/east-note"
    root.mkdir(exist_ok=True, parents=True)
    work = Path(tempfile.mkdtemp(dir=root, prefix="submitted-"))
    print(work.relative_to(BASE), flush=True)
    for name, data in source.items():
        (work / name).write_bytes(data)
    env = {
        **os.environ,
        "SOURCE_DATE_EPOCH": str(TIME),
        "FORCE_SOURCE_DATE": "1",
        "TZ": "UTC",
    }

    def run(*cmd):
        result = subprocess.run(
            cmd,
            cwd=work,
            env=env,
            timeout=1800,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        raw = result.stdout.decode(errors="replace")
        require(result.returncode == 0, raw[-1800:])
        return raw

    if opt.engine == "pdflatex":
        for _ in range(3):
            run(
                "pdflatex",
                "-interaction=nonstopmode",
                "-no-shell-escape",
                "-halt-on-error",
                "main.tex",
            )
    else:
        cmd = ["tectonic", "--keep-logs"]
        if opt.offline:
            cmd.append("--only-cached")
        if path := env.get("SECOND_SHADOW_TEX_BUNDLE"):
            cmd.extend(["--bundle", str(Path(path).resolve())])
        run(*cmd, "main.tex")
    flags = [
        s
        for s in (work / "main.log").read_text(errors="replace").splitlines()
        if re.search(
            r"Overfull|Missing character|LaTeX Error|undefined (references|citations)|Warning: (Citation|Reference)|multiply defined|Rerun to get|Token not allowed",
            s,
        )
    ]
    text = unicodedata.normalize("NFKC", run("pdftotext", "-layout", "main.pdf", "-"))
    pages = [p.strip() for p in text.split("\f") if p.strip()]
    (work / "pages.txt").write_text(text)
    print("Page lengths", list(map(len, pages)), flush=True)
    if opt.render:
        run("pdftoppm", "-scale-to", "1300", "-png", "main.pdf", "page")
        require(len(list(work.glob("page-*.png"))) == len(PAGES), "number of previews")
    require(not flags, "warnings " + str(flags[:7]))
    require(
        len(pages) == len(PAGES) and "??" not in text and "\ufffd" not in text,
        "length or encoding",
    )
    for anchor, page in zip(PAGES, pages, strict=True):
        require(anchor in page and len(page) > 1300, anchor)
    fonts = run("pdffonts", "main.pdf").splitlines()[2:]
    require(
        fonts and all(s.split()[-5] == "yes" and "Type 3" not in s for s in fonts),
        "font embedding",
    )
    return (work / "main.pdf").read_bytes()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    how = cli.add_mutually_exclusive_group(required=True)
    how.add_argument("--publish", action="store_true")
    how.add_argument("--from-package", action="store_true")
    how.add_argument("--check", action="store_true")
    cli.add_argument("--exact", action="store_true")
    cli.add_argument("--engine", choices=("tectonic", "pdflatex"), default="tectonic")
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--render", action="store_true")
    args = cli.parse_args()
    require(not args.exact or args.from_package, "--exact requires --from-package")
    doc = json.loads(DOC.read_bytes())
    current = {
        "main.tex": (HERE / "main.tex").read_bytes(),
        "limits.tex": tables(doc),
        "sensitivity.pdf": plot(doc),
    }
    files = inputs(doc, args.publish)
    packed = bundle(current) if args.publish else BUNDLE.read_bytes()
    actual = contents(packed)
    require(actual == current, "different archive members")
    references(actual["main.tex"])
    product = PUBLISHED.read_bytes() if args.check else compile_source(actual, args)
    if args.publish:
        BUNDLE.write_bytes(packed)
        PUBLISHED.write_bytes(product)
    state = {
        "source_revision": REV,
        "source_date_epoch": TIME,
        "citations": CITES,
        "evidence": files,
        "package": digest(packed),
        "files": {k: digest(v) for k, v in actual.items()},
        "pdf": digest(PUBLISHED.read_bytes()),
        "pages": len(PAGES),
        "exclusions": [],
        "decision": "ABSTAIN",
        "field_validation": "PENDING",
    }
    rendered = (json.dumps(state, sort_keys=True, indent=2) + "\n").encode("ascii")
    if args.publish:
        META.write_bytes(rendered)
    require(META.read_bytes() == rendered, "study manifest")
    if args.exact:
        require(product == PUBLISHED.read_bytes(), "published PDF")
    print("Two stars", digest(packed), "PDF", digest(product))


if __name__ == "__main__":
    main()
