"""An exact synthetic exposure integral on the two archived optical grids."""

from array import array
from bisect import bisect_left, bisect_right
from functools import cache
from itertools import accumulate

from . import veto as v
from .source import need

HALF_STEP = 2 * v.STEP  # half-microsecond time units


@cache
def integral(name):
    quantized = v.slopes(name)[0]
    return quantized, tuple(accumulate(quantized, initial=0))


def primitive(profile, t2):
    """Signed integral from zero to t2 in half-microsecond ticks."""
    row, sums = profile
    j, k = divmod(abs(t2), HALF_STEP)
    val = sums[j] * HALF_STEP + row[j] * k if j < len(row) else sums[-1] * HALF_STEP
    return val if t2 >= 0 else -val


def amount(profile, delta, exposure, median, denominator):
    a = primitive(profile, 2 * delta - exposure)
    b = primitive(profile, 2 * delta + exposure)
    return (b - a) * median // (2 * exposure * v.SCALE * denominator)


def inject(t, y, median, port, denominator, center, shift, exposure):
    need(
        port in v.PORTS and denominator in v.FRACTIONS and v.LEFT <= center <= v.RIGHT,
        "wrong cell or center",
    )
    need(
        len(t) == len(y)
        and type(exposure) is int
        and 0 < exposure <= 25000
        and abs(shift) <= 5000
        and type(shift) is type(center) is type(median) is int
        and median > 0,
        "unknown sampling",
    )
    profile = integral(port)
    result = array("q", y)
    first = bisect_left(t, center - 2_000_000 - exposure - shift)
    end = bisect_right(t, center + 2_000_000 + exposure - shift)
    need(first > 0 and end < len(t), "truncated template")
    for j in range(first, end):
        result[j] -= amount(
            profile, t[j] + shift - center, exposure, median, denominator
        )
    return result
