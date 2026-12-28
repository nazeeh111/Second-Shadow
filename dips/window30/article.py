"""Bind the numerical note to both deposited experiments and compile its tarball."""

import argparse
import io
import os
import re
import subprocess
import tarfile
import tempfile
import unicodedata
from pathlib import Path

from field.typeset import command
from paper.build import pack

from . import audit, diagnostic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEX = HERE / "main.tex"
ARCHIVE = HERE / "delay-source.tar.gz"
PDF = HERE / "delay.pdf"
MANIFEST = HERE / "article.json"
HEADS = (
    "How much response delay",
    "A continuous arrival test",
    "What the blinded detector",
    "What to measure before",
)
SOURCES = {
    "ctio": "https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/"
    "uranus_occ_support/document/user_guide/earth-based-uranus-stellar-occultation-user-guide.pdf",
    "nasa": "https://science.data.nasa.gov/fits/sample-files",
    "stsci": "https://hst-docs.stsci.edu/fgsdhb/chapter-2-fgs-data-products/2-1-engineering-telemetry-data",
    "cp": "https://doi.org/10.1093/biomet/26.4.404",
}
EPOCH = 1798416000


def require(ok, label):
    if not ok:
        raise ValueError(label)


def extract(raw):
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        require(tar.getnames() == ["main.tex"], "extra or missing source")
        member = tar.getmember("main.tex")
        require(member.isfile() and member.size < 64000, "source type or size")
        tex = tar.extractfile(member).read()
        require(tex == TEX.read_bytes(), "archive differs from source")
        return tex


def references(tex):
    keys = re.findall(r"\\bibitem\{([^}]+)\}", tex)
    used = {k for v in re.findall(r"\\cite\{([^}]+)\}", tex) for k in v.split(",")}
    require(keys == list(SOURCES) and used == set(keys), "bibliography")
    for key, url in SOURCES.items():
        item = tex.split(r"\bibitem{" + key + "}")[1].split(r"\bibitem")[0]
        require(url in item, "changed reference")
    for rev in (
        "7c0de1534b88302e4326a3f63851c87b1e9dce25",
        "ad1a1534fd47837a2a98f0de4d6f3cca114cf8da",
        "e4a67f7e59a02390148d24c2b36aad8a83f44788",
    ):
        require(r"\code{" + rev + "}" in tex, "missing provenance")


def rows(tex):
    result = []
    for table in tex.split(r"\begin{tabular}")[1:]:
        body = table.split(r"\end{tabular}")[0].split(r"\midrule")[1]
        result.append(
            [
                [c.strip() for c in line.strip()[:-2].split("&")]
                for line in body.splitlines()
                if line.endswith(r"\\")
            ]
        )
    require(len(result) == 2, "table count")
    return result


def verify(tex):
    references(tex)
    empirical = {}
    expected = [[], []]
    for name in ("ctio", "fgs"):
        doc = audit.decode((HERE / (name + ".json.z")).read_bytes())
        empirical[name] = diagnostic.diagnostic(name, doc)
        for b in doc["inputs"]["eligible"]:
            screen = doc["windows"][str(b)]["screen"]
            levels = screen["fractions_by_denominator"]
            require(
                levels["1"]["censored"] and levels["4"]["limit_us"] is None,
                "full or quarter limit",
            )
            half = levels["2"]
            cap = half["limit_us"]
            text = "none" if cap is None else f"{cap // 1000}.{cap % 1000:03d} ms"
            if half["censored"]:
                text = r"\(\ge125\) ms"
            elif cap is not None:
                first = half["first_failure"]
                at = first["arrival_twice_us"]
                require(
                    f"{at / 2e6:.7f}" in tex
                    and f"{(cap + 1) / 1000:.3f}" in tex
                    and at % 2 == 1,
                    "missing arrival witness",
                )
            sample = half["samples"]["125000"]
            lost = 324000000 - sample["certified_us"]
            expected[0].append(
                [
                    f"{name.upper()} {b}",
                    str(len(screen["blank_tags_us"])),
                    text,
                    str(len(sample["gaps"])),
                    f"{lost // 1000000}.{lost % 1000000:06d}",
                ]
            )
        for d, label in ((1, "Full"), (2, "Half"), (4, "Quarter")):
            cells = [name.upper() if d == 1 else "", label]
            for h in (0, 125000):
                group = [
                    r for r in doc["results"]
                    if (r["lag_us"], r["denominator"]) == (h, d)
                ]
                require(len(group) == 4, "condition count")
                hits = [r["matched"] for r in group]
                cells.append("--".join(map(str, sorted({min(hits), max(hits)}))))
            p = min(r["lower_ppm"] for r in group)
            cells.append(f"{p // 10000}.{p % 10000:04d}" + r"\%")
            expected[1].append(cells)
    require(rows(tex) == expected, "table differs from deposits")
    detail = empirical["ctio"]
    require(
        detail["grid_check"] == {
            "grid": 324000001,
            "rows": [[626626, 341, 32, 244354, 2], [659626, 339, 13, 138240, 0]],
            "avoid_ppm_floor": 669018,
        }
        and detail["by_block"] == {"0": 344, "626626": 341, "659626": 339}
        and "(1-244354/N)^{341}(1-138240/N)^{339}=0.669018" in tex,
        "sampled gap probability",
    )
    for h, n in ((0, 996), (125000, 992)):
        require(
            [2, h, "no_prior", n, n, 1001] in detail["by_condition"]
            and [2, h, "quiet", 680, 680, 680] in detail["by_condition"],
            "post hoc groups",
        )
    require(
        all(row[3:] == [23, 23, 23] for row in detail["by_condition"] if row[2] == "prior")
        and "996 times at zero delay and 992 times" in tex and "680 of 680" in tex,
        "conditional counts",
    )
    return empirical


