"""Audit the exact submission materials without modifying the checked-in paper."""

import argparse
import re
import subprocess
import tarfile
import tempfile
import unicodedata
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
        len(refs) == len(set(refs)) == 19 and set(refs) == cites, "mismatched citations"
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
    inspect_pdf(source, dest / "main.pdf")
    print("Extracted-archive compile passed", dest / "main.pdf")


def inspect_pdf(source, doc):
    """The manuscript assigns one numbered question to each page."""
    subprocess.run(["pdfinfo", doc], check=True)
    fonts = subprocess.check_output(["pdffonts", doc], text=True)
    print(fonts)
    require("Type 3" not in fonts, "bitmap glyphs")
    content = subprocess.check_output(["pdftotext", "-layout", doc, "-"], text=True)
    pages = content.strip().split("\f")
    check_pages(source, pages)


def check_pages(source, pages):
    def normalize(value):
        return " ".join(unicodedata.normalize("NFKC", value).split())

    sections = re.findall(r"^\\section\{([^{}]+)\}", source.decode(), re.MULTILINE)
    sizes = [len(p.strip()) for p in pages]
    require(
        len(sections) == 1 + len(re.findall(rb"^\\newpage$", source, re.MULTILINE))
        and len(pages) == len(sections)
        and min(sizes) > 2000,
        f"expected one page per section ({len(sections)}), got lengths {sizes}",
    )
    for i, (section, page) in enumerate(zip(sections, pages), 1):
        title = normalize(section.replace(r"\%", "%"))
        require(f"{i} {title}" in normalize(page), f"missing section {i} on page {i}")
        print(i, len(page), title)
    count = len(re.findall(rb"\\bibitem\{[^{}]+\}", source))
    require(
        all("??" not in page for page in pages)
        and all(f"[{i}]" in pages[-1] for i in range(1, count + 1)),
        "broken reference",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--texlive", action="store_true")
    p.add_argument("--inspect-pdf", action="store_true")
    a = p.parse_args()
    content = verify()
    if a.inspect_pdf:
        inspect_pdf(content, HERE / "aeolia.pdf")
    if a.texlive:
        compile_texlive(content)
