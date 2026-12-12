"""Independent integer integration and search on the frozen comparison grid.

No planner calls. With two independent uniform coordinates, the mass in a unit
cell is the integral of the overlap between the translated boxes. At the
integer knots this is exactly a trapezoid. Scale each mode to 96 units.
"""

from functools import lru_cache
from itertools import combinations

BANDS = ((-91, -85), (65, 73))


def weights(x):
    for j, (a, b) in enumerate(BANDS):
        if a - 1 <= x < b + 1:

            def span(z, a=a, b=b):
                return max(0, min(z + 1, b) - max(z - 1, a))

            w = (span(x) + span(x + 1)) * (24 // (b - a))
            return (0, w) if j else (w, 0)
    return 0, 0


def objective(u):
    offsets = set(u)
    l = r = two = 0
    for x in offsets | {y - 1 for y in offsets}:
        a, b = weights(x)
        l += a
        r += b
        if x in offsets and x + 1 in offsets:
            two += a + b
    return min(l, r), l + r, two


def unrestricted(grid, n):
    # State holds (stations, previous selected, left mass, right mass).
    # Retain the best double mass for equal states. Process the unit ending
    # at each integer just once. A final sentinel closes the last interval.
    states = {(0, False, 0, 0): 0}
    for y in range(min(grid), max(grid) + 2):
        a, b = weights(y - 1)
        more = {}
        for (k, prev, l, r), value in states.items():
            for here in [False, True] if y in grid and k < n else [False]:
                covered = here or prev
                t = k + here, here, l + a * covered, r + b * covered
                more[t] = max(more.get(t, -1), value + (a + b) * (prev and here))
        states = more
    return [(min(l, r), l + r, v) for (k, _, l, r), v in states.items() if k == n]


def regular(grid, n):
    for a, z in combinations(grid, 2):
        pitch, leftover = divmod(z - a, n - 1)
        if leftover == 0 and all(x in grid for x in range(a, z + 1, pitch)):
            yield tuple(range(a, z + 1, pitch)), pitch


@lru_cache(None)
def optima(grid, n):
    def first(scores):
        return max(scores, key=lambda t: (t[1], t[2], t[0]))

    free = unrestricted(grid, n)
    uniform = [objective(u) for u, _ in regular(grid, n)]
    # The two subteams may be translated by whole pitches independently.
    stagger = [
        objective(l + r)
        for l, p in regular(grid, n // 2)
        for r, q in regular(grid, n - n // 2)
        if p == q and 2 * ((l[0] - r[0]) % p) == p
    ]
    return {
        "minimax": max(free),
        "detection_first": first(free),
        "uniform": max(uniform),
        "uniform_mean": first(uniform),
        "Arrokoth_adaptation": first(uniform + stagger),
    }
