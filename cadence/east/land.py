"""Reproduce the local public-domain coastline. No web, owner or observer data."""

import argparse
import hashlib
import json
from itertools import pairwise
from pathlib import Path
from struct import iter_unpack, unpack_from

HERE = Path(__file__).resolve().parent
SOURCE = "https://github.com/nvkelso/natural-earth-vector/blob/9380cca83db5f9aef52d5e762765100745f84b27/10m_physical/ne_10m_land.shp"
HASH = "4cad3a49bc75c1a4c2f3d7efae04f2f8e63151c96764b2658effabf524331fa6"
BOX = (111.5, 21.25, 122.5, 26.25)
D = 10**6
OUTPUT = HERE / "land.json"
LIMIT = 3900


def check(x, why):
    if not x:
        raise ValueError(why)


def clipped(data, axis, bound, increasing):
    if not data:
        return []
    out = []
    a = data[-1]
    for b in data:
        inside = b[axis] >= bound if increasing else b[axis] <= bound
        was = a[axis] >= bound if increasing else a[axis] <= bound
        if inside != was:
            t = (bound - a[axis]) / (b[axis] - a[axis])
            y = a[1 - axis] + t * (b[1 - axis] - a[1 - axis])
            out.append((y, bound) if axis else (bound, y))
        if inside:
            out.append(b)
        a = b
    return out


def select(points):
    for k, v in enumerate(BOX):
        points = clipped(points, k % 2, v, k < 2)
    out = []
    for x, y in points:
        pair = (round(D * x), round(D * y))
        if not out or out[-1] != pair:
            out.append(pair)
    if out and out[0] != out[-1]:
        out.append(out[0])
    return out


def curves(raw):
    check(hashlib.sha256(raw).hexdigest() == HASH, "source identity")
    check(
        unpack_from(">i", raw)[0] == 9994
        and unpack_from(">i", raw, 24)[0] * 2 == len(raw)
        and unpack_from("<ii", raw, 28) == (1000, 5),
        "polygon header",
    )
    cursor = 100
    for j in range(1, 12):
        ident, words = unpack_from(">ii", raw, cursor)
        start = cursor + 8
        cursor = start + 2 * words
        typ, _, _, _, _, parts, n = unpack_from("<i4dii", raw, start)
        i = start + 44
        offsets = (*unpack_from(f"<{parts}i", raw, i), n)
        i += parts * 4
        check(
            ident == j and typ == 5 and i + 16 * n == cursor and offsets[0] == 0,
            "polygon record",
        )
        for a, b in pairwise(offsets):
            check(b - a >= 4, "empty ring")
            pts = list(iter_unpack("<dd", raw[i + 16 * a : i + 16 * b]))
            check(pts[0] == pts[-1], "open ring")
            if (
                max(x for x, y in pts) < BOX[0]
                or min(x for x, y in pts) > BOX[2]
                or max(y for x, y in pts) < BOX[1]
                or min(y for x, y in pts) > BOX[3]
            ):
                continue
            ring = select(pts)
            if len(ring) >= 4:
                yield ring
    check(cursor == len(raw), "extra records")


def simplify(ring):
    """Keep vertices until discarded ones fall within LIMIT microdegrees."""
    pending = [(0, len(ring) - 1)]
    keep = {0, len(ring) - 1}
    while pending:
        i, j = pending.pop()
        ax, ay = ring[i]
        dx, dy = ring[j][0] - ax, ring[j][1] - ay
        d = dx**2 + dy**2
        largest = LIMIT**2 * max(1, d)
        hit = None
        for k in range(i + 1, j):
            x, y = ring[k][0] - ax, ring[k][1] - ay
            t = x * dx + y * dy
            if t <= 0:
                err = (x * x + y * y) * max(1, d)
            elif t >= d:
                err = ((x - dx) ** 2 + (y - dy) ** 2) * d
            else:
                err = (x * dy - y * dx) ** 2
            if err > largest:
                largest = err
                hit = k
        if hit is not None:
            keep.add(hit)
            pending.extend(((i, hit), (hit, j)))
    return [ring[k] for k in sorted(keep)]


def where(rings, lon, lat):
    check(BOX[0] < lon < BOX[2] and BOX[1] < lat < BOX[3], "outside map")
    x, y = round(lon * D), round(lat * D)
    winding = 0
    for ring in rings:
        for (a, b), (c, d) in pairwise(ring):
            side = (c - a) * (y - b) - (x - a) * (d - b)
            if (
                side == 0
                and min(a, c) <= x <= max(a, c)
                and min(b, d) <= y <= max(b, d)
            ):
                return "edge"
            if b <= y < d and side > 0:
                winding += 1
            if d <= y < b and side < 0:
                winding -= 1
    return "land" if winding else "water"


def make(raw):
    original = list(curves(raw))
    reduced = [p for ring in original if len(p := simplify(ring)) >= 4]
    obj = {
        "source": SOURCE,
        "sha256": HASH,
        "scale": D,
        "box": BOX,
        "simplification": LIMIT,
        "name": "Natural Earth land 1:10m v5.1.1",
        "rings": reduced,
    }
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "ascii"
    ), original


def read():
    data = json.loads(OUTPUT.read_bytes())
    check(
        data["source"] == SOURCE
        and data["sha256"] == HASH
        and data["scale"] == D
        and tuple(data["box"]) == BOX
        and data["simplification"] == LIMIT,
        "land parameters",
    )
    for ring in data["rings"]:
        check(
            len(ring) >= 4
            and ring[0] == ring[-1]
            and all(
                isinstance(x, int)
                and isinstance(y, int)
                and BOX[0] * D <= x <= BOX[2] * D
                and BOX[1] * D <= y <= BOX[3] * D
                for x, y in ring
            ),
            "land geometry",
        )
    return data["rings"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shp", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    out, original = make(args.shp.read_bytes())
    if args.record:
        with OUTPUT.open("xb") as f:
            f.write(out)
    check(out == OUTPUT.read_bytes(), "different coastline")
    compact = read()
    print(
        len(original),
        len(compact),
        sum(map(len, compact)),
        hashlib.sha256(out).hexdigest(),
    )
    from . import table

    for a in table.grid():
        tag = where(original, a["east_deg"], a["north_deg"])
        print(a["east_deg"], a["north_deg"], tag)
        check(tag == a["mask"], "coast ambiguity")
