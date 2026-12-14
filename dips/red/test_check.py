"""Synthetic edge cases for the independent records audit."""

from copy import deepcopy
import unittest
from check import (
    verify,
    controls,
    CTIO,
    SURVEY,
    SCHEDULE,
    ROOT,
    pin,
    lower_ok,
    schedule,
)
from trial import lower


def complete():
    data = dict(
        product=CTIO,
        survey=SURVEY,
        clock=pin(ROOT / "clock.md"),
        detector=pin(ROOT.parent / "detector.py"),
        action="ABSTAIN",
        field_credit=False,
        schedule_sha256=SCHEDULE,
        controls=[0, 1, 26, 27, 28],
        alarms=[27],
        paired=dict(both=0, full_only=1024, half_only=0, neither=0),
        cells=[],
    )
    for f, k in ((1, 1024), (0.5, 0)):
        by = []
        for block in data["controls"]:
            n = sum(i == block and light == f for i, _, light, _ in schedule())
            by.append([block, n if k else 0, n])
        data["cells"].append(
            dict(
                fraction=f,
                draws=1024,
                hits=k,
                mask=("f" if k else "0") * 256,
                by_window=by,
                lower_ppm=lower(k, 1024, 16),
            )
        )
    return data


class Check(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(len(controls()), 8)
        r = complete()
        self.assertEqual(sum(verify(r)[1]), 1024)
        for issue in ("control", "mask", "credit", "paired", "rounded", "window"):
            d = deepcopy(r)
            if issue == "control":
                d["controls"].pop()
            if issue == "mask":
                d["cells"][0]["mask"] = "0" * 256
            if issue == "credit":
                d["field_credit"] = True
            if issue == "paired":
                d["paired"]["both"] = 1
            if issue == "rounded":
                d["cells"][0]["lower_ppm"] += 1
            if issue == "window":
                d["cells"][1]["by_window"][2][2] -= 1
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                verify(d)

    def test_checksum_rejects_same_counts(self):
        from check import published
        from survey import encode

        data = published((ROOT / "result.json").read_bytes())
        for change in ("bits", "alarms"):
            changed = deepcopy(data)
            if change == "bits":
                cell = changed["cells"][1]
                self.assertEqual(cell["mask"][-1], "c")
                cell["mask"] = cell["mask"][:-1] + "5"
            else:
                changed["alarms"] = []
            # Both deliberately incorrect results satisfy count-only tests.
            verify(changed)
            with self.assertRaisesRegex(ValueError, "published"):
                published(encode(changed))

    def test_endpoints(self):
        for k in (0, 1, 120, 539, 802, 1011, 1023, 1024):
            q = lower(k, 1024, 16)
            self.assertTrue(lower_ok(k, q))
            self.assertFalse(lower_ok(k, q + 1))


if __name__ == "__main__":
    unittest.main()
