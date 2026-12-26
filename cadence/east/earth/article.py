"""Check the paper against the terrestrial certificate and typeset the archive alone."""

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

from field.typeset import command
from paper.build import pack

from . import check, controls

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
BUNDLE = HERE / "reach-source.tar.gz"
PDF = HERE / "reach.pdf"
TEX = HERE / "main.tex"
INDEX = HERE / "paper.json"
REV = "3c278a006a03e773afccf29b05592a70fa363dc2"
EPOCH = 1798243200
REFERENCES = {
    "periods": "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_detections/",
    "scales": "https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_phys_model/",
    "tanga": "https://arxiv.org/abs/2612.04628v1",
    "east": "https://gaiamoons.imcce.fr/occ.php?p=111934",
    "wgs": "https://earth-info.nga.mil/?action=wgs84&dir=wgs84",
    "herald": "https://doi.org/10.1093/mnras/staa3077",
    "sora": "https://doi.org/10.1093/mnras/stac032",
}
HEADINGS = (
    "When an asteroid moon makes only one dip",
    "When two occultations form one interval",
    "One common obstruction for every site",
    "Which models cross the threshold?",
    "What could change this decision?",
)
INPUTS = (
    "bounds.json",
    "solve.py",
    "check.py",
    "controls.py",
    "test_earth.py",
    "plan.md",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_source(body, doc):
    text = body.decode("ascii")
    refs = re.findall(
        r"\\bibitem\{(\w+)\}(.+?)(?=\\bibitem|\\end\{thebibliography\})",
        text,
        re.DOTALL,
    )
    used = {
        j for group in re.findall(r"\\cite\{([^}]+)\}", text) for j in group.split(",")
    }
    check.check(
        len(refs) == len(REFERENCES) and used == set(REFERENCES) == set(dict(refs)),
        "citation coverage",
    )
    check.check(all(REFERENCES[k] in item for k, item in refs), "reference target")
    check.check(
        REV in text and r"\input{" not in text and r"\includegraphics" not in text,
        "revision or external file",
    )
    rows = []
    table = doc["phase_bound_ppb"]
    covered = set()
    for k in table["central"]:
        if k in covered:
            continue
        if k.startswith("GM"):
            other = "GM" + str(int(k[2]) + 2) + k[3:]
            check.check(
                all(sample[k] == sample[other] for sample in table.values()),
                "duplicate solution",
            )
            title = k + " and " + other
            covered.add(other)
        else:
            _, branch, scale, time = k.split(".")
            tag = "P" if scale == "primary" else "A"
            period = {"1": "7.088", "2": "14.293"}[time]
            title = f"DR4 {branch}, {tag}, {period} h"
        covered.add(k)
        first = table["central"][k]["14.95"]
        stress = table["expanded"][k]["14.95"]
        slower = table["expanded"][k]["14.50"]
        values = (
            first["near_joined"],
            stress["near_nested"],
            stress["near_joined"],
            slower["near_joined"],
        )

        def printed(ppb):
            n = ppb // 10000
            return f"{n // 1000}.{n % 1000:03d}"

        rows.append(title + " & " + " & ".join(printed(i[0]) for i in values) + r" \\")
    received = [
        s for s in text.splitlines() if s.startswith(("GM", "DR4 ")) and " & " in s
    ]
    check.check(
        sorted(received) == sorted(rows) and len(covered) == 16,
        "paper probability rows",
    )
    for limits in doc["GM2.1_expanded_near_joined_5pct_reach_m"].values():
        for m in limits:
            check.check(f"{m // 1000}.{m % 1000:03d}" in text, "missing reach")
    check.check(
        f"{controls.protrusion():.3f}" in text and r"5.545\%" in text, "contact figure"
    )


def read_archive(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as a:
        check.check(a.getnames() == ["main.tex"], "archive inventory")
        item = a.getmembers()[0]
        check.check(item.isfile() and item.size < 65536, "member type or size")
        return a.extractfile(item).read()


def compile_pdf(content, engine, offline, render):
    base = BASE / ".work/dec26/global/paper"
    base.mkdir(exist_ok=True, parents=True)
    temp = Path(tempfile.mkdtemp(prefix="bundle-", dir=base))
    print(temp.relative_to(BASE), flush=True)
    (temp / "main.tex").write_bytes(content)
    env = {
        **os.environ,
        "TZ": "UTC",
        "SOURCE_DATE_EPOCH": str(EPOCH),
        "FORCE_SOURCE_DATE": "1",
    }

    def execute(*args):
        p = subprocess.run(
            args,
            cwd=temp,
            check=False,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=1800,
        )
        output = p.stdout.decode("utf8", errors="replace")
        check.check(p.returncode == 0, output[-1700:])
        return output

    for _ in range(3 if engine == "pdflatex" else 1):
        execute(*command(engine, offline=offline), "main.tex")
    log = (temp / "main.log").read_text(errors="replace")
    flags = [
        s
        for s in log.splitlines()
        if re.search(
            r"Overfull|Missing character|LaTeX Error|undefined (references|citations)|Warning: (Citation|Reference)|multiply defined|Rerun to get|Token not allowed",
            s,
        )
    ]
    text = unicodedata.normalize(
        "NFKC", execute("pdftotext", "-layout", "main.pdf", "-")
    )
    (temp / "pages.txt").write_text(text)
    pages = [p.strip() for p in text.split("\f") if p.strip()]
    print("Page lengths", list(map(len, pages)), flush=True)
    if render:
        execute("pdftoppm", "-scale-to", "1380", "-png", "main.pdf", "page")
        check.check(len(list(temp.glob("page-*.png"))) == len(pages), "preview count")
    check.check(not flags, "log warnings " + str(flags[:6]))
    check.check(
        len(pages) == len(HEADINGS) and "??" not in text and "\ufffd" not in text,
        "pages",
    )
    for header, page in zip(HEADINGS, pages, strict=True):
        check.check(header in page and len(page) > 1300, "page " + header)
    fonts = execute("pdffonts", "main.pdf").splitlines()[2:]
    check.check(
        fonts and all(s.split()[-5] == "yes" and "Type 3" not in s for s in fonts),
        "font embedding",
    )
    return (temp / "main.pdf").read_bytes()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_mutually_exclusive_group(required=True)
    for mode in ("check", "from-package", "record", "preview"):
        sub.add_argument("--" + mode, action="store_true")
    cli.add_argument("--render", action="store_true")
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--engine", choices=("tectonic", "pdflatex"), default="tectonic")
    cli.add_argument("--exact", action="store_true")
    args = cli.parse_args()
    check.check(not args.exact or args.from_package, "exact requires from-package")
    verify = {}
    for filename in INPUTS:
        path = HERE / filename
        data = path.read_bytes()
        name = path.relative_to(BASE).as_posix()
        verify[name] = digest(data)
        if args.record:
            earlier = subprocess.check_output(
                ["git", "--no-replace-objects", "show", REV + ":" + name], cwd=BASE
            )
            check.check(data == earlier, "unpublished evidence")
    doc = check.parse((HERE / "bounds.json").read_bytes())
    check.replay(doc)
    source = TEX.read_bytes()
    packed = pack(source) if args.preview or args.record else BUNDLE.read_bytes()
    content = read_archive(packed)
    check.check(content == source, "stale archive")
    verify_source(content, doc)
    new = (
        PDF.read_bytes()
        if args.check
        else compile_pdf(content, args.engine, args.offline, args.render)
    )
    if args.preview:
        return
    if args.exact:
        check.check(PDF.read_bytes() == new, "PDF changed")
    if args.record:
        check.check(
            not any(p.exists() for p in (PDF, BUNDLE, INDEX)), "already recorded"
        )
        for path, data in [(PDF, new), (BUNDLE, packed)]:
            with path.open("xb") as f:
                f.write(data)
    pdf = PDF.read_bytes()
    check.check(
        pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF"), "integrity"
    )
    report = {
        "study_revision": REV,
        "files": verify,
        "source_date_epoch": EPOCH,
        "source": digest(source),
        "archive": digest(packed),
        "pdf": digest(pdf),
        "citations": REFERENCES,
        "pages": len(HEADINGS),
        "status": "ABSTAIN",
        "physical_evidence": False,
        "exclusions": [],
    }
    raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode("ascii")
    if args.record:
        with INDEX.open("xb") as stream:
            stream.write(raw)
    check.check(INDEX.read_bytes() == raw, "paper manifest")
    print("Terrestrial reach", digest(packed), digest(pdf), "ABSTAIN")


if __name__ == "__main__":
    main()
