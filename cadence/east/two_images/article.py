"""Build and check the archived source of the two-image study."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from math import cos, tau
from pathlib import Path

from field.typeset import command
from paper.build import pack

from ..resolution.article import read_archive
from . import audit, check
from .check import require as need

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
BUNDLE = HERE / "positions-source.tar.gz"
PDF = HERE / "positions.pdf"
TEX = HERE / "main.tex"
INDEX = HERE / "paper.json"
REV = "a8a920fd76c991b3512eb82012d828291784777b"
STUDY = (
    "https://github.com/nazeeh111/Second-Shadow/tree/"
    + REV
    + "/cadence/east/two_images"
)
EPOCH = 1798502400
REFERENCES = {
    "event": "https://gaiamoons.imcce.fr/occ.php?p=111934",
    "tanga": "https://arxiv.org/abs/2612.04628v1",
    "period": "https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_performance_verification/ssec_dm_astrometric_satellite_detections.html",
    "model": "https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_performance_verification/ssec_dm_astrometric_satellite_phys_model.html",
    "lallemand": "https://arxiv.org/abs/2606.13353",
    "recovery": "https://doi.org/10.1137/20M1328476",
    "buie": "https://doi.org/10.3847/1538-3881/ab6ced",
}
HEADINGS = (
    "Two signed positions before",
    "Which motions must a prediction cover?",
    "An exact worst error with uncertain period",
    "Bounding the optimum at each minute",
    "Two orbits with identical measurements",
    "What changes after receiving particular values?",
    "Mean coverage and the cost of a station loss",
)
INPUTS = [
    "README.md",
    "__init__.py",
    "array.json",
    "array.py",
    "audit.py",
    "check.py",
    "menu.csv",
    "planes.json",
    "proof.md",
    "report.json",
    "search.py",
    "signed.json",
    "signed.py",
    "test_design.py",
    "plan.md",
    "array-plan.md",
    "followup.md",
]
PRINTED = (
    "1.86559735",
    "1.86559737",
    "1.86558075",
    "2.70367070",
    "2.70367072",
    "8.332441",
    "9.529852",
    "443.781",
    "443.782",
    "99.7697",
    "99.7652",
    "16.9961",
    "2.0945285",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_source(source, report, signed, layout):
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
        len(refs) == len(REFERENCES) == 7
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
    need(
        r"\newcommand{\rev}{" + REV + "}" in text
        and r"\frac" in text
        and r"\diamond" in text
        and "No satellite is excluded." in text
        and "3376075917951396096" in text
        and r"at most 5\% for" in text
        and "clouded recording gives no negative evidence." in text
        and "simulated coordinates" in text,
        "scope",
    )
    panel = report["panels"]["restricted"]

    def result(k, w):
        row = panel[str(w)][k]
        return f"{row['per_image_mm'] // 1000:,} m at {row['earlier_utc'][11:19]}"

    for title, key in (
        ("Constant velocity", "velocity"),
        ("Period fixed at 14.5 h", "fixed"),
        ("Optimized affine", "affine"),
    ):
        expected = title + " & " + result(key, 3) + " & " + result(key, 4) + r"\\"
        need(text.splitlines().count(expected) == 1, "precision table")
    for w in (3, 4):
        row = panel[str(w)]["affine"]
        for v in row["headroom_ticks"]:
            need(f"{v / 10**8:.8f}" in text, "optimum")
    a = panel["3"]["affine"]
    for v in (a["lambda_e15"], a["d_e15"]):
        need(f"0.{v:015d}" in text, "coefficient")
    need(f"{a['next_upper_ticks'] / 10**8:.8f}" in text, "runner-up")
    limits = signed["equal"]["max_separate_mm"]
    need(all(f"{v / 1000:.3f}" in text for v in limits), "conditional precision")
    for row in signed["ambiguity_GM1.2"]:
        need(f"{row['minimum_gap_mm'][0] / 10**6:.6f}" in text, "ambiguity")
    for row, band in zip(
        signed["restricted"]["alternatives"], layout["design_outer_mm"], strict=True
    ):
        for v in [*row["readings_mm"], band[0] - 10**6, band[1] + 10**6]:
            need(f"{v / 10**6:.6f}" in text, "signed example")
    need(
        layout["budgets"]["6"]["minimax"]["positions_km"]
        == [-90, -88, -86, 68, 69, 71],
        "stations",
    )
    need(
        re.findall(r"\\core\{(\d+)\}\{(\d+)\}\{\$([+-]\d+)\$\}", text)
        == [
            ("10", "24", "-90"),
            ("62", "24", "-88"),
            ("114", "24", "-86"),
            ("270", "24", "+69"),
            ("322", "24", "+71"),
            ("244", "43", "+68"),
        ],
        "array figure",
    )
    for base, x, band in zip(
        (-91, 66), (10, 218), layout["design_outer_mm"], strict=True
    ):
        left = x + 26 * (band[0] / 1e6 - 1 - base)
        width = 26 * (2 + (band[1] - band[0]) / 1e6)
        need(
            (
                "\\put{PLACE}{\\color{rust}\\rule{WIDTHpt}{5pt}}".replace(
                    "{PLACE}", f"({left:.3f},14)"
                ).replace("WIDTH", f"{width:.3f}")
            )
            in text,
            "bar",
        )
    for name, kind, n in (
        ("minimax", "mean_hit", 5),
        ("Arrokoth_adaptation", "mean_hit", 5),
        ("uniform", "mean_hit", 5),
        ("minimax", "mean_two", 6),
    ):
        score = check.F(layout["budgets"][str(n)][name][kind])
        need(rf"{100 * float(score):.4f}\%" in text, "comparison")
    need(all(value in text for value in PRINTED), "printed values")
    dots = re.findall(r"\\(joint|fast|slow)\{([0-9.]+)\}\{([0-9.]+)\}", text)
    targets = []
    for minute in range(31):
        x = f"{45 + 11.5 * minute:.3f}"
        if minute in (15, 30):
            targets.append(("joint", x, "102.000"))
            continue
        for key, period in (("slow", 60588), ("fast", 44100)):
            angle = tau / period
            y = 1080 * cos(angle * (60 * minute - 1350)) / cos(angle * 450)
            targets.append((key, x, f"{28 + 3.7 * (y - 1060):.3f}"))
    need(dots == targets, "ambiguity figure")


def compile_pdf(content, engine, offline, render):
    base = BASE / ".work/dec29/two-images/print"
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
    need(all(v in text for v in PRINTED), "printed numbers")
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
    report, menu = check.verify(check.read())
    need(
        report == (HERE / "report.json").read_bytes()
        and menu == (HERE / "menu.csv").read_bytes(),
        "inputs",
    )
    audit.run()
    data = [
        json.loads((HERE / (k + ".json")).read_bytes())
        for k in ("report", "signed", "array")
    ]
    source = TEX.read_bytes()
    packed = pack(source) if args.preview or args.record else BUNDLE.read_bytes()
    content = read_archive(packed)
    need(content == source, "stale archive")
    verify_source(content, *data)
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
    print("Two-image study", digest(packed), digest(pdf), "ABSTAIN")


if __name__ == "__main__":
    main()
