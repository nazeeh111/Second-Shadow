"""Read closed arrival sets in elapsed microseconds, without the detector."""

from bisect import bisect_right

from .source import need, package, seal

L, R = 3_000_000, 238_000_000


def union(row, counts):
    """Insist on canonical disjoint closed components, including singletons."""
    prev, total = L - 1, 0
    need(isinstance(row, list), "missing interval list")
    for a, b in row:
        need(
            type(a) is int and type(b) is int and prev < a <= b <= R, "closed interval"
        )
        prev = b
        total += b - a
    need(len(row) == counts[0] and total == counts[1], "different span")
    return row


def covers(intervals, a, b):
    i = bisect_right(intervals, [a, R]) - 1
    return i >= 0 and intervals[i][1] >= b


def subset(part, whole):
    need(all(covers(whole, a, b) for a, b in part), "nonnested arrival sets")


def inspect(row):
    zones = row["sets_us"]
    need(seal(package(zones)) == row["zones_sha256"], "different set commitment")
    blank, cells = zones
    union(blank, row["local"][1:])
    last_low = last_high = [[L, R]]
    for (low, high), (lo, hi) in zip(cells, row["coverage"], strict=True):
        union(low, lo)
        union(high, hi)
        subset(low, high)
        subset(low, last_low)
        subset(high, last_high)
        last_low, last_high = low, high
    subset(blank, last_low)
    return zones


def match(row, j, t, zone, near):
    blank, cells = row["sets_us"]
    low, high = cells[j]
    expected = int(covers(high, t, t)) + int(covers(low, t, t))
    need(
        zone == expected and near == covers(blank, t, t), "incorrect paired membership"
    )


def paired(code, control, level, prior):
    """A local hit, once achieved, cannot disappear with more light removed.

    Certified central deficits are positive here. The distant flanks are
    unchanged. An unmatched alarm elsewhere need not obey this nesting.
    """
    if prior is not None:
        before, same, broad = prior
        need(
            control == same and level <= broad and (code != 2 or before == 2),
            "inconsistent paired outcomes",
        )
    return code, control, level


def gaps(parts):
    """Return each component's endpoints with inclusion flags at domain edges."""
    result = []
    x = L
    closed = True
    for a, b in parts:
        if x < a:
            result.append((x, a, closed, False))
        x = b
        closed = False
    if x < R:
        result.append((x, R, closed, True))
    return result
