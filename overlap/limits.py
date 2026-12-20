"""Construct actual signs of contact on synthetic constant-speed rays.

The stationary cross-track coordinate is chosen independently for each example.
No coordinates, ephemeris corrections or camera measurements are inferred.
"""

import json
from fractions import Fraction as F

from . import check as c


def witness(model, ppm, at):
    k, s, seconds, radii = model
    # Use primary-radius units. A tangent would hide no nonzero interval.
    # Pull the test ray inside the moon by one metre.
    fraction = 1 / (1 + k**3)
    middle = F("-15.7")  # midpoint of the German interval relative to t_CA

    def projected(t, high):
        half_turns = F(ppm, 2 * c.M) + 2 * (t - middle) / seconds
        c.need(half_turns > 0, "positive phase")
        return s * c.sine(c.PI[int(high)] * half_turns, high)

    def sample(t):
        # Set the along coordinate equal to that of the satellite at t=at.
        # For t<=at, the lower endpoint uses the smaller primary radius.
        c.need(t <= at, "right bracket")
        y0, y1 = (1 / r for r in radii)
        b_lo, b_hi = k - y0 / 1000, k - y1 / 1000
        X_lo = fraction * projected(at, False) + c.V * (t - at) * y0
        X_hi = fraction * projected(at, True) + c.V * (t - at) * y1

        def hit(r, lo, hi):
            c.need(lo <= hi and 0 < b_lo < b_hi, "ordered bounds")
            if max(lo**2, hi**2) + b_hi**2 < r**2:
                return True
            if (lo > 0 or hi < 0) and min(lo**2, hi**2) + b_lo**2 > r**2:
                return False
            raise ValueError("contact not resolved")

        primary = hit(
            1,
            X_lo + (1 - fraction) * projected(t, False),
            X_hi + (1 - fraction) * projected(t, True),
        )
        moon = hit(
            k,
            X_lo - fraction * projected(t, True),
            X_hi - fraction * projected(t, False),
        )
        return primary, moon

    # Three strict signs imply nonzero intervals by continuity. Apply the
    # no-internal-gap lemma separately to exclude a second visit by either disk.
    locations = (at - F("0.5"), at - F("0.04"), at)
    c.need(
        [sample(t) for t in locations]
        == [(True, False), (False, False), (False, True)],
        "required sequence primary / light / moon failed",
    )
    return locations


def run():
    docs = c.evidence()
    branches = {name: case for name, *case in c.models(docs)}
    results = {}
    for key, p, t in (
        ("D2-large-stress-area", 54316, 420),
        ("D2-large-central-area", 49999, 100),
    ):
        a = branches[key]
        c.scale(json.loads((c.HERE / "bounds.json").read_bytes())["models"][key], *a)
        vals = witness(a, p, t)
        if t == 420:
            # This exact phase lies inside a *German* certified interval.
            c.need(c.margin(p, *a, 241000, True, True, True) > 0, "German scope")
            c.need(all(F("193.8") < u < F("508.8") for u in vals), "eastern window")
        else:
            c.need(all(F("-136.2") < u < F("104.8") for u in vals), "German window")
        results[key] = [str(x) for x in vals]
    return results


if __name__ == "__main__":
    for case, times in run().items():
        print(case, "primary / light / moon", times, "s from closest approach")
    print("Synthetic rays only. ABSTAIN")
