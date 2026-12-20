"""Fixed local scan. Only timestamps and integer samples cross the pipe."""

from array import array
from contextlib import contextmanager
from subprocess import PIPE, Popen, run

from dips.gaps.peaks import header

from .source import HERE, need
from .timegate import staging


def build(folder):
    exe = folder / "contrast"
    run(
        [
            "c++",
            "-std=c++17",
            "-O3",
            "-Wall",
            "-Wextra",
            "-Werror",
            HERE / "contrast.cpp",
            "-o",
            exe,
        ],
        timeout=480,
        check=True,
    )
    return exe


def unpack(mask, length):
    need(
        len(mask) == (length + 7) // 8
        and (not length % 8 or mask[-1] >> (length % 8) == 0),
        "mask length",
    )
    for k, x in enumerate(mask):
        while x:
            yield 8 * k + (x & -x).bit_length() - 1
            x &= x - 1


def alarm(mask):
    return any(mask)


def within(mask, a, b):
    """Is any bit set on [a,b)?"""
    need(0 <= a <= b <= 8 * len(mask), "index range")
    if a == b:
        return False
    bits = int.from_bytes(mask[a // 8 : (b + 7) // 8], "little") >> (a % 8)
    return bool(bits & ((1 << (b - a)) - 1))


@contextmanager
def scanner():
    with staging() as folder:
        command = build(folder)
        with Popen([command], stdin=PIPE, stdout=PIPE, cwd=folder) as proc:

            def inspect(t, y, frame=None):
                need(len(t) == len(y) and array("q").itemsize == 8, "mismatched rows")
                proc.stdin.write(header(t) if frame is None else frame)
                samples = (
                    y if isinstance(y, array) and y.typecode == "q" else array("q", y)
                )
                proc.stdin.write(samples.tobytes())
                proc.stdin.flush()
                n = (len(t) + 7) // 8
                reply = proc.stdout.read(n)
                need(
                    len(reply) == n
                    and (not len(t) % 8 or reply[-1] >> (len(t) % 8) == 0),
                    "short reply",
                )
                return reply

            try:
                yield inspect
                proc.stdin.close()
                need(
                    not proc.stdout.read() and proc.wait(timeout=15) == 0,
                    "failed contrast scan",
                )
            finally:
                if proc.poll() is None:
                    proc.kill()
