"""Physics, statistical inversion, recording gates and end-to-end sensitivity tests."""

import json
import subprocess
import sys
from itertools import product
from math import comb
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from optics import HERE, IMPACTS, Profile, read
from recovery import lower
from rehearse import COLUMNS, GATES, Ineligible, photometry, prepare, spacing, study


def rows(d=22500, step=25000, edits=None, end=241_000_000, clock=0):
    yield COLUMNS
    for i, t in enumerate(range(0, end + step, step)):
        row = [str(t), str(d), str(clock), "1000", "90", "ok"]
        for index, value in (edits or {}).get(i, {}).items():
            row[index] = value
        yield row


class Gate(TestCase):
    def test_recorded_decimals(self):
        for flux, sigma in (
            ("9.9999999999999999", "1"),
            ("10", "1.00000000000000001"),
            ("1e-350", "1e-360"),
            ("1e999999", "1"),
            ("NaN", "2"),
            ("sNaN", "2"),
        ):
            with self.subTest(flux=flux), self.assertRaises(Ineligible):
                photometry(flux, sigma)
        self.assertEqual(photometry("1.3", "0.13")[1], 10000)
        self.assertEqual(photometry("10.0009999999999999", "1")[1], 10000)
        with self.assertRaisesRegex(Ineligible, "S/N"):
            prepare(rows(edits={2: {3: "9.9999999999999999", 4: "1"}}))

    def test_clock_model(self):
        with self.assertRaisesRegex(Ineligible, "cadence"):
            prepare(rows(clock=1))
        with self.assertRaisesRegex(Ineligible, "cadence"):
            prepare(rows(clock=5000), shared_us=4999)
        with self.assertRaisesRegex(Ineligible, "common offset"):
            prepare(rows(clock=3000, edits={2: {2: "2999"}}), shared_us=3000)
        with self.assertRaisesRegex(Ineligible, "90 percent"):
            prepare(rows(d=21600, step=24000, clock=1))
        with self.assertRaisesRegex(Ineligible, "overlapping"):
            prepare(rows(d=24000, step=24000, clock=1))
        screen, *_ = prepare(rows(clock=5000), shared_us=5000)
        self.assertEqual(
            (screen["max_interval_us"], screen["max_jitter_us"]), (25000, 0)
        )
        screen, *_ = prepare(rows(d=22500, step=24000, clock=3500), shared_us=3000)
        self.assertEqual(
            (
                screen["max_nominal_interval_us"],
                screen["max_interval_us"],
                screen["max_jitter_us"],
                screen["min_duty_ppm"],
            ),
            (24000, 25000, 500, 900000),
        )

    def test_endpoint_specific_errors(self):
        def sequence(shift=0):
            yield COLUMNS
            for i in range(10042):
                edge = i in (0, 10041)
                t = 8000 + 24000 * i + shift
                yield [str(t), "22500", "3000" if edge else "3500", "1000", "90", "ok"]

        for offset in (-250, 0, 250):
            screen, *_ = prepare(sequence(offset), shared_us=3000)
            self.assertEqual(
                (screen["frames"], screen["min_duty_ppm"]), (10042, 900000)
            )
        for offset in (-251, 251):
            with self.assertRaisesRegex(Ineligible, "short baseline"):
                prepare(sequence(offset), shared_us=3000)

    def test_exposure_overlap_at_both_ends(self):
        for shift in (-16251, -16250, -11249, -1, 1, 11249, 16250, 16251):

            def recording(offset=shift):
                yield COLUMNS
                for i in range(-2, 9643):
                    t = 25000 * i + offset
                    yield [
                        str(t),
                        "22500",
                        "5000",
                        "900" if i in (0, 9640) else "1000",
                        "90",
                        "ok",
                    ]

            screen, t, e, y = prepare(recording(), shared_us=5000)
            expected = [
                25000 * i + shift
                for i in range(-2, 9643)
                if max(0, 25000 * i + shift - 16250)
                <= min(241000000, 25000 * i + shift + 16250)
            ]
            self.assertEqual([round(z * 1e6) for z in t], expected)
            self.assertEqual(screen["recorded_frames"], 9645)
            self.assertEqual(
                screen["outside_midpoints_retained"],
                sum(z < 0 or z > 241000000 for z in expected),
            )
            self.assertEqual(len(e), len(y))
            if shift == -1:
                self.assertEqual((t[0], y[0]), (-0.000001, 0.9))
            if shift == 1:
                self.assertEqual((t[-1], y[-1]), (241.000001, 0.9))

    def test_window_duty(self):
        from rehearse import window_open

        def aligned():
            yield COLUMNS
            for i in range(10043):
                yield [str(24000 * i - 10800), "21600", "0", "1000", "90", "ok"]

        report, *_ = prepare(aligned())
        self.assertEqual(report["window_open_half_us_min"], 2 * 216899200)
        self.assertEqual(report["window_duty_min_ppm"], 899996)
        self.assertEqual(report["min_duty_ppm"], 900000)

        rng = Random(396)
        for _ in range(400):
            n = 4
            c = rng.randint(0, 3)
            residual = [rng.randint(0, 2) for _ in range(n)]
            d = [rng.randint(6, 13) for _ in range(n)]
            t = [rng.randint(-10, 10) + 25 * i for i in range(n)]
            t = [t[0], 25, 50, t[-1]]
            if any(
                2 * (b - a - j - k) < x + y
                for a, b, j, k, x, y in zip(t, t[1:], residual, residual[1:], d, d[1:])
            ):
                continue
            # Half-us shared displacements include all breakpoints of the
            # shutter intersections. Enumerate jitter signs independently.
            direct = min(
                sum(
                    max(0, min(150, 2 * (m + r) + s + v) - max(0, 2 * (m + r) + s - v))
                    for m, r, v in zip(t, signs, d, strict=True)
                )
                for s in range(-2 * c, 2 * c + 1)
                for signs in product(*[(-j, j) for j in residual])
            )
            self.assertEqual(
                window_open(t, d, [j + c for j in residual], c, 75), direct
            )

    def test_check_extremes(self):
        rng = Random(20261221)
        for i in range(1500):
            s = rng.randint(19000, 26000)
            a, b = [rng.randint(20000, 25000) for j in range(2)]
            r, h = [rng.randint(0, 900) for j in range(2)]
            intervals = [
                s + x + v - (x + u)
                for x, u, v in product((-3000, 3000), (-r, r), (-h, h))
            ]
            allowed = all(
                0 < t <= 25000 and a + b <= 2 * t and 10 * min(a, b) >= 9 * t
                for t in intervals
            )
            if allowed:
                self.assertEqual(
                    spacing(s, a, b, r, h),
                    (max(intervals), min(10**6 * min(a, b) // t for t in intervals)),
                )
            else:
                with self.assertRaises(Ineligible):
                    spacing(s, a, b, r, h)

    def test_cli_seals_shared_assumption(self):
        with TemporaryDirectory() as d:
            raw = Path(d) / "sensitive-rehearsal-name.csv"
            raw.write_text(
                "".join(",".join(line) + "\n" for line in rows(step=24000, clock=100))
            )

            def invoke(*args):
                cmd = [sys.executable, str(HERE / "rehearse.py"), str(raw), *args]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                self.assertNotIn(raw.name, proc.stdout + proc.stderr)
                msg = json.loads(proc.stdout)
                for k, v in GATES.items():
                    self.assertEqual(msg[k], v)
                return proc.returncode, msg

            r1, first = invoke()
            r2, second = invoke("--shared-us", "100")
            self.assertEqual((r1, r2), (0, 0))
            self.assertNotIn("detector_sha256", first)
            self.assertIn("expected_detector_sha256", first)
            self.assertEqual(first["recording_sha256"], second["recording_sha256"])
            self.assertNotEqual(first["screen_sha256"], second["screen_sha256"])
            self.assertEqual(first["screen"]["max_interval_us"], 24200)
            self.assertEqual(second["screen"]["max_interval_us"], 24000)
            rc, withheld = invoke("--shared-us", "101")
            self.assertEqual((rc, withheld["status"]), (2, "WITHHOLD"))

    def test_endpoints(self):
        for d, step in [(22500, 25000), (25000, 25000), (20000, 20000)]:
            summary, t, e, y = prepare(rows(d, step))
            self.assertEqual((t[0], t[-1]), (0, 241))
            self.assertEqual(set(e), {d / 1e6})
            self.assertGreaterEqual(summary["min_duty_ppm"], 900000)
            self.assertEqual(len(y), summary["frames"])

    def test_insufficient_duty(self):
        with self.assertRaisesRegex(Ineligible, "90 percent"):
            prepare(rows(20000))
        with self.assertRaisesRegex(Ineligible, "90 percent"):
            prepare(rows(edits={120: {1: "22499"}}))

    def test_missing_or_bad(self):
        faults = [
            {0: "25000"},
            {0: "50001"},
            {1: "25001"},
            {2: "5001"},
            {2: "-1"},
            {3: "NaN"},
            {3: "-1"},
            {3: "inf"},
            {4: "0"},
            {4: "101"},
            {5: "cloud"},
            {5: "missing"},
            {5: "unresolved"},
            {5: ""},
        ]
        for edit in faults:
            with self.subTest(edit=edit), self.assertRaises(Ineligible):
                prepare(rows(edits={2: edit}))

    def test_short_or_foreign(self):
        with self.assertRaises(Ineligible):
            prepare(rows(end=240_975_000))
        with self.assertRaises(Ineligible):
            prepare(iter([COLUMNS + ["observer"]]))
        with self.assertRaises(Ineligible):
            prepare(iter([]))

    def test_conditional_does_not_promote(self):
        self.assertEqual(
            GATES,
            {"field": "ABSTAIN", "field_credit": False, "injection_attestation": False},
        )
        _, t, e, y = prepare(rows())
        result = study(t, e, y, read(2)[1], 1, 55, 20)
        self.assertFalse(result["blank_alarm"])
        self.assertEqual(len(result["rates"]), 12)
        self.assertEqual(result["bonferroni_cells"], 240)
        self.assertEqual(sum(r["hits"] for r in result["rates"]), 12)
        self.assertLess(max(r["lower_ppm"] for r in result["rates"]), 1000)

    def test_blank_alarm_retained(self):
        _, t, e, y = prepare(rows())
        y[1400:1410] = [0.0] * 10
        result = study(t, e, y, read(2)[1], 1, 55, 1)
        self.assertTrue(result["blank_alarm"])
        self.assertEqual(result["review"], "REVIEW BLANK")
        self.assertLess(sum(r["hits"] for r in result["rates"]), 12)


class Physics(TestCase):
    def test_grid(self):
        for f in [1, 2]:
            probes, curves = read(f)
            self.assertEqual(len(probes), 12)
            for (wave, r), v in probes.items():
                if not r:
                    self.assertAlmostEqual(v, 1, places=10)
            self.assertEqual(set(curves), set(IMPACTS))
            for profile in curves.values():
                for t in [0, 0.001, 0.1, 0.3, 1, 2.01]:
                    self.assertAlmostEqual(
                        profile(t, 0.023), profile(-t, 0.023), places=10
                    )
                self.assertEqual(profile(3, 1), 0)
                with self.assertRaises(ValueError):
                    profile(0.1, 0)
        with self.assertRaises(ValueError):
            Profile([0] * 200, 2)

    def test_integer_endpoint(self):
        d = 10**6
        for n in [1, 7, 25, 256]:
            for k in {0, 1, n // 2, n - 1, n}:
                bound = lower(k, n, 24)
                if k == 0:
                    self.assertEqual(bound, 0)
                    continue

                def scaled(p, k=k, n=n):
                    return 480 * sum(
                        comb(n, i) * p**i * (d - p) ** (n - i) for i in range(k, n + 1)
                    )

                self.assertLessEqual(scaled(bound), d**n)
                self.assertGreater(scaled(bound + 1), d**n)
        self.assertLess(lower(256, 256, 24), 990000)
        self.assertGreaterEqual(lower(1024, 1024, 12), 990000)

    def test_accounting(self):
        results = json.loads((HERE / "sensitivity.json").read_text())
        self.assertEqual(results["field"], "ABSTAIN")
        self.assertEqual(len(results["paired"]), 12)
        self.assertEqual(sum(v["blocks"] for v in results["blanks"].values()), 13)
        for row in results["paired"]:
            self.assertEqual(row["circle"] - row["strip"], row["gain"] - row["loss"])
            self.assertGreaterEqual(
                row["refinement_flip"], abs(row["circle"] - row["fine"])
            )
            for model in ["strip", "circle"]:
                self.assertEqual(row[model + "_lower_ppm"], lower(row[model], 256, 24))


if __name__ == "__main__":
    main()
