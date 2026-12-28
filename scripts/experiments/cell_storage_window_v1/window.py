"""Conditional retrieval on a fixed set of RS(6,4) and optional parity groups.

One trial is a sequence of retrieval opportunities, not operator-time evidence.
No weight bytes or keys enter the model. No operator, service or placement is
qualified by these calculations. The domain process is stationary, independent
between domains and persistent within a domain. Shard reads are conditionally
independent given the domain state. The peer pool does not change size.
"""
from math import comb, fsum, isfinite
from typing import NamedTuple


def integer(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("integer outside supported range")
    return value


def probability(value):
    if type(value) not in (float, int) or not 0 <= value <= 1 or not isfinite(value):
        raise ValueError("probability required")
    return value


def pmf(n, p):
    return [comb(n, i) * p**i * (1 - p)**(n - i) for i in range(n + 1)]


def binomial_tail(n, k, p):
    if k > n:
        return 0.
    if n == k:
        return p**k
    return min(1., fsum(pmf(n, p)[k:]))


def transitions(domains, outage, persistence):
    """P[i,j] for i online domains now, j online next.

    A domain retains its state with probability persistence and redraws it
    from stationarity otherwise. P(online next | online) and
    P(online next | offline) therefore differ by exactly persistence.
    """
    integer(domains, 1, 6)
    probability(outage)
    probability(persistence)
    keep = 1 - outage * (1 - persistence)
    repair = (1 - outage) * (1 - persistence)
    rows = []
    for i in range(domains + 1):
        row = [0.] * (domains + 1)
        for a, x in enumerate(pmf(i, keep)):
            for b, y in enumerate(pmf(domains - i, repair)):
                row[a + b] += x * y
        rows.append(row)
    return rows


class Release(NamedTuple):
    # Number of distinct required logical blocks after references are shared.
    blocks: int
    group: int
    parity: int

    def validate(self):
        integer(self.blocks, 1, 10**6)
        integer(self.group, 1, 128)
        integer(self.parity, 0, 8)
        return self

    def stored_shards(self):
        self.validate()
        return 6 * (self.blocks + self.parity * ((self.blocks + self.group - 1) // self.group))

    def readable(self, u):
        self.validate()
        probability(u)
        groups, last = divmod(self.blocks, self.group)
        rate = binomial_tail(self.group + self.parity, self.group, u)**groups
        return rate * (binomial_tail(last + self.parity, last, u) if last else 1.)


def advance(mass, matrix):
    return [fsum(x * p for x, p in zip(mass, column)) for column in zip(*matrix)]


def metrics(release, domains, outage, persistence, shard_read, steps):
    release.validate()
    integer(steps, 1, 10000)
    if type(domains) is not int or domains not in (1, 2, 3, 6):
        raise ValueError("domains must divide six")
    probability(shard_read)
    matrix = transitions(domains, outage, persistence)
    initial = pmf(domains, 1 - outage)
    active = [i * (6 // domains) for i in range(domains+1)]
    success = [release.readable(binomial_tail(n, 4, shard_read)) for n in active]
    structural = [float(n >= 4) for n in active]
    def all_pass(rates):
        x = initial
        for t in range(steps):
            if t:
                x = advance(x, matrix)
            x = [a * b for a, b in zip(x, rates)]
        return min(1., fsum(x))
    single = min(1., fsum(a * b for a, b in zip(initial, success)))
    return dict(single=single, all_pass=all_pass(success),
                any_pass=max(0., 1-all_pass([1-u for u in success])),
                all_pass_ceiling=all_pass(structural), independent_time=single**steps,
                expected_missed_reads=steps*(1-single),
                stored_shards=release.stored_shards(), conditional=success)


def simulate(release, domains, outage, persistence, shard_read, steps, trials, seed):
    """Cross-check the count-state recursion by simulating each domain separately.

    Integrate out the shard/stripe reads for each simulated domain path.
    Reuse the path for both window events. Standard errors concern paths.
    """
    import numpy as np
    integer(trials, 2, 1000000)
    integer(seed, 0, 2**32-1)
    exact = metrics(release, domains, outage, persistence, shard_read, steps)
    rates = np.array(exact["conditional"])
    rng = np.random.default_rng(seed)
    states = rng.random((trials, domains)) >= outage
    through, none = np.ones(trials), np.ones(trials)
    for step in range(steps):
        if step:
            # Per-domain, independent online Bernoulli draw. No transition
            # matrix or binomial transition sampler is used here.
            states = rng.random(states.shape) < ((1 - persistence) * (1 - outage) + persistence * states)
        available = rates[states.sum(axis=1)]
        through *= available
        none *= 1 - available
    def measure(values, target):
        observed = float(values.mean())
        return dict(mean=observed, se=float(values.std(ddof=1) / trials**.5),
                    abs_error=abs(observed - target))
    return dict(trials=trials, seed=seed, all_pass=measure(through,exact["all_pass"]),
                any_pass=measure(1-none,exact["any_pass"]))


def study(trials=50000):
    import numpy as np
    rows = []
    for d in (3, 6):
        for rho in (0., .90, .99):
            for a in (0, 2):
                release = Release(65, 10, a)
                args = (release, d, .05, rho, .98, 72)
                rows.append(dict(blocks=65, group=10, parity=a, domains=d,
                                 domain_loss=.05, persistence=rho, shard_success=.98, steps=72,
                                 exact=metrics(*args),
                                 mc=simulate(*args, trials, 20261225 + len(rows))))
    return dict(schema="cell-storage-window-conditional-v1", numpy=np.__version__,
                scope="Hypothetical Markov model. No elapsed operator time or network experiment.",
                actual_operator_hours=0, pn5_qualified=False, rows=rows)


if __name__ == "__main__":
    import json
    from pathlib import Path
    with Path("result.json").open("x") as f:
        json.dump(study(), f, indent=2, allow_nan=False)
        f.write("\n")
