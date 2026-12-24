"""Finite-population prefix arithmetic in integer ppm. No outcome lookup."""

from fractions import Fraction

from capacity_v3_math import BETS, UNIT
import useful_learning_gate as gate


FIXED = "fixed-order"
RANDOM = "uniform-without-replacement"


def _product(values):
    while len(values) > 1:
        values = [x * y for x, y in zip(values[::2], values[1::2])] + (
            values[-1:] if len(values) % 2 else [])
    return values[0]


def _exact(terms, alpha):
    """Use 128 times the individual base at every step as common denominator."""
    scale = BETS[-1]
    rhs = alpha.denominator * len(BETS) * _product([scale * d for d, _ in terms])
    total = 0
    for b in BETS:
        total += _product([scale * d + (scale // b) * x for d, x in terms])
        if total * alpha.numerator > rhs:
            return True
    return False


class Finite:
    """One comparison over a fixed population. Local memory only."""

    def __init__(self, size, floor, alpha, mode=FIXED):
        gate.integer(size, 1, gate.MAX_GROUPS_PER_TRIAL, "population size")
        gate.integer(floor, 1 - gate.SCALE, gate.SCALE - 1, "floor")
        gate.require(type(alpha) is Fraction and 0 < alpha < 1, "alpha")
        gate.require(mode in (FIXED, RANDOM), "sampling mode")
        self.mode, self.alpha = mode, alpha
        self.size, self.target = size, size * floor
        self.total = self.seen = 0
        self.evidence = self.certified = self.impossible = None
        self.lower = [UNIT] * len(BETS)
        self.upper = [UNIT] * len(BETS)
        self.threshold = UNIT * len(BETS) * alpha.denominator
        self.terms = []

    def _bet(self, difference, remaining):
        # r * m = target - S, all in integer loss ppm. The draw is still unseen.
        gap = self.target - self.total
        limit = remaining * gate.SCALE
        if gap <= -limit or gap >= limit:
            return
        base = limit + gap
        step = remaining * difference - gap
        self.terms.append((base, step))
        for i, b in enumerate(BETS):
            den = base * b
            num = den + step
            self.lower[i] = self.lower[i] * num // den
            self.upper[i] = -(-self.upper[i] * num // den)
        if (sum(self.lower) * self.alpha.numerator > self.threshold
                or (sum(self.upper) * self.alpha.numerator > self.threshold
                    and _exact(self.terms, self.alpha))):
            self.evidence = self.seen + 1

    def observe(self, difference):
        gate.integer(difference, -gate.SCALE, gate.SCALE, "paired difference")
        remaining = self.size - self.seen
        gate.require(remaining > 0, "population exhausted")
        if self.mode == RANDOM and not (self.evidence or self.certified or self.impossible):
            self._bet(difference, remaining)
        self.total += difference
        self.seen += 1
        tail = (remaining - 1) * gate.SCALE
        if self.total - tail > self.target and self.certified is None:
            self.certified = self.seen
        if self.total + tail <= self.target and self.impossible is None:
            self.impossible = self.seen

    @property
    def supported(self):
        return self.impossible is None and bool(self.certified or self.evidence)

    def snapshot(self):
        radius = (self.size - self.seen) * gate.SCALE
        return dict(size=self.size, seen=self.seen, sum_ppm=self.total,
                    final_sum_bounds_ppm=[self.total - radius, self.total + radius],
                    target_sum_ppm=self.target, first_evidence=self.evidence,
                    first_certified=self.certified, first_impossible=self.impossible)


class PairedPrefix:
    """Atomic observations, alternating strata. Never infer an earlier signal from final data."""

    def __init__(self, size, alpha, mode=FIXED):
        self.arms = tuple(Finite(size, floor, alpha, mode)
                          for floor in (0, 0, -50_000, -50_000))
        self.seen_groups = 0
        self.first_joint = self.first_decisive = None
        self.current = "unresolved"

    def observe(self, parent, reference):
        gate.integer(parent, -gate.SCALE, gate.SCALE, "parent difference")
        gate.integer(reference, -gate.SCALE, gate.SCALE, "reference difference")
        gate.require(max(0, parent, reference) - min(0, parent, reference) <= gate.SCALE,
                     "incompatible shared candidate")
        start = 2 * (self.seen_groups % 2)
        self.arms[start].observe(parent)
        self.arms[start + 1].observe(reference)
        self.seen_groups += 1
        if any(arm.impossible for arm in self.arms):
            self.current = "ruled_out"
        elif all(arm.certified for arm in self.arms):
            self.current = "certified"
        elif all(arm.supported for arm in self.arms):
            self.current = "statistical_only"
        else:
            self.current = "unresolved"
        if self.first_joint is None and self.current in ("certified", "statistical_only"):
            self.first_joint = self.seen_groups
        if self.first_decisive is None and self.current in ("certified", "ruled_out"):
            self.first_decisive = self.seen_groups

    def snapshot(self):
        return dict(observed_groups=self.seen_groups, current=self.current,
                    first_joint_group=self.first_joint, first_decisive_group=self.first_decisive,
                    arms=[arm.snapshot() for arm in self.arms])
