"""Local LaTeX arguments shared by all three regional print products."""

import os
from pathlib import Path


def command(engine, *, offline=True):
    if engine == "pdflatex":
        return [
            engine,
            "-no-shell-escape",
            "-halt-on-error",
            "-interaction=nonstopmode",
        ]
    if engine != "tectonic":
        raise ValueError("unsupported TeX engine")
    result = [engine, "--keep-logs"]
    if offline:
        result.append("--only-cached")
    if bundle := os.environ.get("SECOND_SHADOW_TEX_BUNDLE"):
        # Resolve before the builder changes to a temporary working directory.
        result.extend(["--bundle", str(Path(bundle).resolve(strict=True))])
    return result
