"""Compare both original Linux artifacts to a separate ARM replay.

The archives may expire. Only the initial recovery reads these ZIP files.
The saved response digests remain checkable independently of the service.
"""

import argparse
import base64
import hashlib
import io
import struct
import zipfile
import zlib
from pathlib import Path

from . import audit, measure

ARM = "cde5f22240699b2e792096cfbef183ed0b7ff28e36329c146215c27a43cd0310"
APPLE = audit.HERE / "positions-macos.b64"
FILES = {
    17099768960: "8065dba33b1e2e3375076d8a27c67355e44b35588c19e99c6b33f3f983c056c7",
    17102657923: "1514953ca8d36e5149bf7d54b4c40a5965a59bc796a856db46823d0dbefdfb2f",
}


def verify_archive(folder, key):
    body = (folder / (str(key) + ".zip")).read_bytes()
    audit.need(hashlib.sha256(body).hexdigest() == FILES[key], "artifact checksum")
    with zipfile.ZipFile(io.BytesIO(body)) as arc:
        paths = [k for k in arc.namelist() if k.split("/")[-1] == "positions.b64"]
        audit.need(len(paths) == 1, "ambiguous positions")
        buf = arc.read(paths[0])
    return audit.decode(buf)


def different(linux, apple):
    result = []
    for j, (a, b) in enumerate(zip(linux, apple, strict=True)):
        if a != b:
            result.append([j, list(a), list(b)])
    return result


def write_chunks(label, raw):
    # These are only public fit indices or values of a synthetic optical model.
    data = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    print("PROOF", label, len(data), hashlib.sha256(raw).hexdigest())
    for i in range(0, len(data), 1600):
        print("CHUNK", label, i, data[i : i + 1600])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path)
    p.add_argument("--profile", action="store_true")
    args = p.parse_args()
    raw = measure.decode(APPLE.read_bytes())
    audit.need(audit.digest(raw) == ARM, "unidentified alternate record")
    apple = list(measure.ROW.iter_unpack(raw))
    if args.archives:
        first, second = [verify_archive(args.archives, k) for k in FILES]
        audit.need(first == second, "nonreproducible original")
    else:
        first = audit.decode((audit.HERE / "positions.b64").read_bytes())
    delta = different(first, apple)
    print("Linux versus ARM. Distinct rows", len(delta), "of", len(first))
    write_chunks("support", audit.render(delta))
    if args.profile:
        from .motion import profile

        with profile() as curve:
            audit.need(curve.rate == 4000 and len(curve.data) == 8001, "profile size")
            write_chunks("optics", struct.pack("<8001d", *curve.data))


if __name__ == "__main__":
    main()
