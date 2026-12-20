"""Negative and mixed-status controls for the disclosure reader."""

import copy
import unittest

from . import intervals as ii
from . import score
from .source import package, seal


def record(blank, cells):
    def stats(parts):
        return [len(parts), sum(b - a for a, b in parts)]

    return {
        "twice_peak_us": [-1, -1],
        "alarm_tags_sha256": seal(package([])),
        "local": [len(blank), *stats(blank)],
        "coverage": [[stats(p) for p in row] for row in cells],
        "sets_us": [blank, cells],
        "zones_sha256": seal(package([blank, cells])),
    }


def replay(row, codes):
    score.check_block(row, 241_000_000)
    last = None
    for j, code in enumerate(codes):
        (local, _, _), level, control = score.unravel(code)
        ii.match(row, j, ii.L + 50000, level, control)
        last = ii.paired(local, control, level, last)
    return last


class TestReadback(unittest.TestCase):
    def test_joint_truth(self):
        all_times = [[ii.L, ii.R]]
        for blank, cells, ok, bad in (
            (
                [],
                [[all_times, all_times]] * 2 + [[[], all_times]],
                [56, 56, 27],
                [56, 56, 0],
            ),
            ([], [[[], all_times]] * 3, [29, 29, 27], [27, 29, 27]),
            (
                [[ii.L, ii.L + 100000]],
                [[all_times, all_times]] * 3,
                [137, 137, 137],
                [137, 56, 137],
            ),
        ):
            data = record(blank, cells)
            replay(data, ok)
            with self.assertRaises(ValueError):
                replay(data, bad)

    def test_nesting_and_boundaries(self):
        a, b = ii.L, ii.R
        pre = [[a, b - 1]]
        post = [[a + 1, b]]
        row = record([], [[pre, pre], [pre, pre], [pre, pre]])
        ii.inspect(row)
        bad = copy.deepcopy(row)
        bad["sets_us"][1][0][0] = post
        with self.assertRaises(ValueError):
            ii.inspect(bad)
        with self.assertRaises(ValueError):
            ii.inspect(record([], [[pre, pre], [post, post], [[], []]]))
        for malformed in (
            [[a, a], [a, b]],
            [[a - 1, b]],
            [[a, b + 1]],
            [[b, a]],
            [[a + 1, a + 3], [a, a]],
        ):
            with self.assertRaises(ValueError):
                ii.union(malformed, [len(malformed), 0])
        self.assertEqual(ii.gaps([]), [(a, b, True, True)])
        self.assertEqual(ii.gaps([[a, a], [b, b]]), [(a, b, False, False)])
        self.assertEqual(
            ii.gaps([[a, a + 10], [a + 12, b - 1]]),
            [(a + 10, a + 12, False, False), (b - 1, b, False, True)],
        )
        self.assertEqual(ii.gaps(post), [(a, a + 1, True, False)])
        self.assertEqual(ii.gaps(pre), [(b - 1, b, False, True)])
        self.assertEqual(ii.gaps([[a, b]]), [])

    def test_split_observation(self):
        a = "u14_lco_250cm"
        stem = a + "_2200nm_counts-v-time_occult_"
        x, y = stem + "ingress", stem + "egress"
        z = "u14_ctio_400cm_2200nm_counts-v-time_occult"
        u = "u141_lco_250cm_2200nm_counts-v-time_occult"
        states = {
            x: {"passes": True},
            y: {"passes": False, "withheld": {"0": "scale"}},
            z: {"passes": False},
        }
        report = score.outcomes(states, [x, y, z, u])
        self.assertEqual(
            report["files"],
            {
                "scheduled": 4,
                "fast": 3,
                "passed": 1,
                "failed": 1,
                "withheld": 1,
                "not_fast": 1,
            },
        )
        self.assertEqual(
            report["observations"]["detail"][a]["files"], {y: "withheld", x: "passed"}
        )
        self.assertEqual(report["observations"]["counts"]["failed"], 1)
        self.assertEqual(report["identifiers"]["counts"]["passed"], 1)
        self.assertEqual(
            report["identifiers"]["detail"]["u14"]["counts"]["withheld"], 1
        )
        self.assertEqual(report["identifiers"]["detail"]["u14"]["counts"]["failed"], 1)
        self.assertEqual(report["identifiers"]["detail"]["u141"]["status"], "not_fast")


if __name__ == "__main__":
    unittest.main()
