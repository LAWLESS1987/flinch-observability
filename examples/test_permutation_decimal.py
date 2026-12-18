"""Check the two input contracts on identical written values. No study data."""
import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import permutation_exact as example  # noqa: E402
import permutation_record as record  # noqa: E402


CASES = [
    (["0.3", "0.0"], ["0.1", "0.2", "1.0", "1.0"]),
    (["1.0000000000000000"] * 2, ["1.0000000000000001"] * 2),
]


def observations():
    """Keep the literal inputs and both kinds of result side by side."""
    for x, y in CASES:
        floats = list(map(float, x)), list(map(float, y))
        fractions = list(map(Fraction, x)), list(map(Fraction, y))
        yield dict(x=x, y=y, binary=list(example.exact_tail(*floats)[:2]),
                   decimal=list(example.decimal_tail(x, y)[:2]),
                   binary_reference=list(record.reference(*floats)),
                   decimal_reference=list(record.reference(*fractions)))


class DecimalInputs(unittest.TestCase):
    def test_binary_is_preserved(self):
        for (x, y), hits, total in zip(CASES, (4, 6), (15, 6)):
            with self.subTest(x=x):
                self.assertEqual(example.exact_tail(list(map(float, x)), list(map(float, y))),
                                 (hits, total, Fraction(hits, total)))

    def test_decimal_ties(self):
        for (x, y), hits, total in zip(CASES, (5, 2), (15, 6)):
            with self.subTest(x=x):
                expected = (hits, total, Fraction(hits, total))
                self.assertEqual(example.decimal_tail(x, y), expected)
                self.assertEqual(example.decimal_tail(y, x), expected)
        self.assertEqual(example.exact_tail([3, 0], [1, 2, 10, 10]), (5, 15, Fraction(1, 3)))

    def test_ledger_and_reference(self):
        rows = list(observations())
        self.assertEqual(rows, json.loads((HERE / "permutation_decimal.json").read_bytes()))
        for row in rows:
            for mode in ("binary", "decimal"):
                self.assertEqual(row[mode], row[mode + "_reference"])

    def test_scale_sign_and_limits(self):
        for x, y in [
            (["-00.30", "0"], ["-0.1", "-0.200", "-1", "-1.00"]),
            (["+3.010", "-0", "+0.1"], ["0.07", "-0.02"]),
            (["9" * 500], ["0." + "0" * 498 + "1", "1"]),
            # FLINCH-DECIMAL-LIMIT-2026-12-18. Neither sign nor point consumes a digit.
            (["+0." + "0" * 498 + "1"], ["0", "1"]),
            (["-0.0", "+0"], ["0000.00", "0.0"]),
        ]:
            with self.subTest(x=x):
                expected = record.reference(list(map(Fraction, x)), list(map(Fraction, y)))
                self.assertEqual(example.decimal_tail(x, y), (*expected, Fraction(*expected)))
        self.assertEqual(example.decimal_tail(["1"], ["1"] * 31), (32, 32, Fraction(1)))

    def test_invalid_before_enumeration(self):
        with patch.object(example.itertools, "combinations", side_effect=AssertionError("enumerated")):
            for bad in ("", " 1", "1 ", "1\n", "+", "--0", ".", ".1", "1.", "1.0.1",
                        "1_0", "1e-3", "NaN", "-inf", "1/3", "\uff11", "9" * 501, "0." + "1" * 500):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    example.decimal_tail(["1"], [bad])
            for bad in (True, None, 1, 1.0, Fraction(1, 3), b"1"):
                with self.subTest(bad=bad), self.assertRaises(TypeError):
                    example.decimal_tail([bad], ["1"])
            with self.assertRaises(TypeError):
                example.decimal_tail(("1",), ["2"])
            for x, y in [([], ["1"]), (["1"], []), (["1"] * 5, ["1"] * 16), (["1"], ["0"] * 32)]:
                with self.assertRaises(ValueError):
                    example.decimal_tail(x, y)


if __name__ == "__main__":
    if sys.argv[1:] == ["--json"]:
        print(json.dumps(list(observations()), indent=1))
    else:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(DecimalInputs)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        bad = {getattr(case, "test_case", case).id() for case, _ in result.errors + result.failures}
        print("Decimal cases: %d/%d passed" % (result.testsRun - len(bad), result.testsRun))
        sys.exit(0 if result.wasSuccessful() else 1)
