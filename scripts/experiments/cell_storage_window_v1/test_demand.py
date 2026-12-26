"""Exhaustive outcome and small-policy checks without the weighted recursion."""
from itertools import product
from math import fsum
import unittest

from demand import optimize, prior
from placement import GROUPS, outcomes


def enumerate_bits(k, a, law, cap, policy):
    length = k+a-1
    success = launches = waves = 0.
    for p, u in law:
        for bits in product((0, 1), repeat=length+1):
            weight = p*u**sum(bits)*(1-u)**(len(bits)-sum(bits))
            offset, left = 1, cap
            successes = failures = 0
            if not bits[0]:
                while successes < k and failures < a:
                    b = policy[successes, failures, left]
                    if not (0 < b <= len(bits)-offset and left > 0):
                        raise ValueError("invalid live decision")
                    received = sum(bits[offset:offset+b])
                    successes += received
                    failures += b-received
                    offset += b
                    left -= 1
            actual = bool(bits[0]) or successes >= k
            if actual != (bool(bits[0]) or sum(bits[1:]) >= k):
                raise ValueError("changed response")
            success += weight*actual
            launches += weight*offset
            waves += weight*(cap-left)
    return success, launches, waves


class DemandTests(unittest.TestCase):
    def test_exhaustive_small_outcomes_and_moments(self):
        law = ((.07, 0.), (.63, .37), (.27, .94), (.03, 1.))
        for k, a in ((1, 1), (1, 2), (4, 2), (3, 3)):
            for budget in range(1, 5):
                for price in (0., 1.25):
                    r, policy = optimize(k, a, law, budget, price)
                    values = enumerate_bits(k, a, law, budget, policy)
                    for name, v in zip(("success", "block_attempts", "backup_waves"), values):
                        self.assertAlmostEqual(v, r[name], places=12)

    def test_two_wave_optimum_against_all_first_widths(self):
        k, a = 4, 3
        length = k+a-1
        for law in (((.7, .15), (.3, .95)), prior(.03, "six"), prior(.05, "three")):
            for price in (0., .25, 3., 100.):
                result, _ = optimize(k, a, law, 2, price)
                losses = []
                for b in range(1, length+1):
                    policy = {(0, 0, 2): b}
                    policy.update({(j, b-j, 1): length-b for j in range(b+1)})
                    _, work, rounds = enumerate_bits(k, a, law, 2, policy)
                    losses.append(work + price*rounds)
                self.assertAlmostEqual(result["block_attempts"] + price*result["backup_waves"],
                                       min(losses), places=11)

    def test_single_wave_matches_separate_placement_formula(self):
        law = prior(.03, "six")
        for row in outcomes(.03, .9, 1):
            if row["layout"] != "six":
                continue
            groups = GROUPS[row["grouping"]]
            for result, check in (("success", "demanded_block"), ("block_attempts", "mean_block_attempts")):
                value = fsum(k*optimize(k, a, law, 1)[0][result] for k, a in groups)/65
                self.assertAlmostEqual(value, row[check], places=12)

    def test_larger_budget_can_reuse_smaller_policy(self):
        law = prior(.03, "six")
        for k, a in ((10, 2), (5, 1), (14, 4)):
            rows = [optimize(k, a, law, h)[0] for h in range(1, 5)]
            for x, y in zip(rows, rows[1:]):
                self.assertLessEqual(y["block_attempts"], x["block_attempts"] + 1.e-12)
                self.assertAlmostEqual(y["success"], x["success"], places=13)

    def test_invalid_parameters(self):
        for item in ((0, 2, ((1., .5),), 1, 0.), (1, 1, ((.5, .9),), 1, 0.),
                     (2, 2, ((1., 1.01),), 2, 0.), (2, 2, ((1., .7),), 0, 0.),
                     (2, 2, ((1., .7),), 1, -1.)):
            with self.assertRaises(ValueError):
                optimize(*item)


if __name__ == "__main__":
    unittest.main()
