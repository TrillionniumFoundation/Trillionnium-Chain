"""Frozen synthetic experiment. No external traces or authentic trial states."""

from fractions import Fraction
from functools import lru_cache
from itertools import product
import json
from math import sqrt

import numpy as np

import capacity_v3_math as math_gate
from capacity_v3 import PREREG, frozen_prior, remaining_rounds
import useful_learning_gate as gate


HORIZONS = (8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32713)
PATHS = 16_384
FLOORS = (0, 0, -50_000, -50_000)
ALPHA = math_gate.per_comparison(50_000, 1)
# Distinct references draw independently unless an explicit shared arm is used.
FAIR = (-500_000, 500_000, .5)
RETENTION_NULL = (-500_000, 400_000, .5)
LOW = (-40_000, 40_000, .575)
HIGH = (-500_000, 500_000, .506)
STRONG = (-500_000, 500_000, .55)
SCENARIOS = (
    ('all_null', (FAIR, FAIR, RETENTION_NULL, RETENTION_NULL), (0, 1, 2, 3)),
    ('one_null', (100_000, FAIR, 0, 0), (1,)),
    ('shared_null', ((-1_000_000, 1_000_000, .5), 'shared', 0, 0), (0, 1)),
    ('weak_low_variance', (LOW, LOW, 0, 0), ()),
    ('weak_high_variance', (HIGH, HIGH, 0, 0), ()),
    ('stronger', (STRONG, STRONG, 0, 0), ()),
    ('retention_failure', (STRONG, STRONG, -60_000, -60_000), (2, 3)),
    ('dependent_stress', ('persistent', 'shared', 0, 0), None),
    ('drift_stress', ('drift', 'shared', 0, 0), None),
)


def wilson(count):
    z = 1.959963984540054
    p = count / PATHS
    den = 1 + z * z / PATHS
    center = (p + z * z / (2 * PATHS)) / den
    half = z * sqrt((p * (1 - p) + z * z / (4 * PATHS)) / PATHS) / den
    return dict(count=count, proportion=p, wilson95=[max(0., center-half), min(1., center+half)])


@lru_cache(maxsize=None)
def radius(n):
    parent = gate.digest('synthetic-parent')
    plan = gate.Plan(gate.digest('simulation'), gate.digest('family'), gate.digest('paired'),
                     parent, (parent, gate.digest('reference')),
                     (gate.Stratum('gain', 0), gate.Stratum('retain', -50_000)),
                     50_000, 2, 1, tuple((name, 0) for name in gate.COST_FIELDS))
    _, lower, alpha = gate.paired_lower_bound(plan, 1, [0] * n)
    gate.require(alpha == ALPHA, "V2 comparison allocation")
    return -Fraction(lower)


@lru_cache(maxsize=None)
def cutoffs(n, low, high, floor):
    """Minimum high count for each increasing test. n+1 means no crossing."""
    gate.require(low < high, "binary support")
    def minimum(test):
        left, right = -1, n + 1
        while right - left > 1:
            middle = (left + right) // 2
            if test(middle):
                right = middle
            else:
                left = middle
        return right
    h = minimum(lambda k: Fraction(low * (n - k) + high * k, n) - floor > radius(n))
    e = minimum(lambda k: math_gate.exact_above({low: n - k, high: k}, floor, ALPHA))
    return h, e


def constant_test(n, value, floor):
    return value - floor > radius(n), math_gate.exact_above({value: n}, floor, ALPHA)


def drift_test(n):
    counts = {40_000: min(n, 16_356), -40_000: max(0, min(16_356, n - 16_356)),
              0: int(n == 32_713)}
    mean = Fraction(sum(k * v for k, v in counts.items()), n)
    return mean > radius(n), math_gate.exact_above(counts, 0, ALPHA)


def scenario(index):
    label, arms, nulls = SCENARIOS[index]
    random = np.random.Generator(np.random.PCG64(2026122400 + index))
    observed = np.zeros((4, PATHS), dtype=np.int64)
    if label == 'dependent_stress':
        persistent = random.binomial(1, .5, size=PATHS)
    v3 = np.zeros((4, PATHS), dtype=bool)
    history = []
    previous = 0
    for n in HORIZONS:
        fixed = np.zeros((4, PATHS), dtype=bool)
        current = np.zeros_like(fixed)
        for i, (law, floor) in enumerate(zip(arms, FLOORS, strict=True)):
            if isinstance(law, tuple):
                low, high, p = law
                observed[i] += random.binomial(n - previous, p, size=PATHS)
                a, b = cutoffs(n, low, high, floor)
                fixed[i], current[i] = observed[i] >= a, observed[i] >= b
            elif law == 'shared':
                gate.require(i == 1 and floor == FLOORS[0], "unexpected sharing")
                fixed[i], current[i] = fixed[0], current[0]
            elif law == 'persistent':
                a, b = cutoffs(n, -gate.SCALE, gate.SCALE, floor)
                fixed[i], current[i] = n * persistent >= a, n * persistent >= b
            elif law == 'drift':
                fixed[i], current[i] = drift_test(n)
            else:
                fixed[i], current[i] = constant_test(n, law, floor)
        v3 |= current
        record = dict(rounds=n)
        for name, passed in [('v2_fixed', fixed), ('v3_latched', v3)]:
            joint = passed.all(axis=0)
            report = dict(joint=wilson(int(joint.sum())))
            if nulls:
                report['any_null'] = wilson(int(passed[list(nulls)].any(axis=0).sum()))
            if label == 'drift_stress':
                report['exact_joint'] = int(joint[0])
            elif label == 'dependent_stress':
                # The negative path never passes the gain comparison. The positive
                # path, once above a boundary, remains above under this constant law.
                gain = constant_test(n, gate.SCALE, 0)
                retain = constant_test(n, 0, -50_000)
                j = int(name == 'v3_latched')
                report['exact_joint'] = .5 if gain[j] and retain[j] else 0.
            record[name] = report
        history.append(record)
        previous = n
    return dict(label=label, seed=2026122400 + index, null_indices=nulls, looks=history)


def enumerate_signs():
    counts = [0] * 13
    for path in product((-gate.SCALE, gate.SCALE), repeat=12):
        stream = math_gate.Comparison(0, ALPHA)
        accounts = [Fraction(1)] * 8
        first = None
        for t, d in enumerate(path, 1):
            accounts = [a * (1 + Fraction(d, b * gate.SCALE))
                        for a, b in zip(accounts, math_gate.BETS, strict=True)]
            if first is None and sum(accounts) * ALPHA > 8:
                first = t
            gate.require(stream.observe(d) == first, "exact path disagreement")
        counts[first or 0] += 1
    return dict(paths=4096, never=counts[0], first_crossings=counts[1:],
                probability=str(Fraction(4096 - counts[0], 4096)))


def run():
    gate.require(remaining_rounds(len(frozen_prior())) == HORIZONS[-1], "capacity binding")
    return dict(schema="capacity-v3/synthetic-results", preregistration=PREREG,
                numpy=np.__version__, paths_per_scenario=PATHS, alpha=str(ALPHA),
                scope="synthetic only; no authority", enumeration=enumerate_signs(),
                scenarios=[scenario(i) for i in range(len(SCENARIOS))])


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, indent=2))
