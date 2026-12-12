"""Pinned HST FGS count stream for a nominal-cadence stress test. No field use."""

import hashlib
import json
import struct
import subprocess
import urllib.request
from base64 import b64decode
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work/fgs"
PHOTOMETRY = WORK / "candidate.fits"
NAME = "F64Y0106M"
SOURCE = "https://science.data.nasa.gov/sites/default/files/2026-06/hst-fgs.fits"
BLOB = "7319b7ac2e23a86df01da1f64c0fd9b8d4f8258f"
MIRROR = "https://raw.githubusercontent.com/OrbitalCommons/fits-test-cases/2b81318e495feda4b0bbdf21dc2cd7831e805180/nasa-samples/HST_FGS.fits"
DIGEST = "1aa50edcfb6aff799098cc809acb25906be0d9b47a01ef86392074fcac4f96d6"
N = 89688
OFFSET = 20160
CADENCE = 0.025
NBYTES = 2540160


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check(data):
    require(
        len(data) == NBYTES and hashlib.sha256(data).hexdigest() == DIGEST,
        "unrecognized FGS data",
    )
    return data


def acquire(source, dest=PHOTOMETRY):
    if dest.exists():
        return check(dest.read_bytes())
    if source == "github":
        # Optional, read-only fallback for registered users of the gh CLI.
        raw = subprocess.check_output(
            ["gh", "api", "repos/OrbitalCommons/fits-test-cases/git/blobs/" + BLOB]
        )
        obj = json.loads(raw)
        require(
            obj["sha"] == BLOB and obj["encoding"] == "base64", "unexpected Git object"
        )
        data = b64decode(obj["content"])
    elif source in ("nasa", "mirror"):
        with urllib.request.urlopen(
            {"nasa": SOURCE, "mirror": MIRROR}[source], timeout=50
        ) as stream:
            data = stream.read(NBYTES + 1)
    else:
        raise FileNotFoundError(
            "no local FGS data. Use --fetch nasa, --fetch mirror or --fetch github"
        )
    check(data)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as out:
        out.write(data)
    return data


def parse(data):
    """Deliberately restricted to this one immutable primary array."""
    check(data)
    header = {}
    for pos in range(0, OFFSET, 80):
        card = data[pos : pos + 80].decode("ascii")
        if card.startswith("END "):
            require((pos // 2880 + 1) * 2880 == OFFSET, "header length")
            break
        if card[8:10] == "= ":
            header[card[:8].strip()] = (
                card[10:].split("/", 1)[0].strip().strip("'").strip()
            )
    else:
        raise ValueError("missing END")
    expected = {
        "SIMPLE": "T",
        "ROOTNAME": NAME,
        "NAXIS": "2",
        "NAXIS1": str(N),
        "NAXIS2": "7",
        "BITPIX": "32",
        "TELESCOP": "HST",
        "INSTRUME": "FGS",
        "TARGNAME": "NGC4151",
        "AASTMODE": "TEST",
        "PASTMODE": "TRANSFER",
        "CALPHOTO": "F",
        "CTYPE1": "SECONDS",
        "GTYPE1": "PMTXA",
        "GTYPE2": "PMTXB",
        "GTYPE3": "PMTYA",
        "GTYPE4": "PMTYB",
    }
    for k, v in expected.items():
        require(header[k] == v, "changed FITS metadata " + k)
    require(
        (float(header["BSCALE"]), float(header["BZERO"]), float(header["CD1_1"]))
        == (1, 0, CADENCE),
        "scaling",
    )
    return [struct.unpack_from(f">{N}i", data, OFFSET + 4 * j * N) for j in range(4)]


def blocks(channels, seconds):
    require(
        len(channels) == 4 and len({len(c) for c in channels}) == 1,
        "incomplete channels",
    )
    size = seconds * 40
    length = len(channels[0])
    segments = {}
    rejected = {}
    for k in range(length // size):
        rows = list(zip(*(c[k * size : (k + 1) * size] for c in channels), strict=True))
        invalid = sum(any(not 0 <= v <= 65535 for v in row) for row in rows)
        sums = list(map(sum, rows))
        zero = sum(v <= 0 for v in sums)
        if invalid or zero:
            rejected[str(k)] = {"out_of_range": invalid, "nonpositive": zero}
        else:
            segments[k] = sums
    return segments, {
        "complete_blocks": length // size,
        "eligible": list(segments),
        "discarded_samples": length % size,
        "rejected": rejected,
    }
