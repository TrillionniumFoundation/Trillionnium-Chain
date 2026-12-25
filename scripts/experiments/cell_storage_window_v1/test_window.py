import importlib.util
from itertools import product
from math import fsum, prod
import unittest

from window import Release, advance, binomial_tail, metrics, pmf, transitions


def brute_force(steps, persistence, outage, shard_read):
    # Three domains with two shards each. One logical block. Deliberately
    # enumerate an entire domain path and every shard outcome for one read.
    states = list(product(range(2), repeat=3))

    def state_change(before, after):
        return prod((a == b) * persistence + (1-persistence) * (1-outage if b else outage)
                    for a, b in zip(before, after))

    def read(state):
        return fsum(prod(shard_read if bit else (1-shard_read) for bit in bits)
                    for bits in product(range(2), repeat=6)
                    if sum(state[i//2] * bit for i, bit in enumerate(bits)) >= 4)

    rates = {s: read(s) for s in states}
    at_least_one, all_reads = [], []
    for path in product(states, repeat=steps):
        initial = prod((1-outage) if bit else outage for bit in path[0])
        weight = initial * prod(state_change(a, b) for a, b in zip(path, path[1:]))
        all_reads.append(weight * prod(rates[s] for s in path))
        at_least_one.append(weight * (1-prod(1-rates[s] for s in path)))
    return fsum(all_reads), fsum(at_least_one)


class WindowTests(unittest.TestCase):
    def test_exhaustive(self):
        for rho in (0., .73, 1.):
            for steps in (1, 3):
                all_reads, any_read = brute_force(steps, rho, .35, .8)
                m = metrics(Release(1, 1, 0), 3, .35, rho, .8, steps)
                self.assertAlmostEqual(m["all_pass"], all_reads, places=13)
                self.assertAlmostEqual(m["any_pass"], any_read, places=13)

    def test_stationary(self):
        for n in (1, 2, 3, 6):
            for q in (0., .01, .56, 1.):
                for rho in (0., .35, 1.):
                    matrix = transitions(n, q, rho)
                    for row in matrix:
                        self.assertAlmostEqual(sum(row), 1.)
                    initial = pmf(n, 1-q)
                    for x, y in zip(advance(initial, matrix), initial):
                        self.assertAlmostEqual(x, y)

    def test_short_stripe(self):
        # Three data blocks, groups 2+1, one extra for each.
        for p in (0., .33, 1.):
            r = Release(3, 2, 1)
            self.assertEqual(r.stored_shards(), 30)
            self.assertAlmostEqual(r.readable(p), (3*p**2-2*p**3)*(2*p-p**2))
            self.assertAlmostEqual(Release(4, 2, 0).readable(p), p**4)
        self.assertEqual(Release(65, 10, 2).stored_shards(), 474)
        self.assertEqual(Release(65, 10, 0).stored_shards(), 390)

    def test_temporal_limits_and_order(self):
        for d in (1, 2, 3, 6):
            for rho in (0., .9, 1.):
                values = [metrics(Release(65, 10, a), d, .05, rho, .98, 72)
                          for a in (0, 1, 2)]
                for m in values:
                    self.assertLessEqual(m["all_pass"], m["single"] + 1e-12)
                    self.assertLessEqual(m["single"], m["any_pass"] + 1e-12)
                    self.assertLessEqual(m["all_pass"], m["all_pass_ceiling"] + 1e-12)
                    if rho == 0.:
                        self.assertAlmostEqual(m["all_pass"], m["independent_time"], places=12)
                    if rho == 1.:
                        self.assertAlmostEqual(m["all_pass"], fsum(
                            x * y**72 for x, y in zip(pmf(d, .95), m["conditional"])))
                self.assertLessEqual(values[0]["all_pass"], values[-1]["all_pass"] + 1e-12)

    def test_all_or_none(self):
        r = Release(65, 10, 2)
        for outage, read, expected in ((1., 1., 0.), (0., 0., 0.), (0., 1., 1.)):
            m = metrics(r, 6, outage, .99, read, 72)
            for key in ("single", "all_pass", "any_pass"):
                self.assertEqual(m[key], expected)
        self.assertEqual(binomial_tail(3, 4, 1.), 0.)

    def test_bad_configuration(self):
        for r in (Release(True, 2, 2), Release(0, 1, 1), Release(1, 0, 1),
                  Release(1, 129, 0), Release(1, 2, -1), Release(1, 2, 9)):
            with self.assertRaises(ValueError):
                r.readable(1.)
        for args in ((5, 0., 0., .9, 3), (2, -1., 0., .9, 3), (1, 0., 0., float("nan"), 3),
                     (2, .2, .3, .95, 0), (3, .4, float("inf"), .4, 3)):
            with self.assertRaises(ValueError):
                metrics(Release(1, 1, 0), *args)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy not installed")
class ParticleTests(unittest.TestCase):
    def test_extinction_is_counted(self):
        from particles import repeated
        for outage, result in ((0., 1.), (1., 0.)):
            r = repeated(Release(1, 2, 0), 3, outage, .9, 1., 5, 3, 2, 10)
            self.assertEqual(r["estimates"], [result, result])
            self.assertEqual(r["extinct"], 2 if outage else 0)
            self.assertEqual(r["rmse"], 0.)

    def test_reproducible_replicates(self):
        from particles import repeated
        args = (Release(2, 2, 1), 3, .3, .7, .9, 4, 40, 5, 20261225)
        a, b = repeated(*args), repeated(*args)
        self.assertEqual(a, b)
        self.assertEqual(len(a["estimates"]), 5)
        self.assertGreater(a["se"], 0.)


if __name__ == "__main__":
    unittest.main()
