"""Check the opt-in example without changing the release tests."""
import itertools
import json
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import permutation_exact as example  # noqa: E402
import permutation_record as record  # noqa: E402


def measured_rows():
    rows = []
    for name, transform, x, y in record.samples():
        result = example.exact_tail(x, y)
        rows.append(dict(example=name, transform=transform, hits=result.hits,
                         allocations=result.total, probability=str(result.probability)))
    return rows


class ExactComparison(unittest.TestCase):
    def check_oracle(self, x, y):
        hits, total = record.reference(x, y)
        got = example.exact_tail(x, y)
        self.assertIs(type(got.probability), Fraction)
        self.assertEqual(got, (hits, total, Fraction(hits, total)))

    def test_every_record_and_swap(self):
        expected = json.loads(record.RECORD.read_text(encoding="utf-8"))
        rows = measured_rows()
        self.assertEqual(len(expected), len(rows))
        self.assertEqual(rows, json.loads((HERE / "permutation_exact.json").read_text(encoding="utf-8")))
        for row, (name, transform, x, y) in zip(expected, record.samples()):
            with self.subTest(name=name, transform=transform):
                self.assertEqual((row["example"], row["transform"]), (name, transform))
                self.check_oracle(x, y)
                self.check_oracle(y, x)
                self.assertEqual(example.exact_tail(x, y), example.exact_tail(y, x))

    def test_exact_transformations(self):
        x, y = [1, 2, 3, 4], [5, 6, 7, 8]
        for transform in [lambda v: v, lambda v: v * 2.0**-44, lambda v: v + 2**55,
                          lambda v: -v * 8 + 2, lambda v: v * 2.0**-1074]:
            with self.subTest(first=transform(1)):
                self.assertEqual(example.exact_tail(list(map(transform, x)), list(map(transform, y))),
                                 (2, 70, Fraction(1, 35)))

    def test_repeated_positions_and_ties(self):
        self.assertEqual(example.exact_tail([1, 1], [1, 1]), (6, 6, Fraction(1)))
        self.assertEqual(example.exact_tail([0, 0], [1, 1]), (2, 6, Fraction(1, 3)))
        for values in itertools.product([-1, 0, 1], repeat=4):
            for split in (1, 2, 3):
                with self.subTest(values=values, split=split):
                    self.check_oracle(list(values[:split]), list(values[split:]))

    def test_supplied_floats(self):
        self.check_oracle([0.1, -0.25], [0.3, 0, 0.125])
        self.check_oracle([sys.float_info.max, -1], [2.0**-1074, 0.0])
        shifted = [2**55 + i for i in range(1, 9)]
        rounded = list(map(float, shifted))
        self.assertLess(len(set(rounded)), len(set(shifted)))
        self.check_oracle(rounded[:4], rounded[4:])
        collapsed = [float(2**60 + i) for i in range(1, 9)]
        self.assertEqual(len(set(collapsed)), 1)
        self.assertEqual(example.exact_tail(collapsed[:4], collapsed[4:]), (70, 70, Fraction(1)))

    def test_largest_supported_sizes(self):
        self.assertEqual(example.MAX_ALLOCATIONS, 20000)
        # Nearest attainable allocation counts below and above the cap.
        counts = {math.comb(n, k) for n in range(2, 33) for k in range(1, n)}
        self.assertEqual(max(c for c in counts if c <= 20000), 19448)
        self.assertEqual(min(c for c in counts if c > 20000), 20349)
        self.assertEqual(example.exact_tail([0]*7, [1]*10), (1, 19448, Fraction(1, 19448)))
        self.assertEqual(example.exact_tail([0], [0]*31), (32, 32, Fraction(1)))
        self.check_oracle([-(1 << 4095)], [(1 << 4096) - 1, 2.0**-1074])

    def test_refuse_before_enumeration(self):
        with patch.object(example.itertools, "combinations", side_effect=AssertionError("enumerated")) as calls:
            for x, y in [([0]*5, [0]*16), ([0]*16, [1]*16), ([1], [1]*32),
                         ([], [1]), ([1], []), ([0], [1 << 4096]), ([-(1 << 4096)], [2]),
                         ([math.inf], [1]), ([1], [-math.inf]), ([1], [math.nan])]:
                with self.subTest(sizes=(len(x), len(y))):
                    with self.assertRaises(ValueError):
                        example.exact_tail(x, y)
            for x, y in [([False], [2]), ([1], [True]), ((1,), [1]), ([2], "1"),
                         (["3"], [1]), ([1], [Fraction(1, 2)]), ([None], [1])]:
                with self.assertRaises(TypeError):
                    example.exact_tail(x, y)
            calls.assert_not_called()


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ExactComparison))
    failed = {getattr(case, "test_case", case).id() for case, _ in result.errors + result.failures}
    print("Exact comparison: %d/%d passed" % (max(0, result.testsRun - len(failed)), result.testsRun))
    sys.exit(0 if result.wasSuccessful() else 1)
