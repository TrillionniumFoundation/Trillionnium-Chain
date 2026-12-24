"""Q24 regularized least squares and conditional sample-size arithmetic. No claim owner."""
from collections import Counter
from fractions import Fraction as F
from math import gcd, lcm, prod

import capacity_v3_math as v3
import panel_scenarios as prior
import useful_learning_gate as gate
from useful_learning_gate import require

Q = 1 << 24
PPM = gate.SCALE
FAMILIES = (10, 20, 100)


def solve(matrix, rhs):
    """Solve a small positive-definite fit exactly. Bareiss elimination, then rational substitution."""
    n = len(matrix)
    width = 2
    require(n == len(rhs) and 0 < n <= 65, "fit dimensions")
    data = []
    for row, targets in zip(matrix, rhs, strict=True):
        require(len(row) == n and len(targets) == width
                and all(type(x) is int for x in (*row, *targets)), "integer fit only")
        data.append([*row, *targets])
    require(all(matrix[i][j] == matrix[j][i] for i in range(n) for j in range(i)), "asymmetric")
    divisor = 1
    for i in range(n):
        pivot = data[i][i]
        require(pivot > 0, "nonpositive pivot")
        for j in range(i+1, n):
            factor = data[j][i]
            for k in range(i+1, n+width):
                value, rest = divmod(pivot*data[j][k] - factor*data[i][k], divisor)
                require(not rest, "nonintegral minor")
                data[j][k] = value
        divisor = pivot
    solution = []
    for col in range(width):
        v = [F(0)]*n
        for i in reversed(range(n)):
            rem = data[i][n+col] - sum(data[i][k]*v[k] for k in range(i+1, n))
            v[i] = F(rem, data[i][i])
        require(all(sum(a*b for a, b in zip(row, v, strict=True)) == target[col]
                    for row, target in zip(matrix, rhs, strict=True)), "nonzero fit residual")
        require(all(abs(x) <= 8*Q for x in v), "coefficient range")
        solution.append([round(x) for x in v])
    return solution


def reduce_row(row, basis):
    """Eliminate a binary vector over the rationals using only integral row operations."""
    r = list(row)
    for j, p in sorted(basis.items()):
        if r[j] != 0:
            r = [p[j]*a-r[j]*b for a, b in zip(r, p, strict=True)]
            divisor = gcd(*r)
            if divisor > 1:
                r = [x//divisor for x in r]
    return r


def basis(rows):
    pivots = {}
    for row in rows:
        r = reduce_row(row, pivots)
        if any(r):
            first = next(i for i, x in enumerate(r) if x)
            require(first not in pivots, "dependent pivot")
            pivots[first] = tuple(r)
    return pivots


def first_block(components, family, max_blocks):
    """Exact integer comparison. Sum of nonnegative kth powers is discretely convex."""
    require(family in FAMILIES and 1 <= max_blocks <= gate.MAX_GROUPS_PER_TRIAL, "wrong scenario")
    require(len(components) == len(v3.BETS) and min(components) >= 0, "invalid factors")
    if max(components) <= 1:
        return None
    base = lcm(*(x.denominator for x in components))
    numerators = [x.numerator*(base//x.denominator) for x in components]

    def passes(k):
        return sum(x**k for x in numerators) > len(components)*20*family*base**k

    lo, hi = 0, 1
    while not passes(hi):
        if hi == max_blocks:
            return None
        lo, hi = hi, min(max_blocks, 2*hi)
    while hi-lo > 1:
        mid = (lo+hi)//2
        if passes(mid):
            hi = mid
        else:
            lo = mid
    require(passes(hi) and not passes(hi-1), "minimum mismatch")
    return hi


def best_case(floor, family):
    """Any deterministic test accepting all +1 observations must also face this null atom."""
    p = F(PPM+floor, 2*PPM)
    n, chance = 1, p
    while chance*20*family > 1:
        n, chance = n+1, chance*p
    components = [1+F(PPM-floor, b*(PPM+floor)) for b in v3.BETS]
    return dict(null_atom_lower_bound=n, mixture_minimum=first_block(components, family, 128))


def diagnostic(values, floor, capacity):
    """Each value is one exact task-average paired gain, in [-1,1]."""
    require(len(values) >= 2 and all(type(x) is F and -1 <= x <= 1 for x in values), "task gains")
    require(floor in (-5000, 0), "task threshold")
    ppm = [x*PPM//1 for x in values]
    products = prior.component_products(ppm, floor)
    require(products == tuple(prod(1+F(x-floor, b*(PPM+floor)) for x in ppm)
                              for b in v3.BETS), "bet grid drift")
    n = len(values)
    total = sum(values)
    margin = total - n*F(floor, PPM)
    replacements = 0
    for x in sorted(values, reverse=True):
        if margin <= 0:
            break
        margin -= 1+x
        replacements += 1
    alpha = F(1, 400)
    above = v3.exact_above(Counter(ppm), floor, alpha)
    one_bad = ppm.copy()
    one_bad[one_bad.index(max(ppm))] = -PPM
    blocks = {str(k): first_block(products, k, capacity//n) for k in FAMILIES}
    require(above == (blocks["20"] == 1), "V3 arithmetic drift")
    deletion_means = [(total-x)/(n-1) for x in values]
    return dict(floor_ppm=floor, mean_ppm=float(total*PPM/n),
                rounded_mean_ppm=float(F(sum(ppm), n)), e_value=float(sum(products)/len(products)),
                exceeds_400=above,
                exceeds_400_one_worst_replacement=v3.exact_above(Counter(one_bad), floor, alpha),
                replacements_to_lose_strict_mean_margin=replacements,
                worst_one_mean_ppm=float((total-max(values)-1)*PPM/n),
                deletions_losing_strict_mean_margin=sum(x*PPM <= floor for x in deletion_means),
                minimum_delete_one_mean_ppm=float(min(deletion_means)*PPM),
                blocks_within_single_cap=blocks,
                no_growing_component=max(products) <= 1)
