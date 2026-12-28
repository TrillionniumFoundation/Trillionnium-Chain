"""Independent finite arithmetic controls; no blocks, traffic or work proving."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

import native_consensus_reference_v1 as native_reference
import native_target_credit_moments_v1 as component

SOURCE_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Leaf:
    probability: F
    history: tuple[int, ...]
    score: int
    compensator: F
    charge: int
    final_evalue: F
    crossed: bool


def literal_credit(cardinality: int, target: int) -> int:
    """Independent small-domain quotient, counted as complete disjoint groups."""
    return sum(1 for _ in range(target + 1, cardinality + 1, target + 1))


def finite_tree(*, bits: int, horizon: int, tilt: F, allowance: F,
                budget: int | None = None, stop_score: int | None = None
                ) -> list[Leaf]:
    """All outcomes for one preregistered history-dependent controller.

    The next target uses completed previous outcomes only. Full-query charge is
    paid before either outcome. No native retarget history, mining, timestamps,
    network traffic or optimized policy is constructed.
    """
    if not 4 <= bits <= 8 or not 0 <= horizon <= 8:
        raise ValueError("finite independent tree bound")
    profile = component.half_limit_profile(bits)
    q = 1 << bits
    leaves: list[Leaf] = []

    def visit(history: tuple[int, ...], probability: F, score: int,
              compensator: F, charge: int, normalizer: F,
              crossed: bool) -> None:
        next_charge = 1 + (len(history) % 2)
        exhausted = budget is not None and charge + next_charge > budget
        stopped = stop_score is not None and score >= stop_score
        evalue = tilt ** score / normalizer
        crossed = crossed or evalue >= 1 / allowance
        if len(history) == horizon or exhausted or stopped:
            leaves.append(Leaf(probability, history, score, compensator,
                               charge, evalue, crossed))
            return
        target = profile.pow_limit if history and history[-1] else q // 3
        law = profile.law(target)
        hit_count = sum(ticket <= target for ticket in range(q))
        p = F(hit_count, q)
        w = literal_credit(q, target)
        next_compensator = compensator + p * w
        next_normalizer = normalizer * law.moment(tilt)
        visit(history + (0,), probability * (1 - p), score,
              next_compensator, charge + next_charge, next_normalizer, crossed)
        visit(history + (1,), probability * p, score + w,
              next_compensator, charge + next_charge, next_normalizer, crossed)

    visit((), F(1), 0, F(0), 0, F(1), False)
    return leaves


class ArithmeticControls(unittest.TestCase):
    def test_exhaustive_small_domain_means_and_minima(self) -> None:
        targets = tickets = 0
        for bits in range(4, 13):
            profile = component.half_limit_profile(bits)
            q = 1 << bits
            means = []
            for target in range(1, profile.pow_limit + 1):
                count = sum(ticket <= target for ticket in range(q))
                w = literal_credit(q, target)
                mean = F(count * w, q)
                law = profile.law(target)
                self.assertEqual(law.credit, w)
                self.assertEqual(law.probability, F(count, q))
                self.assertEqual(law.mean, mean)
                self.assertEqual(1 - law.mean, F(q % (target + 1), q))
                self.assertGreater(law.mean, F(2, 3))
                self.assertLessEqual(law.mean, 1)
                means.append(mean)
                targets += 1
                tickets += q
            self.assertEqual(min(means), component.half_limit_minimum_mean(profile))
            self.assertEqual(max(means), 1)
        self.assertEqual(targets, 4079)
        self.assertEqual(tickets, 11176592)
        print(f"FINITE_CONTROL targets={targets} enumerated_tickets={tickets}", flush=True)

    def test_native_initial_parameters_are_exact(self) -> None:
        profile = component.half_limit_profile()
        law = profile.law(profile.pow_limit)
        self.assertEqual(law.credit, 2)
        self.assertEqual(law.probability, F(1, 2))
        self.assertEqual(law.mean, 1)
        self.assertEqual(law.variance, 1)

    def test_native_credit_matches_existing_independent_reference(self) -> None:
        profile = component.half_limit_profile()
        q = 1 << 256
        targets = {1, 2, 3, profile.pow_limit, q // 3}
        targets.update(q // d - 1 for d in (2, 3, 4, 5, 7, 8, 16, 31, 64, 257))
        for target in sorted(targets):
            self.assertEqual(profile.law(target).credit, native_reference.work(target))

    def test_exact_native_minimum_uses_inclusive_remainder(self) -> None:
        profile = component.half_limit_profile()
        q = 1 << 256
        value = component.half_limit_minimum_mean(profile)
        self.assertEqual(q % 3, 1)
        self.assertEqual(value, F(2, 3) + F(4, 3 * q))
        self.assertEqual(profile.law(q // 3).mean, value)
        self.assertEqual(profile.law(q // 3).credit, 2)
        self.assertGreater(value, F(2, 3))
        self.assertLess(value, F(3, 4))
        self.assertGreater(profile.law(q // 3 - 1).mean, value)
        self.assertGreater(profile.law(q // 3 + 1).mean, value)

    def test_division_residue_and_moment_domains_are_separate(self) -> None:
        profile = component.half_limit_profile()
        q = 1 << 256
        hardest = profile.law(1)
        self.assertEqual(hardest.credit, q // 2)
        self.assertEqual(hardest.mean, 1)
        self.assertEqual(hardest.variance, q // 2 - 1)
        self.assertEqual(hardest.moment(F(1)), 1)
        with self.assertRaisesRegex(ValueError, "materialization"):
            hardest.moment(F(3, 2))
        self.assertEqual(hardest.credit, native_reference.work(1))

    def test_function_domain_does_not_override_profile_target_limit(self) -> None:
        profile = component.half_limit_profile()
        all_ones = (1 << 256) - 1
        self.assertEqual(native_reference.work(all_ones), 1)
        with self.assertRaisesRegex(ValueError, "selected nonzero profile"):
            profile.law(all_ones)
        for value in (0, -1, True, 1.0):
            with self.assertRaises(ValueError):
                profile.law(value)

    def test_other_profile_does_not_inherit_half_limit_exact_minimum(self) -> None:
        other = component.TicketProfile(8, 63)
        with self.assertRaisesRegex(ValueError, "half-limit"):
            component.half_limit_minimum_mean(other)


class MomentControls(unittest.TestCase):
    def test_moments_and_variance_from_literal_ticket_population(self) -> None:
        for bits in range(4, 8):
            q = 1 << bits
            profile = component.half_limit_profile(bits)
            for target in range(1, profile.pow_limit + 1):
                law = profile.law(target)
                w = literal_credit(q, target)
                outcomes = [w if ticket <= target else 0 for ticket in range(q)]
                mean = F(sum(outcomes), q)
                variance = sum((F(x) - mean) ** 2 for x in outcomes) / q
                self.assertEqual(law.variance, variance)
                for z in (F(1, 2), F(1), F(3, 2), F(2)):
                    self.assertEqual(law.moment(z), sum(z ** x for x in outcomes) / q)

    def test_predictable_adaptive_full_tree_preserves_exact_expectation(self) -> None:
        for z in (F(2, 3), F(3, 2)):
            leaves = finite_tree(bits=6, horizon=8, tilt=z, allowance=F(1, 4))
            self.assertEqual(len(leaves), 256)
            self.assertEqual(sum(leaf.probability for leaf in leaves), 1)
            self.assertEqual(sum(leaf.probability * leaf.final_evalue for leaf in leaves), 1)
            self.assertEqual(sum(leaf.probability * leaf.score for leaf in leaves),
                             sum(leaf.probability * leaf.compensator for leaf in leaves))

    def test_bounded_stopping_keeps_compensator_and_all_attempt_charges(self) -> None:
        leaves = finite_tree(bits=4, horizon=8, tilt=F(3, 2), allowance=F(1, 4),
                             budget=7, stop_score=4)
        expected_score = sum(leaf.probability * leaf.score for leaf in leaves)
        expected_compensator = sum(leaf.probability * leaf.compensator for leaf in leaves)
        expected_attempts = sum(leaf.probability * len(leaf.history) for leaf in leaves)
        minimum = component.half_limit_minimum_mean(component.half_limit_profile(4))
        self.assertTrue(all(leaf.charge <= 7 for leaf in leaves))
        self.assertTrue(all(len(leaf.history) <= leaf.charge for leaf in leaves))
        self.assertEqual(sum(leaf.probability for leaf in leaves), 1)
        self.assertEqual(expected_score, expected_compensator)
        self.assertGreaterEqual(expected_score, minimum * expected_attempts)
        self.assertLess(expected_score, expected_attempts)
        self.assertLessEqual(expected_attempts, 7)
        self.assertEqual(sum(leaf.probability * leaf.final_evalue for leaf in leaves), 1)

    def test_both_tilt_directions_obey_fixed_allowance_anytime_control(self) -> None:
        positive = 0
        for z in (F(2, 3), F(3, 2), F(2)):
            for allowance in (F(1, 2), F(1, 4), F(1, 8)):
                leaves = finite_tree(bits=5, horizon=8, tilt=z, allowance=allowance)
                observed = sum(leaf.probability for leaf in leaves if leaf.crossed)
                positive += int(observed > 0)
                self.assertLessEqual(observed, allowance)
        self.assertGreater(positive, 0)

    def test_fixed_prior_mixture_has_unit_expectation(self) -> None:
        first = finite_tree(bits=5, horizon=6, tilt=F(2, 3), allowance=F(1, 4))
        second = finite_tree(bits=5, horizon=6, tilt=F(3, 2), allowance=F(1, 4))
        by_history = {leaf.history: leaf for leaf in second}
        mixture_mean = F(0)
        posthoc_max_mean = F(0)
        for left in first:
            right = by_history[left.history]
            self.assertEqual(left.probability, right.probability)
            mixture_mean += left.probability * (
                F(1, 3) * left.final_evalue + F(2, 3) * right.final_evalue)
            posthoc_max_mean += left.probability * max(left.final_evalue, right.final_evalue)
        self.assertEqual(mixture_mean, 1)
        self.assertGreater(posthoc_max_mean, 1)

    def test_path_product_is_not_a_claim_of_predictability(self) -> None:
        profile = component.half_limit_profile(6)
        laws = (profile.law(21), profile.law(31), profile.law(15))
        expected = F(1)
        for law in laws:
            count = sum(ticket <= law.target for ticket in range(64))
            w = literal_credit(64, law.target)
            expected *= F(64 - count, 64) + F(count, 64) * F(3, 2) ** w
        self.assertEqual(component.normalizer_product(laws, F(3, 2)), expected)
        self.assertEqual(component.normalizer_product((), F(3, 2)), 1)
        with self.assertRaises(ValueError):
            component.normalizer_product((), F(0))

    def test_finite_materialization_guards_do_not_issue_native_verdicts(self) -> None:
        law = component.half_limit_profile(8).law(1)
        with self.assertRaises(ValueError):
            law.moment(F(0))
        with self.assertRaises(ValueError):
            law.moment(1)
        with self.assertRaisesRegex(ValueError, "materialization"):
            law.moment(F(1 << 1024, 3))
        with self.assertRaisesRegex(ValueError, "finite path"):
            component.normalizer_product((law,) * 17, F(3, 2))


class ScopeControls(unittest.TestCase):
    def test_current_profile_never_claims_native_execution_or_qualification(self) -> None:
        result = component.report(SOURCE_ROOT)
        self.assertEqual(result["status"], "CONDITIONAL_MATHEMATICS_ONLY")
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        self.assertEqual(len(result["selected_source"]["files"]), 3)
        self.assertFalse(any(result["qualifications"].values()))
        self.assertEqual(len(result["arithmetic_controls"]), 9)


if __name__ == "__main__":
    source_arg = sys.argv[1:]
    if len(source_arg) > 1 or (source_arg and source_arg[0].startswith("-")):
        raise SystemExit("usage: test_native_target_credit_moments_v1.py [source-root]")
    if source_arg:
        SOURCE_ROOT = Path(source_arg[0])
    unittest.main(argv=[sys.argv[0]], verbosity=2)
