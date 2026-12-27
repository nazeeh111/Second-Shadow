"""One 330 s rehearsal. Closed arrival intervals are in integer microseconds."""

from bisect import bisect_right
from functools import cache
from heapq import heappop, heappush
from itertools import accumulate, pairwise

from dips.sweep import veto
from dips.sweep.source import need

SPAN = 330_000_000
LEFT, RIGHT = 3_000_000, SPAN - 3_000_000
MAX_DELAY = 125_000
BAND = 100_000
OFFSET = 25_000 + 5_000 + 12_500
FAST, SLOW = 108, 98  # percent of the 14.5 km/s input speed
LIGHT = (1, 2, 4)
TEST = (0, 30_000, MAX_DELAY)
STATUS = {
    "field": "ABSTAIN",
    "field_credit": False,
    "measurement_authenticated": False,
    "response_calibrated": False,
    "physical_false_exclusion_rate": None,
}


@cache
def least_drop():
    need(
        SLOW * (2_300_000 - BAND - 17_500 - MAX_DELAY) > 100 * 2_000_000
        and veto.INNER == 2_300_000
        and veto.OUTER == 2_750_000
        and veto.CLOSE == 25_000
        and veto.STEP == 250
        and veto.SCALE == 10**15,
        "incompatible optical or detection model",
    )
    end = FAST * (OFFSET + BAND + MAX_DELAY) // (100 * veto.STEP)
    lo = [veto.slopes(k)[0] for k in ("linux", "macos")]
    # At a knot both the old and the new slope contribute to this minimum.
    result = tuple(accumulate((min(v) for v in zip(*lo, strict=True)), min))
    need(len(result) == 8000 and result[0] > 0, "unrecognized templates")
    return result[: end + 1]


def radius(negative_levels, needed):
    i = bisect_right(negative_levels, -needed) - 1
    if i < 0:
        return -1
    # Include the slope at floor(FAST * (OFFSET + r) / (100 * step)).
    # The last usable integer radius must lie strictly before the next knot.
    return min(BAND + MAX_DELAY, ((i + 1) * 100 * veto.STEP - 1) // FAST - OFFSET)


def bounds(times, flux):
    need(
        len(times) == len(flux)
        and len(times) > 2
        and all(0 < y - x <= 25000 for x, y in pairwise(times)),
        "invalid sampling",
    )
    median = sorted(flux)[(len(times) - 1) // 2]
    need(type(median) is int and median > 0, "nonpositive reference")
    grid = {d: [-(median * u // (d * veto.SCALE)) for u in least_drop()] for d in LIGHT}
    origin = times[0]
    blank = []
    events = {d: [] for d in LIGHT}
    for tag, q in veto.candidates([t - origin for t in times], flux):
        tag += origin
        if q <= 0:
            blank.append(tag)
        if not LEFT - BAND <= tag <= RIGHT + BAND:
            continue
        for d in LIGHT:
            r = radius(grid[d], q)
            if r < 0:
                continue
            a, b = max(LEFT, tag - BAND, tag - r), min(RIGHT, tag + BAND)
            # At lag budget h this tag certifies [a,min(b,c-h)].
            # Do not clip c to the tolerance band before subtracting h.
            if a <= b:
                events[d].append((a, b, tag + r))
    return blank, events


def union(events, h):
    need(type(h) is int and 0 <= h <= MAX_DELAY, "lag outside scope")
    out = []
    for a, b, c in sorted(events):
        b = min(b, c - h)
        if a > b:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def gaps(parts):
    """Complement of finitely many closed intervals, with both endpoint flags."""
    missing = []
    prev = LEFT
    for i, (a, b) in enumerate(parts):
        need(LEFT <= a <= b <= RIGHT and (not i or prev < a), "invalid union")
        if a > prev:
            missing.append([prev, a, i == 0, False])
        prev = b
    if prev < RIGHT:
        missing.append([prev, RIGHT, not parts, True])
    return missing


def limit(events):
    """Largest common h for coverage, capped at 125 ms. None means a gap at zero."""
    if not events:
        return None
    start = sorted(events)
    knots = sorted({LEFT, RIGHT} | {x for a, b, _ in events for x in (a, b)})
    active = []
    i = 0
    best = MAX_DELAY
    for x, y in pairwise(knots):
        while i < len(start) and start[i][0] <= x:
            _, b, c = start[i]
            heappush(active, (-c, b))
            i += 1
        while active and active[0][1] < y:
            heappop(active)
        if not active or -active[0][0] < y:
            return None
        # On the open span (x,y) the eligible tags do not change, and
        # the best c minus time decreases to its infimum at y. Closed
        # endpoints also cover every knot when all spans pass.
        best = min(best, -active[0][0] - y)
    return best


def measure(parts):
    return sum(b - a for a, b in parts)


def coverage(events, declared):
    need(type(declared) is int and 0 <= declared <= MAX_DELAY, "invalid lag")
    cap = limit(events)
    over = 0 if cap is None else (None if cap == MAX_DELAY else cap + 1)
    gap = None
    if over is not None:
        missing = gaps(union(events, over))
        need(missing, "expected an uncovered arrival")
        a, b, _, _ = missing[0]
        gap = {"lag_us": over, "arrival_twice_us": a + b}
    if cap is not None:
        need(union(events, cap) == [[LEFT, RIGHT]], "inconsistent lag boundary")
    samples = {}
    previous = RIGHT - LEFT
    for h in sorted({*TEST, declared}):
        parts = union(events, h)
        missing = gaps(parts)
        certified = measure(parts)
        need(
            certified <= previous
            and certified + sum(b - a for a, b, _, _ in missing) == RIGHT - LEFT
            and (not missing) == (cap is not None and h <= cap),
            "coverage inconsistency",
        )
        previous = certified
        samples[str(h)] = {"certified_us": certified, "gaps": missing}
    return {
        "limit_us": cap,
        "censored": cap == MAX_DELAY,
        "first_failure": gap,
        "samples": samples,
    }


def decision(times, flux, declared):
    blank, sets = bounds(times, flux)
    rows = {str(d): coverage(sets[d], declared) for d in LIGHT}
    good = all(not rows[k]["samples"][str(declared)]["gaps"] for k in ("1", "2"))
    return {
        **STATUS,
        "arrival_us": [LEFT, RIGHT],
        "lag_us": declared,
        "blank_tags_us": blank,
        "fractions_by_denominator": rows,
        "status": (
            "REVIEW BLANK"
            if blank
            else ("CONDITIONAL REHEARSAL PASS" if good else "INCOMPLETE COVERAGE")
        ),
    }
