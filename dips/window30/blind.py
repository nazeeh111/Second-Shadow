"""Generate an isolated all-tag challenge on already published noise records."""

import hashlib
import math
import os
import random
import subprocess
import sys
from array import array
from contextlib import contextmanager
from functools import cache
from itertools import product
from pathlib import Path

from dips.gaps.ports import profile
from dips.sweep.source import need

from .inputs import HERE, UNIT

N = 1024
SEEDS = {"fgs": 396111935, "ctio": 396111934}
CONDITIONS = tuple(product(("linux", "macos"), (98, 108), (0, 125000), (1, 2, 4)))
K = 698004827959798380
H = 10**18
KNOT = 250 * 100


def placements(source, ids):
    rng = random.Random(SEEDS[source])
    jobs = [(b, None, None, None) for b in ids]
    if ids:
        for i in range(N):
            block = rng.choice(ids)
            center = rng.randint(3000000, 327000000)
            jobs.extend((block, center, condition, i) for condition in CONDITIONS)
    rng.shuffle(jobs)
    return jobs


@cache
def knots(name):
    parts = [v.as_integer_ratio() for v in profile(name).data]
    denominator = max(b for _, b in parts)
    need(all(denominator % b == 0 for _, b in parts), "nonbinary data")
    return [a * (denominator // b) for a, b in parts], denominator


def primitive(table, z):
    j, remainder = divmod(abs(z), KNOT)
    if j >= len(table) - 1:
        result = table[-1] * KNOT
    else:
        result = table[j] * (KNOT - remainder) + table[j + 1] * remainder
    return -result if z < 0 else result


def challenge(values, step, x, key):
    """Integrate the piecewise linear primitive exactly at each moving shutter."""
    out = array("q", values)
    if key is None:
        return out
    name, speed, lag, denom = key
    phase = x + lag
    table, d = knots(name)
    norm = d * KNOT * H * denom * step * speed
    weight = UNIT * K * 100 * 1000000
    radius = math.ceil(200000000 / speed) + 1
    first = max(0, (phase - radius) // step)
    end = min(len(values), (phase + radius) // step + 1)
    previous = primitive(table, (first * step - phase) * speed)
    for i in range(first, end):
        after = primitive(table, ((i + 1) * step - phase) * speed)
        out[i] -= (after - previous) * weight // norm
        previous = after
    return out


@contextmanager
def detector(step, work):
    need(
        step in (10000, 25000)
        and sys.byteorder == "little"
        and array("q").itemsize == 8,
        "unsupported native input",
    )
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    executable = work / "contrast"
    need(
        not executable.exists() and executable.absolute() == executable.resolve(),
        "use a new build directory",
    )
    subprocess.run(
        [
            os.environ.get("CXX", "c++"),
            "-std=c++17",
            "-O3",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(HERE / "contrast.cpp"),
            "-o",
            str(executable),
        ],
        check=True,
        timeout=300,
    )
    child = subprocess.Popen(
        [str(executable.resolve()), str(step)],
        cwd=work,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    stream = hashlib.sha256()

    def submit(signal):
        need(
            len(signal) * step == 330000000
            and isinstance(signal, array)
            and signal.typecode == "q",
            "invalid trial",
        )
        packet = signal.tobytes()
        stream.update(packet)
        child.stdin.write(packet)
        child.stdin.flush()
        line = child.stdout.readline(500000)
        need(line.endswith(b"\n"), "missing or overlong reply")
        tags = [int(v) for v in line.split()]
        need(
            tags == sorted(set(tags))
            and all(0 <= z <= 330000000 and z % step == step // 2 for z in tags),
            "malformed tag",
        )
        return tags

    try:
        yield submit, stream
        child.stdin.close()
        need(
            not child.stdout.read() and child.wait(timeout=60) == 0,
            "extra output or abnormal exit",
        )
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        child.stdin.close()
        child.stdout.close()


def lower(k, n=N):
    """One-sided exact binomial endpoint rounded down to a part per million."""
    need(0 <= k <= n and n >= 1, "trial total")
    if not k:
        return 0
    scale = 10**6
    target = scale**n // (20 * 48)
    lo, hi = 0, scale
    while hi - lo > 1:
        p = (lo + hi) // 2
        total = term = math.comb(n, k) * p**k * (scale - p) ** (n - k)
        for i in range(k, n):
            if total > target:
                break
            term = term * (n - i) * p // ((i + 1) * (scale - p))
            total += term
        if total <= target:
            lo = p
        else:
            hi = p
    return lo
