"""Complete-batch leave-one-out control variate for i.i.d. score samples.

This is a new research context using the FTM1 envelope. Only ScoreBatch
interprets its three blocks. Every slot must share the same frozen context.
"""
from fractions import Fraction
from hashlib import sha256
from struct import pack

from moments import Batch, Moment, Plan, SCALE, require, units

DOMAIN = b"trnm.research.score-moments.v1\0"


class ScoreBatch:
    def __init__(self, context, sizes, axes, max_weight, max_abs, eta):
        require(type(context) is bytes and len(context) == 32, "context")
        require(type(axes) is int and 1 <= axes <= 85, "axes")
        require(type(eta) is Fraction and 0 < eta.numerator < 2**63 and eta.denominator < 2**63,
                "positive rational risk")
        ctx = sha256(DOMAIN + context + pack(">QQ", eta.numerator, eta.denominator)).digest()
        self._plan = Plan(ctx, sizes, axes*3, max_weight, max_abs)
        self._batch = Batch(self._plan)
        self._n = sum(sizes)
        self._eta = eta
        self._axes = axes
        require(self._n > 1, "a second sample is required")

    def summarize(self, slot, observations):
        """Each row is (W, vector D, vector S). Keep the last block unweighted."""
        limit = self._plan.count(slot)
        count, mass = 0, 0
        bound = self._plan.max_abs
        d = self._axes
        accum = [0] * (3*d)
        for w, derivative, score in observations:
            count += 1
            require(count <= limit and len(derivative) == len(score) == d, "shape")
            weight = units(w, 1, self._plan.max_weight)
            mass += weight
            for j in range(d):
                gradient = units(derivative[j], -bound, bound)
                value = units(score[j], -bound, bound)
                accum[j] += weight * gradient
                accum[d+j] += weight * value
                accum[2*d+j] += SCALE * value
        require(count == limit, "unfinished slot")
        return Moment(self._plan.identity, slot, mass, tuple(accum)).encode()

    def add(self, data):
        return self._batch.add(data)

    @property
    def missing(self):
        return self._batch.missing

    @property
    def rounding_error(self):
        base = self._plan.rounding_error
        return base + self._n*(base + Fraction(1, 2*SCALE))/((self._n-1)*self._eta)

    def bounds(self):
        """Sharp coordinate ranges of complete Q32 estimates under the declared box.

        This diagnostic does not finalize a partial batch. It assumes every observed
        report faithfully summarizes its assigned rows. See SCORES.md for the proof.
        """
        z, blocks = self._batch.totals()
        d, n, m = self._axes, self._n, self.missing
        h, r = self._plan.max_abs, self._plan.max_weight
        k = (n-1)*self._eta

        def upper(j, sign):
            a, b, c = (sign*blocks[j+i*d] for i in range(3))

            def value(t):
                # t missing weights at r, m-t at 1. Choose score endpoints
                # according to the sign of n*w - (z + additional mass).
                mass = t*r + (m-t)
                ratio = (a + h*mass + n*(b + h*(t*r - (m-t)))/k)/(z + mass)
                return ratio - (c + h*(2*t-m))/k

            lo, hi = 0, m
            while lo < hi:
                mid = (lo+hi)//2
                if value(mid+1) > value(mid):
                    lo = mid+1
                else:
                    hi = mid
            return value(lo)

        return tuple((-upper(j, -1), upper(j, 1)) for j in range(d))

    def estimate(self):
        """Return A/Z + (N B/Z - C)/((N-1) eta) exactly for the quantized fields."""
        ratios = self._batch.estimate()
        means = self._batch.weighted_mean()
        d = self._axes
        return tuple(ratios[j] + self._n*(ratios[d+j]-means[2*d+j])/((self._n-1)*self._eta)
                     for j in range(d))
