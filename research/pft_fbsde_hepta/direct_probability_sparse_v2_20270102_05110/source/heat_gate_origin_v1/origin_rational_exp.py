"""Finite rational exp enclosures; independent of producer and Gaussian libm."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv

MAX_EXP_BITS = 128


def qcmp(a, c, budget):
    return budget.compare(budget.mul(a.numerator, c.denominator),
                          budget.mul(c.numerator, a.denominator))


def qmin(a, c, budget):
    return a if qcmp(a, c, budget) <= 0 else c


def qmax(a, c, budget):
    return a if qcmp(a, c, budget) >= 0 else c


def qabs(a, budget):
    budget.integer(a.numerator)
    budget.start("origin_absolute", abs(a.numerator).bit_length())
    numerator = budget.finish("origin_absolute", abs(a.numerator))
    return budget.ratio(numerator, a.denominator)


def _checked(value, budget, field):
    budget.require(type(value) is Fraction, "origin_rational_type", field,
                   "exact Fraction required; bool/float/int not accepted")
    budget.integer(value.numerator, field + ".numerator")
    budget.integer(value.denominator, field + ".denominator")
    return value


def stable_exp_bounds(argument, exp_bits, budget):
    """Contain exp(-argument), with finite branches and preoperation budgets."""
    b = require_budget(budget)
    a = _checked(argument, b, "argument")
    b.require(a.numerator >= 0, "origin_negative_exponent", "argument", "A>=0")
    b.require(type(exp_bits) is int and 1 <= exp_bits <= MAX_EXP_BITS,
              "origin_exp_bits", "exp_bits", "fixed profile 1..128")
    zeta = b.ratio(1, b.power_two(exp_bits))
    zero, one = Fraction(0), Fraction(1)
    if a.numerator == 0:
        lower, upper, terms, branch = one, one, 0, "zero_anchor"
    elif qcmp(a, Fraction(exp_bits), b) >= 0:
        lower, upper, terms, branch = zero, zeta, 0, "proved_tail"
    else:
        terms = 6 * exp_bits
        term, total = one, one
        for j in range(1, terms):
            term = qdiv(qmul(term, a, b), Fraction(j), b)
            total = qadd(total, term, b)
        next_term = qdiv(qmul(term, a, b), Fraction(terms), b)
        tail = qmul(Fraction(2), next_term, b)
        lower = qdiv(one, qadd(total, tail, b), b)
        upper = qdiv(one, total, b)
        branch = "finite_taylor"
    width = qsub(upper, lower, b)
    b.require(qcmp(lower, zero, b) >= 0 and qcmp(upper, one, b) <= 0 and
              qcmp(width, zero, b) >= 0 and qcmp(width, zeta, b) <= 0,
              "origin_exp_interval", "result", "proved ordered width and range")
    return {"lower": lower, "upper": upper, "width": width, "requested_width": zeta,
            "argument": a, "exp_bits": exp_bits, "taylor_terms": terms,
            "branch": branch, "floating_exp_used": False}


def midpoint(bounds, budget):
    return qdiv(qadd(bounds["lower"], bounds["upper"], budget), Fraction(2), budget)


def total(values, budget):
    result = Fraction(0)
    for value in values:
        result = qadd(result, value, budget)
    return result


def tv_distance(left, right, budget):
    budget.require(len(left) == len(right) and len(left) > 0,
                   "origin_probability_shape", "TV", "matching complete probability rows")
    distance = total((qabs(qsub(a, c, budget), budget) for a, c in zip(left, right)), budget)
    return qdiv(distance, Fraction(2), budget)
