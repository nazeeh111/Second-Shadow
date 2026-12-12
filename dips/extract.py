"""Extract specified completed members, checking local-header CRC and size."""

import hashlib
import struct
import sys
import zlib
from pathlib import Path
from statistics import median


def members(f):
    while True:
        a = f.read(30)
        if len(a) < 30 or a[:4] != b"PK\x03\x04":
            break
        _, _, flags, method, _, _, crc, size, us, n, ext = struct.unpack("<4s5H3I2H", a)
        if flags or method not in (8, 0):
            raise ValueError("changed ZIP format")
        name = f.read(n).decode()
        f.seek(ext, 1)
        if name.startswith("data/") and name.endswith(".txt") and name.count("_") == 1:
            raw = f.read(size)
            if len(raw) < size:
                break
            buf = zlib.decompress(raw, -15) if method == 8 else raw
            if len(buf) != us or zlib.crc32(buf) != crc:
                raise ValueError(name)
            yield name.split("/")[1], buf
        else:
            f.seek(size, 1)


def load(lines):
    return [
        tuple(map(float, x.split(b",")[:3]))
        for x in lines
        if b"time" not in x and x.strip() and not x.strip().startswith(b"#")
    ]


if __name__ == "__main__":
    for name, b in members(open(sys.argv[1], "rb")):
        if name in sys.argv[2:]:
            print(name, hashlib.sha256(b).hexdigest())
            Path(name).write_bytes(b)
        if len(sys.argv) == 2:
            try:
                rows = load(b.splitlines())
                dt = median(y[0] - x[0] for x, y in zip(rows, rows[1:]))
                print(
                    name,
                    len(rows),
                    round(dt, 4),
                    round(rows[-1][0] - rows[0][0]),
                    round(median(x[2] for x in rows), 2),
                    round(median(x[1] for x in rows), 2),
                )
            except (ValueError, IndexError):
                print(name, b[:180])
