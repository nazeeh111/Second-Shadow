"""Test the continuous answer against every valid bracketing triple on tiny logs."""

import json
import unittest
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, pairwise, product
from pathlib import Path

from field.frames import Frame

from . import placement as study
from . import reconcile as audit


def brute(seq, duration, error, shared, stop):
    # Independent linear inequalities for every triple in every uninterrupted
    # section. Keep the extremes as rational microseconds without rounding.
    left = []
    right = []
    valid = []
    cut = [True]
    for i, row in enumerate(seq):
        if row is None:
            valid.append(False)
            left.append(None)
            right.append(None)
        else:
            r = Fraction(row.hi, 2) + row.residual
            left.append(row.mid - r)
            right.append(row.mid + r)
            valid.append(
                20000 <= row.lo <= row.hi <= 25000
                and row.shared + row.residual <= 5000
                and row.shared <= shared
                and left[-1] >= shared
                and right[-1] <= stop - shared
            )
        if i:
            old = seq[i - 1]
            if old is None or row is None:
                cut.append(True)
            else:
                large = row.mid - old.mid + old.residual + row.residual
                cut.append(
                    row.seq != old.seq + 1
                    or right[i - 1] > left[i]
                    or old.shared != row.shared
                    or large > 25000
                    or 10 * min(row.lo, old.lo) < 9 * large
                )
    intervals = []
    for i, j, k in combinations(range(len(seq)), 3):
        if not all(valid[i : k + 1]) or any(cut[i + 1 : k + 1]):
            continue
        a = max(right[i] + error, right[j] + error - duration)
        b = min(left[k] - error - duration, left[j] - error)
        if a <= b:
            intervals.append((a, b))
    cuts = sorted({v for pair in intervals for v in pair})
    result = []
    for pos, t in enumerate(cuts):
        starts = not pos or not any(a <= cuts[pos - 1] < t <= b for a, b in intervals)
        if starts:
            result.append([int(2 * t), int(2 * t)])
        else:
            result[-1][1] = int(2 * t)
    return result


class WholeIntervals(unittest.TestCase):
    def test_brute(self):
        trials = 0
        for h, width, spacing, jitter in product(
            (0, 1000), (20000, 22001, 22500), (22200, 24500), (0, 17)
        ):
            origin = 15000
            stop = 190000
            for hole in (*range(7), None, "skip"):
                seq = [
                    None
                    if hole == j
                    else Frame(
                        j + int(hole == "skip" and j >= 3),
                        origin + j * spacing,
                        width,
                        width + int(j % 2 == 0),
                        h,
                        jitter,
                    )
                    for j in range(7)
                ]
                for duration, error in ((25000, 0), (45000, 2000), (67501, 7500)):
                    trials += 1
                    union = study.spans(seq, stop, duration, error, h)
                    self.assertEqual(union, brute(seq, duration, error, h, stop))
                    # Check exact cuts and one point in each open component
                    # against the single-report procedure, including odd half-us.
                    times = {0, stop - duration}
                    for x, y in union:
                        times.update((Fraction(x, 2), Fraction(y, 2)))
                    ordered = sorted(times)
                    times.update(Fraction(a + b, 2) for a, b in pairwise(ordered))
                    for d in times:
                        r = d + duration
                        at = audit.support(
                            seq,
                            (0, stop, d - error, d + error, r - error, r + error, h),
                        )
                        self.assertEqual(
                            at == "bracketed", any(a <= 2 * d <= b for a, b in union)
                        )
        self.assertEqual(trials, 648)

    def test_odd_endpoints_and_invalid_clocks(self):
        tape = [Frame(i, 20000 + i * 24000, 22001, 22001, 1000, 10) for i in range(6)]
        answer = study.spans(tape, 160000, 50000, 7500, 1000)
        self.assertTrue(any(n % 2 for r in answer for n in r))
        for seq, c in ((tape, 999), (tape[::-1], 1000)):
            with self.assertRaises(ValueError):
                study.spans(seq, 160000, 50000, 7500, c)
        self.assertEqual(
            study.merge([[2, 2], [6, 9], [9, 14], [11, 17], [18, 16]]),
            [[2, 2], [6, 17]],
        )

    def test_control(self):
        length = study.LENGTH
        rows = [Frame(i, 12500 + i * 25000, 25000, 25000, 0, 0) for i in range(13200)]
        self.assertEqual(
            study.spans(rows, length, 2000000, 7500, 0), [[65000, 655935000]]
        )
        groups = study.spans(rows, length, 50000, 7500, 0)
        self.assertEqual(len(groups), 13196)
        self.assertTrue(all(b - a == 20000 for a, b in groups))
        self.assertEqual(study.metrics(groups, 50000)["unsupported_components"], 13197)
        self.assertEqual(study.metrics([], 50000)["widest_unsupported_us2"], 659900000)

    def test_public_status_and_lengths(self):
        payload = study.RESULT.read_bytes()
        self.assertEqual(
            sha256(payload).hexdigest(),
            "6e3d4373eb400e714c04131784eabd4b38c303c0c2e5718a26b12fc1804a9a83",
        )
        obj = json.loads(payload)
        self.assertEqual(obj["field"], "ABSTAIN")
        self.assertFalse(
            obj["field_credit"] or obj["exclusions"] or obj["observations"]
        )
        self.assertEqual(
            obj["plan_sha256"],
            sha256(
                (Path(__file__).parent / "reconcile-plan.md").read_bytes()
            ).hexdigest(),
        )
        cases = obj["segments"]
        self.assertEqual(sum(v["full_timing"] for v in cases[1:]), 1)
        self.assertEqual(cases[0]["placements"], cases[5]["placements"])
        self.assertEqual(len(cases), 7)
        for v in cases:
            self.assertEqual(len(v["placements"]), 3)
            for r in v["placements"]:
                self.assertEqual(r["domain_us2"], 2 * (study.LENGTH - r["duration_us"]))
                self.assertTrue(0 <= r["supported_us2"] <= r["domain_us2"])
