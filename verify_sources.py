"""Rebuild the PDS and Gaia inputs in private temporary storage and test one loss."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PDS = "https://sbnarchive.psi.edu/pds4/non_mission/smallbodiesoccultations_V4_0.zip"
PIN = "751e562971b7f4ba5dd90880c305eef5737c7c173bfad7d66d56d0c50bbfc169"
ESA = "https://cdn.gea.esac.esa.int/Gaia/gdr4/Performance_verification/"
LIMIT = 25 * 1024**2


def check(ok, why):
    if not ok:
        raise ValueError(why)


def obtain(dest, location, pin, fetch):
    target = dest / location
    local = ROOT / location
    check(not local.is_symlink(), "refuse a symlinked archive")
    target.parent.mkdir(exist_ok=True, parents=True)
    if local.exists():
        check(
            local.is_file() and local.stat().st_size <= LIMIT,
            "invalid size or type " + location,
        )
        data = local.read_bytes()
    elif fetch:
        print("Reading", location, "from its public archive", flush=True)
        req = Request(
            fetch,
            headers={
                "User-Agent": "Second-Shadow/1.0 (+https://github.com/nazeeh111/Second-Shadow)"
            },
        )
        with urlopen(req, timeout=180) as r:
            check(r.status == 200 and r.url.startswith("https://"), "incomplete source")
            data = r.read(LIMIT + 1)
    else:
        raise FileNotFoundError(
            location
            + " missing. Add --fetch to obtain the public bytes in temporary storage."
        )
    check(
        0 < len(data) <= LIMIT and hashlib.sha256(data).hexdigest() == pin,
        location
        + " differs from the published digest. Keep the original and review any update separately.",
    )
    with target.open("xb") as f:
        f.write(data)
    print(location, pin, flush=True)


def call(folder, *args):
    return subprocess.check_output([sys.executable, *args], cwd=folder, timeout=1200)


def source(folder, fetch, dataset):
    # Copy the two readers. The archive reader writes files and must not
    # overwrite evidence in a working checkout even on a failed comparison.
    for name in (
        "archive.py",
        "data/archive_protocol.txt",
        "gaia/scales.json",
        "gaia/extract.py",
    ):
        out = folder / name
        out.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / name, out)
    if dataset in ("pds", "both"):
        verify_pds(folder, fetch)
    if dataset in ("gaia", "both"):
        verify_gaia(folder, fetch)


def archive_diagnostics(saved, current):
    """Report changes only on the public development fields, never a raw record."""
    if current == saved:
        return
    print("Rebuilt PDS JSON digest", hashlib.sha256(current).hexdigest(), flush=True)
    a, b = json.loads(saved), json.loads(current)
    before, after = a.pop("development"), b.pop("development")
    check(a == b, "outside the development fits")
    for tag, row in before.items():
        for name, value in row.items():
            result = after[tag][name]
            if result == value:
                continue
            if isinstance(value, dict):
                for kind, expected in value.items():
                    if result[kind] != expected:
                        print(
                            "FIT", tag, name, kind, expected, result[kind], flush=True
                        )
            else:
                print("FIT", tag, name, value, result, flush=True)


def verified_summaries():
    """Reconstruct both known byte streams with one frozen set of archive decisions."""
    original = (ROOT / "data/archive.json").read_bytes()
    check(
        hashlib.sha256(original).hexdigest()
        == "11e1ba171bcdfc2f355076785a1fd9ac80b9dad6e3303fe5ea21f99ca9c6739b",
        "changed published archive summary",
    )
    saved = json.loads(original)
    alternate = json.loads((ROOT / "data/linux-fit.json").read_bytes())
    current = {**saved, "development": alternate}
    linux = (json.dumps(current, indent=2, sort_keys=True) + "\n").encode()
    check(
        hashlib.sha256(linux).hexdigest()
        == "e1bf28fa7c99e0c9b9bfaa98488a10b572f7bbe4fdc930da314abc71b4405901",
        "different Linux development fit",
    )
    return original, linux


def require_archive(body, stdout):
    """Never allow an approximate fit to mask an unrecognized archive product."""
    saved, linux = verified_summaries()
    check(stdout == body, "PDS output mismatch")
    if body == saved:
        return "published"
    if body == linux:
        return "Linux reference"
    archive_diagnostics(saved, body)
    raise ValueError("unrecognized PDS archive.json")


def verify_pds(folder, fetch):
    obtain(folder, "data/pds.zip", PIN, PDS if fetch else None)
    pds = call(folder, "archive.py")
    marker = require_archive((folder / "data/archive.json").read_bytes(), pds)
    for name in ("archive_contacts.csv", "archive.svg"):
        check(
            (folder / "data" / name).read_bytes()
            == (ROOT / "data" / name).read_bytes(),
            "PDS replay differs " + name,
        )
    summary = json.loads(pds)
    check(
        summary["holdout"]["decisions"] == {"ABSTAIN_NO_STRUCTURED_WINDOW": 1227},
        "archive scope",
    )
    print(
        "PDS V4.0 matches contact CSV and SVG with the",
        marker,
        "fit and 1,227 abstentions.",
        flush=True,
    )


def verify_gaia(folder, fetch):
    catalog = json.loads((folder / "gaia/scales.json").read_text())
    for kind in ("PhysModel", "Detections"):
        name = "AstrometricSatellite" + kind
        entry = catalog["sources"][kind]
        url = f"{ESA}{name}/data/{name}.parquet"
        check(entry["url"] == url, "unexpected catalog")
        obtain(folder, f"gaia/{name}.parquet", entry["sha256"], url if fetch else None)
    print(call(folder, "gaia/extract.py", "--check").decode().strip(), flush=True)
    check(not (folder / "gaia/aeolia.json").exists(), "unexpected catalog export")


def check_removal(result):
    check(
        result["field"] == "ABSTAIN" and result["evidence"] == "SIMULATED ONLY",
        "changed field decision",
    )
    check(
        result["ideal_before"] == 0.04 and result["ideal_minimum"] == 9,
        "unexpected hypothetical starting cover",
    )
    check(
        result["ideal_after"]["A-89"] == {"conditional_bound": 1, "gap_km": [-90, -88]},
        "missing gap",
    )
    lost = result["printed_after"]["A-89"]
    check(
        lost["conditional_bound"] == 1
        and lost["replace_with"] == "B-89"
        and lost["restored_bound"] == 0.04,
        "backup did not restore the conditional result",
    )
    print(
        "Ideal simulation, remove A-89, 2 km gap, conditional bound 0.04 to 1. In the printed grid B-89 restores 0.04."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--fetch",
        action="store_true",
        help="download missing inputs, never replace existing data",
    )
    p.add_argument(
        "--dataset",
        choices=("pds", "gaia", "both"),
        default="both",
        help="Which raw archive to verify before running the offline checks",
    )
    option = p.parse_args()
    print(
        "Verifying raw files",
        option.dataset,
        "with Python",
        sys.version.split()[0],
        flush=True,
    )
    if option.dataset != "pds":
        try:
            release = version("duckdb")
        except PackageNotFoundError:
            p.error(
                "Install DuckDB for Gaia or use --dataset pds for the standard library replay. See RUN.md."
            )
        print("DuckDB", release, flush=True)
    # Use the operating system's private scratch space. Synced checkouts can
    # block removal of even an empty directory while preparing metadata.
    with TemporaryDirectory(prefix="second-shadow-") as tmp:
        source(Path(tmp), option.fetch, option.dataset)
    print(call(ROOT, "replay_event.py").decode().strip())
    print(call(ROOT, "checker.py").decode().strip())
    removal = call(ROOT, "attrition.py")
    check(removal == (ROOT / "attrition.json").read_bytes(), "loss replay drift")
    check_removal(json.loads(removal))
    check(
        call(ROOT, "planner.py", "coverage.csv") == (ROOT / "actual.json").read_bytes(),
        "empty return drift",
    )
    print("No observer returns, no exclusion. ABSTAIN.")


if __name__ == "__main__":
    main()
