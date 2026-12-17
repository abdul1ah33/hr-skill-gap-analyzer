"""
Kendall's coefficient of concordance (W) for SME rankings of one SJT item.

m raters each rank the same n options (a full permutation, no ties).
    R_j = sum of ranks given to option j
    S   = sum_j (R_j - mean R)^2
    W   = 12 S / (m^2 (n^3 - n))                 0 = no agreement, 1 = identical rankings
    chi-square = m (n - 1) W, df = n - 1         (Kendall & Babington Smith, 1939)
The mean pairwise Spearman correlation between raters is (m W - 1) / (m - 1).

Note: with n = 4 options and m = 3 raters, W = 0.70 gives chi-square 6.3, p ~ 0.10.
Use 5 raters when significance matters (W = 0.70 -> p ~ 0.015).
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class ConcordanceResult:
    w: float
    chi_square: float
    df: int
    p_value: float
    n_raters: int
    mean_ranks: dict[str, float]
    mean_spearman: float


def _regularized_lower_gamma(a: float, x: float) -> float:
    """P(a, x) by series (x < a + 1) or continued fraction (Numerical Recipes, 6.2)."""
    if x <= 0:
        return 0.0
    log_prefix = a * math.log(x) - x - math.lgamma(a)
    if x < a + 1:
        term = total = 1.0 / a
        ap = a
        for _ in range(500):
            ap += 1
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        return total * math.exp(log_prefix)
    # Lentz's continued fraction for Q(a, x)
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return 1.0 - math.exp(log_prefix) * h


def chi_square_sf(x: float, df: int) -> float:
    """P(X >= x) for a chi-square variable with df degrees of freedom."""
    if x <= 0:
        return 1.0
    return max(0.0, min(1.0, 1.0 - _regularized_lower_gamma(df / 2, x / 2)))


def _check(rankings: Sequence[Mapping[str, int]]) -> list[str]:
    if len(rankings) < 2:
        raise ValueError("Kendall's W needs at least 2 raters")
    options = sorted(rankings[0])
    n = len(options)
    for i, ranking in enumerate(rankings, start=1):
        if sorted(ranking) != options:
            raise ValueError(f"rater {i} ranked options {sorted(ranking)}, expected {options}")
        if sorted(ranking.values()) != list(range(1, n + 1)):
            raise ValueError(f"rater {i} did not give ranks 1-{n} exactly once")
    return options


def kendall_w(rankings: Sequence[Mapping[str, int]]) -> ConcordanceResult:
    options = _check(rankings)
    m, n = len(rankings), len(options)
    sums = {o: sum(r[o] for r in rankings) for o in options}
    mean_sum = m * (n + 1) / 2
    s = sum((total - mean_sum) ** 2 for total in sums.values())
    w = 12 * s / (m ** 2 * (n ** 3 - n))
    chi_square = m * (n - 1) * w

    rhos = [
        1 - 6 * sum((a[o] - b[o]) ** 2 for o in options) / (n * (n ** 2 - 1))
        for a, b in combinations(rankings, 2)
    ]
    return ConcordanceResult(
        w=w,
        chi_square=chi_square,
        df=n - 1,
        p_value=chi_square_sf(chi_square, n - 1),
        n_raters=m,
        mean_ranks={o: sums[o] / m for o in options},
        mean_spearman=sum(rhos) / len(rhos),
    )
