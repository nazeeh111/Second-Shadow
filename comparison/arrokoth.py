"""Reconstruct the documented Arrokoth chord-count calculation.

Operate only on aggregate, anonymous, rounded plot offsets. Use rational
enclosures for the footprint and Gaussian integration with no sampling error.
"""

from fractions import Fraction as F
from functools import cache
from itertools import pairwise
from math import ceil, floor

# Figs. 2 and 3, Buie et al., 2020, AJ 159, 130. The figure labels do not
# encode the observer's longitude or identifying station information.
TENTHS = (
    -805,
    -763,
    -666,
    -655,
    -550,
    -504,
    -439,
    -372,
    -231,
    -213,
    -121,
    -41,
    -40,
    -20,
    113,
    116,
    223,
    251,
    341,
    354,
    440,
    543,
    633,
    781,
)
SIGMA = F(44614, 1000)  # Table 8, MU20170603, may25a, total cross-track error
UNIT = 10**18
ROOT3 = F(1732050807568877293, UNIT)
NORMAL = F(398942280401432677, UNIT)
EPS = F(1, UNIT)
PROB = 10**12


def check_constants():
    def atan(n, k):
        return sum(F((-1) ** i, (2 * i + 1) * n ** (2 * i + 1)) for i in range(k))

    # Machin's identity and alternating Taylor brackets.
    pi_lo = 16 * atan(5, 16) - 4 * atan(239, 17)
    pi_hi = 16 * atan(5, 17) - 4 * atan(239, 16)
    if not (
        ROOT3**2 < 3 < (ROOT3 + EPS) ** 2
        and 2 * pi_hi * NORMAL**2 < 1 < 2 * pi_lo * (NORMAL + EPS) ** 2
    ):
        raise ArithmeticError("bad constant")


@cache
def cdf(x):
    """Enclose Phi(x) for |x| < 3. Return outward-rounded integers."""
    if x < 0:
        a, b = cdf(-x)
        return PROB - b, PROB - a
    if x >= 3:
        raise ValueError("outside the intended domain")
    # Integrate the degree-31 and degree-32 Taylor bounds of exp(-u)
    # at u=t*t/2. The sign follows from the Lagrange remainder.
    term = partial = x
    for k in range(1, 33):
        term = -term * x * x * (2 * k - 1) / (2 * k * (2 * k + 1))
        partial += term
    lo, hi = partial - term, partial
    return floor(PROB * (F(1, 2) + lo * NORMAL)), ceil(
        PROB * (F(1, 2) + hi * (NORMAL + EPS))
    )


def fail(radius, need):
    """P(count < need), conditional on one fixed set of cross-track offsets."""
    points = [F(y, 10) for y in TENTHS]
    edges = sorted({z for center in points for z in (center - radius, center + radius)})
    # Merge consecutive good intervals before integrating.
    good = []
    for a, b in pairwise(edges):
        if sum(abs((a + b) / 2 - y) < radius for y in points) >= need:
            if good and good[-1][1] == a:
                good[-1][1] = b
            else:
                good.append([a, b])
    lo = hi = PROB
    for a, b in good:
        left, right = cdf(a / SIGMA), cdf(b / SIGMA)
        lo -= right[1] - left[0]
        hi -= right[0] - left[1]
    return lo, hi


def enclose(diameter, need, uncertainty):
    # For ANY simultaneous displacement of each rounded plot label by at
    # most uncertainty, the contracted and expanded cores sandwich its hits.
    lo = fail((ROOT3 + EPS) * diameter / 4 + uncertainty, need)[0]
    hi = fail(ROOT3 * diameter / 4 - uncertainty, need)[1]
    if not 0 <= lo <= hi <= PROB or (not uncertainty and hi - lo > 100):
        raise ArithmeticError("failed normal integration bound")
    return [lo, hi]


def reproduce():
    check_constants()
    return {
        "event": "MU20170603",
        "domain": "published plot offsets, development only",
        "stations": len(TENTHS),
        "sigma_m": 44614,
        "probability_denominator": PROB,
        "cases": [
            {
                "diameter_km": d,
                "required_chords": k,
                "nominal": enclose(d, k, F(0)),
                "each_offset_within_50m": enclose(d, k, F(1, 20)),
            }
            for d in (40, 20)
            for k in (1, 2)
        ],
    }


if __name__ == "__main__":
    import json

    print(json.dumps(reproduce(), indent=2))
