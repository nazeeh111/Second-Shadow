"""Binary pipe to a standalone C box detector. Neither metadata nor truth is sent."""

import struct
import subprocess
import tempfile
from array import array
from contextlib import contextmanager
from itertools import accumulate, pairwise
from math import sqrt
from pathlib import Path
from statistics import median

from dips.detector import find

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work/gaps"
EMPTY = (-1, -1)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compile_scanner(folder):
    exe = folder / "boxes"
    subprocess.run(
        [
            "cc",
            "-std=c11",
            "-O3",
            "-ffp-contract=off",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(HERE / "boxes.c"),
            "-lm",
            "-o",
            str(exe),
        ],
        check=True,
    )
    return exe


def centers(t, result):
    i, j, k, l, _ = result
    return tuple(None if a == -1 else t[a] + t[b - 1] for a, b in ((i, j), (k, l)))


def check(t, reply):
    a, b, c, d, w = reply
    n = len(t)
    require((a, b) == EMPTY or 0 <= a and a + 2 <= b <= n, "invalid first peak")
    if (c, d) == EMPTY:
        require(w == -1, "unpaired gap")
    else:
        require(a >= 0 and 0 <= c and c + 2 <= d <= n and (d <= a or b <= c), "overlap")
        x, z = centers(t, reply)
        require(abs(x - z) >= 600000, "close peaks")
        require(w == -1 or min(b, d) <= w < max(a, c), "gap outside boxes")
    return reply


def header(times):
    require(
        2 <= len(times) <= 2_000_000
        and times[0] == 0
        and all(type(i) is int for i in times),
        "bad time labels",
    )
    require(
        all(a < b for a, b in pairwise(times)) and times[-1] <= 4_000_000_000_000,
        "bad ordering",
    )
    step = times[1]
    if step <= 2_000_000 and all(t == i * step for i, t in enumerate(times)):
        return struct.pack("=II", len(times), step)
    return struct.pack("=II", len(times), 0) + array("q", times).tobytes()


@contextmanager
def scanner():
    WORK.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="ss-peaks-", ignore_cleanup_errors=True
    ) as tmp:
        program = compile_scanner(Path(tmp))
        with subprocess.Popen(
            [program], cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as child:

            def run(t, y, prefix=None):
                require(len(t) == len(y), "time and flux lengths differ")
                child.stdin.write(header(t) if prefix is None else prefix)
                child.stdin.write(array("d", y).tobytes())
                child.stdin.flush()
                line = child.stdout.readline(160)
                require(line.endswith(b"\n"), "missing detector reply")
                values = tuple(map(int, line.split()))
                require(len(values) == 5, "invalid reply")
                return check(t, values)

            try:
                yield run
                child.stdin.close()
                require(not child.stdout.read() and child.wait() == 0, "failed scanner")
            finally:
                if child.poll() is None:
                    child.kill()


def oracle(t, y):
    """Replay integer support boundaries and also run the original Python detector."""
    times = [v / 1e6 for v in t]
    original = find(times, y)
    level = median(y)
    spread = max(1e-5, median(abs(x - level) for x in y) * 1.4826)
    dt = times[-1] / (len(times) - 1)
    sums = list(accumulate((level - x for x in y), initial=0.0))

    def strongest(exclude):
        winner = EMPTY
        best = 6.0
        for width in (0.08, 0.15, 0.23, 0.30, 0.60, 1.2, 1.8, 2.2, 2.6):
            n = max(2, round(width / dt))
            scale = sqrt(n) * spread
            threshold = max(0.18 * n, 6 * scale)
            for j in range(n, len(t) + 1):
                loss = sums[j] - sums[j - n]
                if loss <= threshold:
                    continue
                i = j - n
                center = t[i] + t[j - 1]
                if exclude:
                    a, b = exclude
                    if (i < b and j > a) or abs(center - (t[a] + t[b - 1])) < 600000:
                        continue
                # Use the same score multiplication as the published detector,
                # even if a division followed by multiplication rounds down.
                if loss > scale * best:
                    best = loss / scale
                    winner = (i, j)
        return winner

    first = strongest(None)
    second = strongest(first) if first != EMPTY else EMPTY
    lead = first[0]
    require(
        (original is None and lead < 0)
        or (
            original is not None
            and lead >= 0
            and abs((t[lead] + t[first[1] - 1]) / 2e6 - original) < 1e-9
        ),
        "original detector disagrees",
    )
    witness = -1
    if second != EMPTY:
        left, right = sorted([first, second])
        witness = next(
            (i for i in range(left[1], right[0]) if y[i] >= level - 0.10), -1
        )
    return check(t, (*first, *second, witness))
