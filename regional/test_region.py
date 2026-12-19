import io
import json
import unittest
from datetime import timedelta
from fractions import Fraction

from field import frames
from geometry import local, plane
from planner import ReturnError

from . import bounds as b
from . import clip


def log(step=24000, exposure=22500, shared=3000, jitter=250, mutate=None, phase=0):
    """Generated quality-only counter log with a small acquisition buffer."""
    yield (",".join(frames.COLUMNS) + "\n").encode()
    for i, t in enumerate(range(-step, clip.SPAN + 2 * step, step)):
        when = (
            (b.START + timedelta(microseconds=t + phase))
            .isoformat()
            .replace("+00:00", "Z")
        )
        fields = [
            "LOCAL",
            str(i),
            when,
            str(exposure),
            str(exposure),
            str(shared),
            str(jitter),
            "ok",
        ]
        if mutate is not None:
            mutate(i, fields)
        yield (",".join(fields) + "\n").encode()


class Envelope(unittest.TestCase):
    def test_replay(self):
        report = b.clock_enclosure()
        self.assertEqual(report, json.loads((b.HERE / "window.json").read_bytes()))
        self.assertEqual(report["outer_utc"], ["00:43:44", "00:44:30"])
        self.assertEqual(report["star_altitude_bounds_deg"], [15, 27])
        self.assertEqual(report["reserve_s_at_least"], 14)
        self.assertFalse(report["passes_30_degree_screen"])
        self.assertEqual(report["approved_sites"], 0)
        self.assertEqual(report["status"], "ABSTAIN")
        self.assertLess(abs(float(b.SHIFT) + 1.01595129), 1e-7)
        self.assertEqual(
            (b.START - timedelta(hours=5)).date().isoformat(), "2026-12-20"
        )
        lo, hi = report["offset_enclosures_ms"][-1]
        start, stop = [(t - b.CA).total_seconds() for t in (b.START, b.STOP)]
        for lat in range(33, 41):
            for lon in range(-85, -74):
                for h in (-100, 0, 2100):
                    t, _, _ = local(lat, lon, h)
                    self.assertTrue(lo <= 1000 * t <= hi)
                    self.assertTrue(start + 134 <= t <= stop - 135)
                    for s in [start, t, stop]:
                        self.assertTrue(15 <= plane(lat, lon, s, h)[2] <= 27)

    def test_interval_directions(self):
        for n in (0, 30, 90):
            lo, hi = b.sine(n)
            self.assertLessEqual(lo, Fraction({0: 0, 30: 1, 90: 2}[n], 2))
            self.assertLessEqual(Fraction({0: 0, 30: 1, 90: 2}[n], 2), hi)
        self.assertRaises(ValueError, b.sin_range, -1, 90)
        self.assertRaises(ValueError, b.mul, (-1, 2), (0, 2))


class Clock(unittest.TestCase):
    def test_good_and_changed(self):
        rows = b"".join(log())
        ok = clip.inspect(io.BytesIO(rows))
        self.assertTrue(ok["usable_timing_only"])
        self.assertEqual(ok["field"], "ABSTAIN")
        self.assertFalse(ok["coverage_credit"])
        self.assertGreater(ok["duty_lower_ppm"], 900000)
        crlf = clip.inspect(io.BytesIO(rows.replace(b"\n", b"\r\n")))
        self.assertNotEqual(ok["log_commitment"], crlf["log_commitment"])
        self.assertRaises(
            ReturnError, clip.inspect, io.BytesIO(rows.replace(b"LOCAL", b"A-89", 1))
        )

    def test_guard(self):
        x = clip.inspect(log(step=25000, exposure=23000, jitter=1))
        self.assertIn("cadence", x["faults"])
        self.assertIsNone(x["duty_lower_ppm"])
        for col, change, cause in [
            (1, "56", "counter"),
            (7, "cloud", "flagged"),
            (6, "4999", "clock"),
            (5, "0", "shared_offset"),
        ]:

            def edit(i, row, j=col, v=change):
                if i == 70:
                    row[j] = v

            obs = clip.inspect(log(mutate=edit))
            self.assertFalse(obs["usable_timing_only"])
            self.assertIn(cause, obs["faults"])
            self.assertIsNone(obs["duty_lower_ppm"])

    def test_phase_hits_edge_gap(self):
        base = clip.inspect(log(step=25000, exposure=23000, shared=0, jitter=0))
        gap = clip.inspect(
            log(step=25000, exposure=23000, shared=0, jitter=0, phase=12500)
        )
        self.assertEqual(base["duty_lower_ppm"], 920000)
        self.assertEqual(gap["duty_lower_ppm"], 920000)
        self.assertTrue(base["usable_timing_only"])
        self.assertFalse(gap["usable_timing_only"])
        self.assertEqual(gap["faults"], ["end", "start"])

    def test_one_shared_offset_for_both_edges(self):
        report = clip.inspect(log(step=25000, exposure=22500, shared=3000, jitter=0))
        self.assertEqual(report["duty_lower_ppm"], 900000)
        self.assertTrue(report["usable_timing_only"])
        # Two abutting shutters can jointly guarantee the endpoint.
        left = frames.Frame(0, -12500, 25000, 25000, 3000, 0)
        right = frames.Frame(1, 12500, 25000, 25000, 3000, 0)
        self.assertTrue(clip.endpoint(0, [left, right], 6000))
        self.assertFalse(clip.endpoint(0, [left], 6000))

    def test_piecewise_minimum(self):
        # Check every integer half-microsecond on a small shared-error domain.
        # The independent enumerator clips intervals directly.
        for phase in (-12000, -11499, 0, 513, 11499, 12000):
            for jitter in (0, 3, 23):
                a = frames.Frame(0, phase, 23001, 23001, 31, jitter)
                b = frames.Frame(1, clip.SPAN + phase + 1, 22999, 22999, 31, jitter)

                def one(x, q):
                    left = 2 * (x.mid - x.residual) + q
                    right = 2 * (x.mid + x.residual) + q
                    return min(
                        max(0, min(2 * clip.SPAN, m + x.lo) - max(0, m - x.lo))
                        for m in range(left, right + 1)
                    )

                total, _, _ = clip.integrate([a, b])
                self.assertEqual(
                    total, min(one(a, q) + one(b, q) for q in range(-62, 63))
                )

    def test_partial_endpoints(self):
        x = frames.Frame(0, 0, 24000, 24000, 3000, 200)
        self.assertEqual(clip.shutter(x, -6000), 17600)
        d = frames.Frame(0, clip.SPAN + 35000, 24000, 24000, 3000, 200)
        self.assertEqual(clip.shutter(d, -6000), 0)
        self.assertIn("end", clip.inspect(list(log())[:-3])["faults"])
        empty = clip.inspect(log_head())
        self.assertEqual(empty["field"], "ABSTAIN")
        self.assertFalse(empty["usable_timing_only"])


def log_head():
    return [next(log())]


if __name__ == "__main__":
    unittest.main()
