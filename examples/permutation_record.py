"""Reproduce the unit comparison from 2026-12-16. This script needs no companion."""
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "research" / "flinch"))
from flinch import stats  # noqa: E402

RECORD = HERE / "permutation_record.json"


def samples():
    for name, a, b in [
        ("ST7", [1, 2, 3], [4, 5, 6]),
        ("separated", [1, 2, 3, 4], [5, 6, 7, 8]),
        ("tied", [1, 1, 1], [1, 1, 1]),
        ("mixed", [1, 3, 5], [2, 4, 6]),
        ("unbalanced", [1, 2], [3, 4, 5]),
    ]:
        for transform, convert in [
            ("original", lambda z: z),
            ("powers-of-two", lambda z: z * 2.0**-44),
            ("integer-offset", lambda z: z + 2**55),
            ("restored", lambda z: z),
        ]:
            yield name, transform, list(map(convert, a)), list(map(convert, b))


def reference(x, y):
    """Independent oracle for tiny fixtures. Use bit masks and two rational means."""
    values = list(map(Fraction, x + y))
    if len(values) > 10:
        raise ValueError("reference restricted to small fixtures")

    def distance(mask):
        left, right = Fraction(), Fraction()
        for i, value in enumerate(values):
            if mask & (1 << i):
                left += value
            else:
                right += value
        return abs(left / len(x) - right / len(y))

    observed = distance((1 << len(x)) - 1)
    tail = [distance(mask) >= observed for mask in range(1 << len(values))
            if mask.bit_count() == len(x)]
    return sum(tail), len(tail)


def observations():
    rows = []
    for name, transform, x, y in samples():
        diff, p, method = stats.permutation_test(x, y)
        hits, total = reference(x, y)
        # Strings preserve the large integers even for readers that parse numbers as doubles.
        rows.append(dict(example=name, transform=transform, x=list(map(str, x)), y=list(map(str, y)),
                         frozen_difference=diff, frozen_p=p, method=method,
                         reference_hits=hits, allocations=total))
    return rows


def verify():
    expected = json.loads(RECORD.read_text(encoding="utf-8"))
    actual = observations()
    if not actual or actual != expected:
        raise SystemExit("Historical comparison differs. Preserve the record and investigate.")
    different = sum(row["frozen_p"] != row["reference_hits"] / row["allocations"] for row in actual)
    print(f"{different} frozen probabilities differ from the rational comparison.")
    print(f"Reproduced records: {len(actual)}/{len(expected)} passed")


if __name__ == "__main__":
    verify()
