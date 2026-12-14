import unittest
import trial


class Red(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(trial.proof()["eligible"], [0, 1, 26, 27, 28])
        cases = trial.draws()
        self.assertEqual(len(cases), 2053)
        self.assertEqual(len({r[:2] for r in cases}), 1029)
        self.assertEqual(
            trial.sha256(trial.encode(cases)).hexdigest(),
            "098931a559c0e3e31d7bc1d7a7ea8ee92d2a4265d810b5848d5358aa77899bdf",
        )
        for f in trial.COUNTS:
            self.assertEqual(
                sorted(j for i, x, k, j in cases if k == f), list(range(1024))
            )

    def test_conditional(self):
        for bad in ([float("nan")], [float("inf")], [1, 999.99, 1], [-1, 0, 1]):
            with self.assertRaises(ValueError):
                trial.normalize(bad, {999.99})
        self.assertEqual(trial.normalize([2, 2, 0.01], set()), [1, 1, 0.005])

    def test_shutter(self):
        native = [1.0] * 24101

        def box(t, exposure):
            self.assertEqual(exposure, 0.01)
            return float(abs(t) < 0.105)

        for x in (3, 238):
            p = trial.inject(native, box, x, 1)
            q = trial.inject(native, box, x, 0.5)
            self.assertEqual(sum(v < 1 for v in p), 21)
            self.assertAlmostEqual(1 - p[x * 100], 2 * (1 - q[x * 100]))
        self.assertTrue(all(y == 1 for y in native))


if __name__ == "__main__":
    unittest.main()
