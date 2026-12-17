"""Build the standalone source archive and compile what that archive contains.

Run 'python3 paper/build.py' from a checkout with pdfLaTeX or Tectonic.
For offline Tectonic builds use --offline with a populated TeX cache.
"""

import argparse
import gzip
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent / ".work" / "paper"


def pack(source):
    """Keep the tarball stable across checkouts and exclude local metadata."""
    archive = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=archive, mode="wb", mtime=0) as stream,
        tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        member = tarfile.TarInfo("main.tex")
        member.size = len(source)
        tar.addfile(member, io.BytesIO(source))
    return archive.getvalue()


def compile_bundle(bundle, dest, engine, offline):
    with tarfile.open(fileobj=io.BytesIO(bundle), mode="r:gz") as archive:
        if archive.getnames() != ["main.tex"]:
            raise ValueError("Unexpected source archive contents")
        extracted = archive.extractfile("main.tex").read()
        if extracted != (ROOT / "main.tex").read_bytes():
            raise ValueError("Source archive does not match manuscript")
        (dest / "main.tex").write_bytes(extracted)
    # Pin PDF metadata for byte comparison. Forecast dates come from Git.
    env = {
        **os.environ,
        "SOURCE_DATE_EPOCH": "1797465600",
        "FORCE_SOURCE_DATE": "1",
        "TZ": "UTC",
    }
    if engine == "pdflatex":
        cmd = [engine, "-interaction=nonstopmode", "-halt-on-error", "main.tex"]
        for _ in range(3):
            subprocess.run(cmd, cwd=dest, env=env, check=True)
    else:
        cmd = [engine, "--keep-logs"]
        if bundle_path := env.get("SECOND_SHADOW_TEX_BUNDLE"):
            cmd.extend(["--bundle", str(Path(bundle_path).resolve())])
        if offline:
            cmd.append("--only-cached")
        subprocess.run(cmd + ["main.tex"], cwd=dest, env=env, check=True)
    log = (dest / "main.log").read_text(errors="replace")
    issues = re.findall(
        r"^.*(?:Overfull \\[hv]box|undefined (?:references|citations)|"
        r"Missing character|LaTeX Warning: (?:Citation|Reference)|"
        r"Rerun to get cross-references right).*$",
        log,
        re.MULTILINE,
    )
    if issues:
        raise ValueError("\n".join(issues))
    pdf = (dest / "main.pdf").read_bytes()
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        raise ValueError("Incomplete PDF")
    return pdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("pdflatex", "tectonic"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    engine = args.engine or ("pdflatex" if shutil.which("pdflatex") else "tectonic")
    if not shutil.which(engine):
        parser.error("Install pdfLaTeX or Tectonic to build the paper")
    WORK.mkdir(parents=True, exist_ok=True)
    bundle = pack((ROOT / "main.tex").read_bytes())
    # Preserve the build log. A fresh directory keeps stale TeX auxiliaries out.
    build = Path(tempfile.mkdtemp(prefix="build-", dir=WORK))
    pdf = compile_bundle(bundle, build, engine, args.offline)
    (ROOT / "aeolia-source.tar.gz").write_bytes(bundle)
    (ROOT / "aeolia.pdf").write_bytes(pdf)
    print(f"Built aeolia.pdf from aeolia-source.tar.gz with {engine}")
    print("Compiler log at", build / "main.log")


if __name__ == "__main__":
    main()
