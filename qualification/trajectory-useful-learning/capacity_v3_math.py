"""One-sided anytime evidence for one bounded paired comparison. No authority."""

from fractions import Fraction
from math import gcd, prod

import useful_learning_gate as gate


BETS = (1, 2, 4, 8, 16, 32, 64, 128)
UNIT = 1 << 112


def per_comparison(alpha_ppm, trial):
    gate.integer(alpha_ppm, 1, 100_000, "study allocation")
    gate.integer(trial, 1, 10_000, "attempt")
    return Fraction(alpha_ppm, 4 * gate.SCALE * trial * (trial + 1))


def exact_above(counts, floor, alpha):
    """Exact product comparison on a prefix compressed by paired difference."""
    gate.integer(floor, 1 - gate.SCALE, gate.SCALE, "floor")
    gate.require(type(alpha) is Fraction and 0 < alpha < 1, "alpha")
    base = BETS[-1] * (gate.SCALE + floor)
    common = base
    n = 0
    for x, num in counts.items():
        gate.integer(x, -gate.SCALE, gate.SCALE, "difference")
        gate.integer(num, 0, gate.MAX_GROUPS_PER_TRIAL, "count")
        n += num
        common = gcd(common, x - floor)
    gate.integer(n, 1, gate.MAX_GROUPS_PER_TRIAL, "prefix size")
    base //= common
    rhs = alpha.denominator * len(BETS) * pow(base, n)
    total = 0
    for b in BETS:
        total += prod(pow(base + ((x - floor) // common) * (BETS[-1] // b), count)
                      for x, count in counts.items() if count)
        if total * alpha.numerator > rhs:
            return True
    return False


class Comparison:
    """A mutable local accumulator. Replay it only from a pinned full prefix."""

    def __init__(self, floor, alpha):
        gate.integer(floor, 1 - gate.SCALE, gate.SCALE, "floor")
        gate.require(type(alpha) is Fraction and 0 < alpha < 1, "alpha")
        self.floor = floor
        self.alpha = alpha
        self.threshold = UNIT * len(BETS) * alpha.denominator
        self.lower = [UNIT] * len(BETS)
        self.upper = [UNIT] * len(BETS)
        self.counts = {}
        self.seen = 0
        self.first_crossing = None

    def observe(self, difference):
        gate.integer(difference, -gate.SCALE, gate.SCALE, "difference")
        gate.require(self.seen < gate.MAX_GROUPS_PER_TRIAL, "prefix capacity")
        self.seen += 1
        if self.first_crossing is not None:
            return self.first_crossing
        self.counts[difference] = self.counts.get(difference, 0) + 1
        for i, b in enumerate(BETS):
            den = b * (gate.SCALE + self.floor)
            num = den + difference - self.floor
            self.lower[i] = self.lower[i] * num // den
            self.upper[i] = -(-self.upper[i] * num // den)
        if sum(self.lower) * self.alpha.numerator > self.threshold:
            self.first_crossing = self.seen
        elif sum(self.upper) * self.alpha.numerator > self.threshold:
            # Never round an uncertain threshold test to success or failure.
            if exact_above(self.counts, self.floor, self.alpha):
                self.first_crossing = self.seen
        return self.first_crossing
