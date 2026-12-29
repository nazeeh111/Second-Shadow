"""Regenerate observation limits and check an anonymous, single-file TeX bundle."""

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

from . import certify
from .check import check as need

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
BUNDLE = HERE / "separation-source.tar.gz"
PDF = HERE / "separation.pdf"
TEX = HERE / "main.tex"
INDEX = HERE / "paper.json"
REV = "11352b998ae4751acf5315e8d276d57e12e3e371"
STUDY = (
    "https://github.com/nazeeh111/Second-Shadow/tree/"
    + REV
    + "/cadence/east/resolution"
)
EPOCH = 1798502400
REFERENCES = {
    "event": "https://gaiamoons.imcce.fr/occ.php?p=111934",
    "tanga": "https://arxiv.org/abs/2612.04628v1",
    "period": "https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_performance_verification/ssec_dm_astrometric_satellite_detections.html",
    "model": "https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_performance_verification/ssec_dm_astrometric_satellite_phys_model.html",
    "lallemand": "https://arxiv.org/abs/2606.13353",
    "sora": "https://doi.org/10.1093/mnras/stac032",
}
HEADINGS = (
    "What one separation measurement can tell",
    "A sharp bound without a position angle",
    "Choose the image epoch",
    "Which candidate limits the campaign?",
    "A 70 km bound at different times",
    "Checks, assumptions and limits",
)
INPUTS = (
    "limits.json",
    "threshold-plan.md",
    "plan.md",
    "times.json",
    "solve.py",
    "check.py",
    "threshold.py",
    "certify.py",
    "test_threshold.py",
    "test_windows.py",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def mm(x):
    return f"{x // 10**6}.{x % 10**6:06d}"


def verify_source(source, limits):
    text = source.decode("ascii")
    citations = {
        k for group in re.findall(r"\\cite\{([^}]+)\}", text) for k in group.split(",")
    }
    refs = re.findall(
        r"\\bibitem\{(\w+)\}(.+?)(?=\\bibitem|\\end\{thebibliography\})",
        text,
        re.DOTALL,
    )
    need(
        len(refs) == len(REFERENCES) == 6
        and citations == set(REFERENCES) == set(dict(refs))
        and all(REFERENCES[k] in v for k, v in refs),
        "citations",
    )
    need(
        REV in text
        and r"pdfauthor={}" in text
        and r"\begin{abstract}" in text
        and not re.search(
            r"\\(input|include|includegraphics|bibliography|write18)\b", text
        ),
        "scope or external asset",
    )
    lines = []
    for name, table in limits["limits_by_extra_gap_m"].items():
        for key, row in table.items():
            gap = "0 km" if key == "0" else "1.6 km"
            val = "--".join(map(mm, row["infimum_mm"]))
            epoch = row["witness_UTC"][11:19]
            labels = len(row["compatible_at_threshold"])
            lines.append(
                f"{name.title()} & {gap} & {val} & {epoch} & {labels} " + r"\\"
            )
    seen = [
        " ".join(line.split())
        for line in text.splitlines()
        if line.startswith(("Central &", "Expanded &"))
    ]
    need(lines == seen, "threshold table")
    tables = json.loads((HERE / "times.json").read_bytes())["runs"]
    nominal, stress = [
        tables[tag]["70"]["1600"]["groups"] for tag in ("central", "expanded")
    ]
    bars = []
    hand = []
    for i, (key, label) in enumerate(
        (
            ("GM2.1 only", "GM2.1 alone"),
            ("small GaiaMoons", "All small GM labels"),
            ("DR4", "All DR4 labels"),
            ("all", "All labels"),
        )
    ):
        a = nominal[key]["windows"]
        b = stress[key]["windows"]
        display = b[0][2][11:19] + "--" + b[0][3][11:19] if b else "None"
        hand.append(f"{label} & {len(a)} & {len(b)} & {display} " + r"\\")
        for x, y, _, _ in b:
            bars.append(
                (f"{77 + x / 360:.3f}", str(83 - 24 * i), f"{(y - x) / 360:.3f}")
            )
    need(
        re.findall(r"\\window\{([0-9.]+)\}\{([0-9]+)\}\{([0-9.]+)\}", text) == bars,
        "figure markers",
    )
    need(all(s in text.splitlines() for s in hand), "window table")
    need(
        "No moon model is excluded." in text
        and "inside the test interval at the same observer" in text,
        "decision or contact scope",
    )


def read_archive(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as a:
        need(a.getnames() == ["main.tex"], "archive inventory")
        item = a.getmembers()[0]
        need(item.isfile() and item.size < 65536, "member type or size")
        return a.extractfile(item).read()


def compile_pdf(content, engine, offline, render):
    base = BASE / ".work/dec28/resolution/paper"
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
        need(p.returncode == 0, output[-1700:])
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
        need(len(list(temp.glob("page-*.png"))) == len(pages), "preview count")
    need(not flags, "log warnings " + str(flags[:6]))
    need(
        len(pages) == len(HEADINGS) and "??" not in text and "\ufffd" not in text,
        "pages",
    )
    for header, page in zip(HEADINGS, pages, strict=True):
        need(header in page and len(page) > 1300, "page " + header)
    fonts = execute("pdffonts", "main.pdf").splitlines()[2:]
    need(
        fonts and all(s.split()[-5] == "yes" and "Type 3" not in s for s in fonts),
        "font embedding",
    )
    links = execute("pdfinfo", "-url", "main.pdf")
    need(all(url in links for url in (*REFERENCES.values(), STUDY)), "PDF links")
    for table in json.loads((HERE / "limits.json").read_bytes())[
        "limits_by_extra_gap_m"
    ].values():
        for row in table.values():
            need(
                all(mm(v) in text for v in row["infimum_mm"]), "missing printed cutoff"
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
    need(not args.exact or args.from_package, "exact requires from-package")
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
            need(data == earlier, "unpublished evidence")
    limits = (HERE / "limits.json").read_bytes()
    certify.verify(limits)
    doc = json.loads(limits)
    source = TEX.read_bytes()
    packed = pack(source) if args.preview or args.record else BUNDLE.read_bytes()
    content = read_archive(packed)
    need(content == source, "stale archive")
    verify_source(content, doc)
    new = (
        PDF.read_bytes()
        if args.check
        else compile_pdf(content, args.engine, args.offline, args.render)
    )
    if args.preview:
        return
    if args.exact:
        need(PDF.read_bytes() == new, "PDF changed")
    if args.record:
        need(not any(p.exists() for p in (PDF, BUNDLE, INDEX)), "already recorded")
        for path, data in [(PDF, new), (BUNDLE, packed)]:
            with path.open("xb") as f:
                f.write(data)
    pdf = PDF.read_bytes()
    need(pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF"), "integrity")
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
    need(INDEX.read_bytes() == raw, "paper manifest")
    print("Separation thresholds", digest(packed), digest(pdf), "ABSTAIN")


if __name__ == "__main__":
    main()
