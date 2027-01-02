"""Finite Cholesky work and independent exact-rational fixed-head readback."""
from fractions import Fraction
import math

from pft_field_contract_v1 import BACKWARD_ERROR_LIMIT, paired_data, real, require

def product(left, right):
    result = real(left * right)
    require(result != 0 or left == 0 or right == 0, "PFT_FIELD_PRODUCT_UNDERFLOW")
    return result

def exact_sum(values):
    # Native readout profile: round each product first, sum these floats exactly,
    # then round once to binary64, ties to even. This does not call BLAS or fsum.
    total = sum((Fraction.from_float(real(x)) for x in values), Fraction())
    try:
        result = real(float(total))
    except OverflowError as error:
        raise ValueError("PFT_FIELD_SUM_RANGE") from error
    require(result != 0 or total == 0, "PFT_FIELD_SUM_UNDERFLOW")
    return result

def dot(left, right):
    require(len(left) == len(right), "PFT_FIELD_DOT_SHAPE")
    return exact_sum(product(a, b) for a, b in zip(left, right))

def divide(numerator, denominator):
    require(denominator != 0, "PFT_FIELD_ZERO_DIVISOR")
    result = real(numerator / denominator)
    require(result != 0 or numerator == 0, "PFT_FIELD_DIVISION_UNDERFLOW")
    return result

def cholesky(a):
    d = len(a)
    require(all(a[i][j] == a[j][i] for i in range(d) for j in range(i)),
            "PFT_FIELD_NOT_SYMMETRIC")
    lower = [[0.0] * d for _ in range(d)]
    for i in range(d):
        for j in range(i + 1):
            residual = exact_sum([a[i][j], -dot(lower[i][:j], lower[j][:j])])
            if i == j:
                require(residual > 0, "PFT_FIELD_NOT_POSITIVE_DEFINITE")
                lower[i][j] = real(math.sqrt(residual))
            else:
                lower[i][j] = divide(residual, lower[j][j])
    return lower

def solve_spd(a, b):
    lower = cholesky(a)
    d, m = len(a), len(b[0])
    intermediate = [[0.0] * m for _ in range(d)]
    weight = [[0.0] * m for _ in range(d)]
    for j in range(m):
        for i in range(d):
            residual = exact_sum([b[i][j], -dot(lower[i][:i], [intermediate[k][j] for k in range(i)])])
            intermediate[i][j] = divide(residual, lower[i][i])
        for i in reversed(range(d)):
            residual = exact_sum([intermediate[i][j],
                -dot([lower[k][i] for k in range(i + 1, d)], [weight[k][j] for k in range(i + 1, d)])])
            weight[i][j] = divide(residual, lower[i][i])
    return weight

def update_equations(parent, pairs):
    d, m = len(parent), len(parent[0])
    x, y, ridge = paired_data(pairs, d, m)
    a = [[exact_sum([dot([row[i] for row in x], [row[j] for row in x]),
                     ridge if i == j else 0.0]) for j in range(d)] for i in range(d)]
    b = [[exact_sum([dot([row[i] for row in x], [row[j] for row in y]),
                     product(ridge, parent[i][j])]) for j in range(m)] for i in range(d)]
    return a, b

def field_value(weight, rows):
    return [[dot(row, [weight[k][j] for k in range(len(weight))])
             for j in range(len(weight[0]))] for row in rows]

def residual_errors(a, b, weight):
    # Independent exact-rational matrix residual; no reuse of Cholesky factors.
    a_exact = [[Fraction.from_float(x) for x in row] for row in a]
    w_exact = [[Fraction.from_float(x) for x in row] for row in weight]
    b_exact = [[Fraction.from_float(x) for x in row] for row in b]
    norm_a = max(sum(map(abs, row)) for row in a_exact)
    errors = []
    for j in range(len(b[0])):
        residual = max(abs(sum(a_exact[i][k] * w_exact[k][j] for k in range(len(a))) - b_exact[i][j])
                       for i in range(len(a)))
        denominator = norm_a * max(abs(row[j]) for row in w_exact) + max(abs(row[j]) for row in b_exact)
        require(denominator != 0 or residual == 0, "PFT_FIELD_ZERO_RESIDUAL_SCALE")
        error = residual / denominator if denominator else Fraction()
        require(error <= BACKWARD_ERROR_LIMIT, "PFT_FIELD_SCIENTIFIC_RESIDUAL")
        errors.append(float(error))
    return errors
