"""Change geometry, gain, a single tag or a single brightness value."""

import unittest

from . import overlap as o
from .test_timegate import build


class Trace(unittest.TestCase):
    def test_column_identity(self):
        _, data = build(11)
        initial = o.complete(data, 11)
        move = bytearray(data)
        move[264 + 99] = 46
        self.assertEqual(initial, o.complete(move, 11))
        move[264 + 54] = 37
        self.assertNotEqual(initial[1], o.complete(move, 11)[1])
        self.assertEqual(initial[0], o.complete(move, 11)[0])
        move[264] = 49
        self.assertNotEqual(initial[0], o.complete(move, 11)[0])
        with self.assertRaises(ValueError):
            o.complete(move[:-1], 11)

    def test_scale_and_clock(self):
        x = o.exact_pattern([0, 10, 20], [10, -5, 0])
        self.assertEqual(x, o.exact_pattern([0, 10, 20], [22, -11, 0]))
        self.assertNotEqual(x, o.exact_pattern([0, 10, 20], [11, -5, 0]))
        self.assertNotEqual(x, o.exact_pattern([0, 10, 21], [10, -5, 0]))
        self.assertNotEqual(x, o.exact_pattern([0, 10, 20], [-10, 5, 0]))
        with self.assertRaises(ValueError):
            o.exact_pattern([0, 10, 20], [0, 0, 0])

    def test_units_only(self):
        def sample(time, value):
            row = {
                "printed_time": time,
                "printed_signal": value,
                "relative_scaled": "x",
            }
            return {"all_time": time, "all_signal": value, "blocks": {"0": row}}

        groups = o.repeat(
            {"a": sample("0", "a"), "b": sample("1", "b"), "c": sample("0", "a")}
        )
        self.assertEqual(groups["matching_printed_files"], [["a", "c"]])
        self.assertEqual(groups["distinct_normalized_blocks"], 1)


if __name__ == "__main__":
    unittest.main()
