"""Geometry and placement law for the paired-dip diagnostic, in microseconds."""

import hashlib
import itertools
import random
import sys
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from dips.disc import optics
from dips.forty import telemetry

from .peaks import HERE, ROOT, WORK, require

SEED = 39620261217
DRAWS = 1024
BLOCKS = (2, 6)
N = 9640
STEP = 25000
HALF = 12500
PRIMARY = 1358621
MOON = 131261
GAPS = (
    -300000,
    -100000,
    0,
    12500,
    25000,
    37500,
    50000,
    100000,
    250000,
    1000000,
    4000000,
)
# Denominator of the fraction of light that disappears.
FRACTIONS = (1, 2)
CELLS = tuple(itertools.product(("geometric", "optical"), FRACTIONS, (-1, 1), GAPS))
CLOCK = tuple(STEP * i for i in range(N))
TOTAL = 2 + DRAWS * (2 + len(CELLS))
SOURCE = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dips/forty/telemetry.py": "6a39eacddd81f60672945da56c48527501bd06c2092a248c8f779a7a0379b31a",
    "dips/disc/optics.py": "65e03178a2955f4f3788afdd6ec83d944b2999c326bf48f1b54ce95f9052b5c9",
    "dips/disc/field.c": "c4d0a44f4bb4fda4018323f5c59850864c38d55fc8e0f18680c20a65b1b081eb",
    "dips/detector.py": "fcbddd851d9581dae7544d1e57c842828f6fd42b2952fcb1e2f1b978f4406d88",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def roots():
    for name, checksum in SOURCE.items():
        require(digest((ROOT / name).read_bytes()) == checksum, "frozen input " + name)
    return {
        k: digest((HERE / k).read_bytes())
        for k in ("plan.md", "boxes.c", "peaks.py", "motion.py", "measure.py")
    }


def traces(fetch=None):
    raw = telemetry.acquire(fetch)
    selected, meta = telemetry.blocks(telemetry.parse(raw), 241)
    require(
        tuple(selected) == BLOCKS and meta["complete_blocks"] == 9,
        "wrong recorded windows",
    )
    out = {}
    for k, counts in selected.items():
        norm = median(counts)
        out[k] = [x / norm for x in counts]
    return out


@contextmanager
def profile():
    # Never modify the existing diffraction tables or inputs.
    WORK.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="ss-optics-", ignore_cleanup_errors=True) as temp:
        cached = optics.WORK
        try:
            optics.WORK = Path(temp)
            optics.build()
            yield optics.read(2)[1][1.0]
        finally:
            optics.WORK = cached


def schedule():
    require(
        sys.version_info[:2] == (3, 14),
        "replay the registered random generator with Python 3.14",
    )
    rng = random.Random(SEED)
    rows = [
        (rng.choice(BLOCKS), rng.randrange(10_000_000, 231_000_000))
        for _ in range(DRAWS)
    ]
    order = list(range(TOTAL))
    rng.shuffle(order)
    return rows, order


def layout(center, direction, gap):
    other = center + direction * (PRIMARY + MOON + gap)
    if direction < 0:
        return other, other + MOON, center - PRIMARY
    return other, center + PRIMARY, other - MOON


def overlap(a, b, c, d):
    return max(0, min(b, d) - max(a, c))


def loss(t, p, m=None, curve=None):
    """The geometrical primary eclipses the same light as the smaller body."""
    a, b = t - HALF, t + HALF
    l, r = p - PRIMARY, p + PRIMARY
    primary = overlap(a, b, l, r)
    if m is None or primary == STEP:
        return primary / STEP
    if curve is None:
        left, right = m - MOON, m + MOON
        return (
            primary
            + overlap(a, b, left, right)
            - overlap(max(a, left), min(b, right), l, r)
        ) / STEP

    def light(x, y):
        if x >= y:
            return 0.0
        return curve.primitive((y - m) / 1e6) - curve.primitive((x - m) / 1e6)

    return (primary / 1e6 + light(a, min(b, l)) + light(max(a, r), b)) / (STEP / 1e6)


def inject(y, p, denominator, m=None, curve=None):
    out = y.copy()
    scale = optics.DEPTH / denominator
    lo, hi = p - PRIMARY - HALF, p + PRIMARY + HALF
    if m is not None:
        radius = MOON + HALF if curve is None else 2100000
        lo = min(lo, m - radius)
        hi = max(hi, m + radius)
    require(0 <= lo <= hi < CLOCK[-1], "trial near edge")
    for k in range((lo + STEP - 1) // STEP, hi // STEP + 1):
        out[k] -= scale * loss(CLOCK[k], p, m, curve)
    return out


def full_frames(start, end):
    """All nominal shutters wholly contained between two geometric contacts."""
    return range((start + HALF + STEP - 1) // STEP, 1 + (end - HALF) // STEP)


def example(index, draws, noise, profile_):
    if index < 2:
        return noise[BLOCKS[index]], None, None
    item, j = divmod(index - 2, DRAWS)
    block, p = draws[j]
    if item < 2:
        return inject(noise[block], p, FRACTIONS[item]), None, j
    shape, q, side, g = CELLS[item - 2]
    m, start, end = layout(p, side, g)
    return (
        inject(noise[block], p, q, m, profile_ if shape == "optical" else None),
        (start, end),
        j,
    )
