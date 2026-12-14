"""Audit the exact submission materials without modifying the checked-in paper."""

import argparse
import re
import subprocess
import tarfile
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / ".work" / "paper"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify():
    source = HERE / "aeolia-source.tar.gz"
    raw = HERE / "main.tex"
    pdf = HERE / "aeolia.pdf"
    with tarfile.open(source, mode="r:gz") as stream:
        members = stream.getmembers()
        require(
            len(members) == 1 and members[0].name == "main.tex" and members[0].isfile(),
            "unexpected package content",
        )
        tex = stream.extractfile(members[0]).read()
    require(tex == raw.read_bytes(), "source archive drift")
    require(
        pdf.read_bytes().startswith(b"%PDF-")
        and pdf.read_bytes().rstrip().endswith(b"%%EOF"),
        "incomplete PDF",
    )
    text = tex.decode("utf-8")
    refs = re.findall(r"\\bibitem\{([^{}]+)\}", text)
    cites = {
        k.strip()
        for group in re.findall(r"\\cite\{([^{}]+)\}", text)
        for k in group.split(",")
    }
    require(
        len(refs) == len(set(refs)) == 18 and set(refs) == cites, "mismatched citations"
    )
    require(
        r"\begin{abstract}" in text and r"\author{}" in text,
        "unexpected manuscript metadata",
    )
    for f in [raw, source, pdf]:
        print(sha256(f.read_bytes()).hexdigest(), f.name)
    print(len(refs), "references, all cited")
    return tex


def compile_texlive(source):
    WORK.mkdir(exist_ok=True, parents=True)
    dest = Path(tempfile.mkdtemp(dir=WORK, prefix="texlive-"))
    (dest / "main.tex").write_bytes(source)
    for i in range(3):
        with (dest / f"pass{i}.txt").open("wb") as log:
            subprocess.run(
                [
                    "pdflatex",
                    "-no-shell-escape",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "main.tex",
                ],
                cwd=dest,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
    text = (dest / "main.log").read_text(errors="replace")
    issues = [
        line
        for line in text.splitlines()
        if any(
            key in line
            for key in [
                "Overfull",
                "undefined citations",
                "undefined references",
                "Missing character",
                "LaTeX Warning: Citation",
                "Rerun to get cross-references right",
            ]
        )
    ]
    require(not issues, "\n".join(issues))
    doc = dest / "main.pdf"
    subprocess.run(["pdfinfo", doc], check=True)
    fonts = subprocess.check_output(["pdffonts", doc], text=True)
    print(fonts)
    require("Type 3" not in fonts, "bitmap glyphs")
    content = subprocess.check_output(["pdftotext", "-layout", doc, "-"], text=True)
    pages = content.strip().split("\f")
    for i, page in enumerate(pages, 1):
        print(i, len(page), page.strip().splitlines()[0][:100])
    require(
        len(pages) == 11 and all(len(p) > 2000 for p in pages), "unexpected pagination"
    )
    require("??" not in content and "[18]" in pages[-1], "broken reference")
    print("Extracted-archive compile passed", doc)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--texlive", action="store_true")
    a = p.parse_args()
    content = verify()
    if a.texlive:
        compile_texlive(content)
