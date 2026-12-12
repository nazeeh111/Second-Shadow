"""Fresnel diagnostic only. Independent polar quadrature and finite shutter integration."""

import cmath
import math
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work" / "disc"
IMPACTS = (0.0, 1.0, 1.935)
SPEED = 14.5
DEPTH = 1 - 10 ** (-0.4 * 1.3)
WAVES = (550, 700)
PROBES = (0, 0.02, 1.0, 2.15, 2.7, 5.0)


class Profile:
    """Even deficit integrated in time from closest approach. Zero outside ±2 s."""

    def __init__(self, table, f):
        if (
            len(table) != 4000 * f + 1
            or table[0] != 0
            or not all(math.isfinite(t) for t in table)
        ):
            raise ValueError("invalid primitive")
        self.data = table
        self.rate = 2000 * f

    def primitive(self, t):
        u = abs(t) * self.rate
        j = int(u)
        a = self.data
        v = a[-1] if j >= len(a) - 1 else a[j] + (u - j) * (a[j + 1] - a[j])
        return -v if t < 0 else v

    def __call__(self, t, exposure):
        if not math.isfinite(exposure) or not (0 < exposure <= 1.1):
            raise ValueError("bad shutter")
        return (
            self.primitive(t + exposure / 2) - self.primitive(t - exposure / 2)
        ) / exposure


def build():
    WORK.mkdir(parents=True, exist_ok=True)
    executable = WORK / "field"
    subprocess.run(
        [
            "cc",
            "-std=c99",
            "-O3",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(HERE / "field.c"),
            "-lm",
            "-o",
            str(executable),
        ],
        check=True,
    )
    for f in (1, 2):
        result = subprocess.run(
            [executable, str(f)], stdout=subprocess.PIPE, check=True
        )
        (WORK / f"field-{f}.txt").write_bytes(result.stdout)


def read(f):
    probes = {}
    tables = {b: [] for b in IMPACTS}
    for line in (WORK / f"field-{f}.txt").read_text().splitlines():
        kind, a, b, value = line.split()
        i, j, v = int(a), int(b), float(value)
        if kind == "P" and 0 <= i < 2 and 0 <= j < 6 and math.isfinite(v):
            key = WAVES[i], PROBES[j]
            if key in probes:
                raise ValueError("duplicate probe")
            probes[key] = v
        elif kind == "C" and 0 <= i < 3 and j == len(tables[IMPACTS[i]]):
            tables[IMPACTS[i]].append(v)
        else:
            raise ValueError("unknown or disordered field value")
    if len(probes) != 12:
        raise ValueError("probe count")
    return probes, {b: Profile(t, f) for b, t in tables.items()}


def gauss(n):
    """Gauss–Legendre nodes and weights on [0, 1]."""
    for j in range(n):
        z = math.cos(math.pi * (j + 0.75) / (n + 0.5))
        for _ in range(32):
            a, b = 1.0, z
            for k in range(2, n + 1):
                a, b = b, ((2 * k - 1) * z * b - (k - 1) * a) / k
            d = n * (a - z * b) / (1 - z * z)
            step = b / d
            z -= step
            if abs(step) < 1e-15:
                break
        else:
            raise ArithmeticError("root failed to converge")
        yield (z + 1) / 2, 1 / ((1 - z * z) * d * d)


def area(probes):
    """Direct integral of the transparent aperture, followed by Babinet.

    Integrate a Cartesian plane wave in polar coordinates centered on the disk.
    No derivative, boundary integral, or previously evaluated radial grid.
    """
    n = 768
    cosines = [math.cos(2 * math.pi * j / n) for j in range(n)]
    samples = list(gauss(224))
    error = 0.0
    for (wave, r), calculated in probes.items():
        length = wave * 1e-12 * 2.2023 * 149597870.7
        k = math.pi / length
        integral = 0j
        for u, w in samples:
            s = 2.15 * u
            # Average of the complex wave over a full ring is real by symmetry.
            bessel = math.fsum(math.cos(2 * k * r * s * c) for c in cosines) / n
            integral += (
                2
                * math.pi
                * s
                * 2.15
                * w
                * cmath.exp(1j * k * (r * r + s * s))
                * bessel
            )
        intensity = abs(1 - integral / (1j * length)) ** 2
        error = max(error, abs(calculated - intensity))
        if r == 0 and abs(calculated - 1) > 1e-10:
            raise ValueError("lost central brightening")
    if error > 1e-9:
        raise ValueError(f"area integral disagrees by {error}")
    return error


def diagnostics():
    p1, base = read(1)
    p2, fine = read(2)
    independent = area(p1)
    if max(abs(v - p2[k]) for k, v in p1.items()) > 1e-9:
        raise ValueError("probe instability")
    results = []
    worst = 0
    for b in IMPACTS:
        for exposure in (0.02, 0.025, 0.101, 1.0):
            maximum = max(
                abs(base[b](k * 0.00073, exposure) - fine[b](k * 0.00073, exposure))
                for k in range(3500)
            )
            worst = max(worst, maximum)
            row = {
                "impact_km": b,
                "exposure_ms": round(exposure * 1000),
                "refinement_abs_max_rounded_up": math.ceil(maximum * 1e6) / 1e6,
            }
            if exposure <= 0.025:
                # The stepped calculation describes only this offset grid.
                deepest = [
                    max(
                        DEPTH * fine[b]((s + j / 128) / 40, exposure)
                        for s in range(-82, 83)
                    )
                    for j in range(128)
                ]
                row.update(
                    min_peak_drop=round(min(deepest), 6),
                    max_peak_drop=round(max(deepest), 6),
                    duty_at_40hz=exposure * 40,
                )
            results.append(row)
    return {
        "area_abs_error_below_1e_minus_9": independent < 1e-9,
        "refinement_max_rounded_up": math.ceil(worst * 1e6) / 1e6,
        "profiles": results,
    }


if __name__ == "__main__":
    import json

    build()
    print(json.dumps(diagnostics(), indent=2))
