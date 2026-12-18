"""Optional, exhaustive check of a two-sided difference of two independent means.

The null needs exchangeable group labels. Values are the supplied numbers, including
any rounding already present in floats. This is separate from the released instrument.
"""
import itertools
import math
import re
from fractions import Fraction
from typing import NamedTuple

MAX_OBSERVATIONS = 32
MAX_BITS = 4096
MAX_ALLOCATIONS = 20_000


class Tail(NamedTuple):
    hits: int
    total: int
    probability: Fraction


def _ratio(value):
    if type(value) is int:
        if value.bit_length() > MAX_BITS:
            raise ValueError("integer exceeds 4096 bits")
        return value, 1
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("expected finite floats")
        return value.as_integer_ratio()
    raise TypeError("expected built-in ints or floats, excluding booleans")


def exact_tail(x, y):
    """Count indexed splits at least as extreme as the observed absolute mean gap.

    Accept two nonempty lists. Refuse oversized inputs before enumeration.
    Repeated values still occupy distinct positions. There is no sampling fallback.
    """
    if type(x) is not list or type(y) is not list:
        raise TypeError("expected two lists")
    if not x or not y:
        raise ValueError("each group needs an observation")
    k, n = len(x), len(x) + len(y)
    if n > MAX_OBSERVATIONS:
        raise ValueError("more than 32 observations")
    total = math.comb(n, k)
    if total > MAX_ALLOCATIONS:
        raise ValueError("more than 20000 allocations")

    ratios = [_ratio(v) for v in x + y]
    # Integer and binary float denominators are powers of two.
    scale = max(d for _, d in ratios)
    values = [a * (scale // d) for a, d in ratios]
    grand = sum(values)
    # Multiply both absolute mean differences by scale * k * (n - k).
    # The positive factor is constant across allocations, so equality is exact.
    observed = abs(n * sum(values[:k]) - k * grand)
    hits = sum(abs(n * sum(group) - k * grand) >= observed
               for group in itertools.combinations(values, k))
    return Tail(hits, total, Fraction(hits, total))


MAX_DECIMAL_DIGITS = 500


def _decimal_parts(value):
    """Parse a bounded ASCII decimal without a float or an ambient precision context."""
    if type(value) is not str:
        raise TypeError("expected a plain decimal string")
    # Bound work before parsing, allowing room for a sign and a point.
    if len(value) > MAX_DECIMAL_DIGITS + 2 or not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("expected a plain decimal with at most 500 digits")
    whole, _, fraction = value.partition(".")
    if len(whole.lstrip("+-")) + len(fraction) > MAX_DECIMAL_DIGITS:
        raise ValueError("more than 500 digits")
    return int(whole + fraction), len(fraction)


def decimal_tail(x, y):
    """Use the decimal values as written. Supply two lists of plain decimal strings."""
    if type(x) is not list or type(y) is not list:
        raise TypeError("expected two lists")
    if not x or not y:
        raise ValueError("each group needs an observation")
    if len(x) + len(y) > MAX_OBSERVATIONS:
        raise ValueError("more than 32 observations")
    parts = [_decimal_parts(v) for v in x + y]
    places = max(d for _, d in parts)
    # A common positive multiplier preserves all the comparisons, including ties.
    # At most 999 scaled digits fit the existing 4096-bit input limit.
    scaled = [v * 10 ** (places - d) for v, d in parts]
    return exact_tail(scaled[:len(x)], scaled[len(x):])


if __name__ == "__main__":
    print(exact_tail([1, 2, 3, 4], [5, 6, 7, 8]))
