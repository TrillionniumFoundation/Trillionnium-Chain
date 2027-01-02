"""Bounded exact rational log intervals, using atanh and powers-of-two reduction."""
from fractions import Fraction
from .heat_independent_budget import require_budget

MAX_LOG_TERMS = 64


def qadd(a, c, b):
    return b.ratio(b.add(b.mul(a.numerator, c.denominator), b.mul(c.numerator, a.denominator)),
                   b.mul(a.denominator, c.denominator))


def qsub(a, c, b):
    return b.ratio(b.sub(b.mul(a.numerator, c.denominator), b.mul(c.numerator, a.denominator)),
                   b.mul(a.denominator, c.denominator))


def qmul(a, c, b):
    return b.ratio(b.mul(a.numerator, c.numerator), b.mul(a.denominator, c.denominator))


def qdiv(a, c, b):
    b.require(c.numerator > 0, "log_positive_divisor", "ratio", "positive rational required")
    return b.ratio(b.mul(a.numerator, c.denominator), b.mul(a.denominator, c.numerator))


def _unit_log(numerator, denominator, terms, b):
    b.require(denominator <= numerator <= b.mul(2, denominator),
              "log_reduction_domain", "unit_ratio", "[1,2] required")
    t = b.ratio(b.sub(numerator, denominator), b.add(numerator, denominator))
    t2, power, total = qmul(t, t, b), t, Fraction(0)
    for j in range(terms):
        total = qadd(total, qdiv(power, Fraction(2 * j + 1), b), b)
        power = qmul(power, t2, b)
    lower = qmul(Fraction(2), total, b)
    remainder_den = qmul(Fraction(2 * terms + 1), qsub(Fraction(1), t2, b), b)
    remainder = qdiv(qmul(Fraction(2), power, b), remainder_den, b)
    return lower, qadd(lower, remainder, b)


def log_ratio_bounds(numerator, denominator, terms, budget):
    """Return exact containing endpoints; finite terms need not prove a gain."""
    b = require_budget(budget)
    b.integer(numerator); b.integer(denominator)
    b.require(numerator > 0 and denominator > 0,
              "log_positive_ratio", "ratio", "strict positivity")
    b.require(type(terms) is int and 1 <= terms <= MAX_LOG_TERMS,
              "log_terms", "terms", "fixed bounded integer order")
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        below = b.compare(numerator, b.mul(denominator, b.power_two(exponent))) < 0
    else:
        below = b.compare(b.mul(numerator, b.power_two(-exponent)), denominator) < 0
    if below:
        exponent -= 1
    if exponent >= 0:
        scaled_num, scaled_den = numerator, b.mul(denominator, b.power_two(exponent))
    else:
        scaled_num, scaled_den = b.mul(numerator, b.power_two(-exponent)), denominator
    lower, upper = _unit_log(scaled_num, scaled_den, terms, b)
    if exponent:
        lo2, hi2 = _unit_log(2, 1, terms, b)
        factor = Fraction(exponent)
        if exponent > 0:
            lower = qadd(lower, qmul(factor, lo2, b), b)
            upper = qadd(upper, qmul(factor, hi2, b), b)
        else:
            lower = qadd(lower, qmul(factor, hi2, b), b)
            upper = qadd(upper, qmul(factor, lo2, b), b)
    b.require(b.compare(b.mul(lower.numerator, upper.denominator),
                        b.mul(upper.numerator, lower.denominator)) <= 0,
              "log_interval_order", "result", "directed interval")
    return {"lower": lower, "upper": upper, "terms": terms,
            "power_two_exponent": exponent, "floating_log_used": False}