def compile_pdf(source, engine, render):
    work = ROOT / ".work/window30/typeset"
    work.mkdir(exist_ok=True, parents=True)
    dest = Path(tempfile.mkdtemp(dir=work, prefix="bundle-"))
    print(dest.relative_to(ROOT), flush=True)
    (dest / "main.tex").write_bytes(source)
    env = {**os.environ, "SOURCE_DATE_EPOCH": str(EPOCH), "FORCE_SOURCE_DATE": "1", "TZ": "UTC"}

    def run(*args):
        result = subprocess.run(
            args, cwd=dest, timeout=900, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        text = result.stdout.decode(errors="replace")
        require(result.returncode == 0, text[-1700:])
        return text

    for _ in range(3 if engine == "pdflatex" else 1):
        run(*command(engine, offline=True), "main.tex")
    log = (dest / "main.log").read_text(errors="replace")
    errors = [
        line for line in log.splitlines()
        if re.search(
            "Overfull|Missing character|LaTeX Error|undefined (references|citations)|"
            "Warning: (Citation|Reference)|multiply defined|Rerun to get|Token not allowed", line
        )
    ]
    require(not errors, "log warnings " + str(errors[:5]))
    text = unicodedata.normalize("NFKC", run("pdftotext", "-layout", "main.pdf", "-"))
    pages = [p.strip() for p in text.split("\f") if p.strip()]
    require(len(pages) == len(HEADS) and "??" not in text and "\ufffd" not in text, "page flow")
    for heading, content in zip(HEADS, pages, strict=True):
        require(heading in content and len(content) > 2000, "page content " + heading)
    require(
        all(x in text for x in ("81.619", "96.295", "0.669018", "992", "680", "49,156")),
        "missing typeset values",
    )
    fonts = run("pdffonts", "main.pdf").splitlines()[2:]
    require(fonts and all(f.split()[-5] == "yes" and "Type 3" not in f for f in fonts), "fonts")
    if render:
        run("pdftoppm", "-scale-to", "1320", "-png", "main.pdf", "page")
        require(len(list(dest.glob("page-*.png"))) == len(pages), "rendering")
    print("Rendered lengths", list(map(len, pages)), flush=True)
    return (dest / "main.pdf").read_bytes()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--record", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--from-package", action="store_true")
    ap.add_argument("--engine", choices=("tectonic", "pdflatex"), default="tectonic")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--exact", action="store_true")
    args = ap.parse_args()
    require(not args.exact or args.from_package, "compare a fresh build")
    if args.record:
        require(not any(p.exists() for p in (ARCHIVE, PDF, MANIFEST)), "existing note")
    raw = pack(TEX.read_bytes()) if args.record else ARCHIVE.read_bytes()
    source = extract(raw)
    diagnostics = verify(source.decode("ascii"))
    if not args.check:
        preview = compile_pdf(source, args.engine, args.render)
    original = preview if args.record else PDF.read_bytes()
    require(original.startswith(b"%PDF-") and original.rstrip().endswith(b"%%EOF"), "PDF")
    if args.exact:
        require(original == preview, "new rendering differs")
    report = audit.packed({
        "canonical_receipts": audit.DEPOSIT,
        "source_date_epoch": EPOCH,
        "source": audit.digest(source),
        "bundle": audit.digest(raw),
        "pdf": audit.digest(original),
        "citations": SOURCES,
        "pages": len(HEADS),
        "post_hoc": diagnostics,
        "decision": "ABSTAIN",
        "physical_evidence": False,
    })
    if args.record:
        for p, data in ((ARCHIVE, raw), (PDF, original), (MANIFEST, report)):
            with p.open("xb") as stream:
                stream.write(data)
    require(MANIFEST.read_bytes() == report, "paper record changed")
    print("Verified delay study", audit.digest(raw), audit.digest(original))


if __name__ == "__main__":
    main()
