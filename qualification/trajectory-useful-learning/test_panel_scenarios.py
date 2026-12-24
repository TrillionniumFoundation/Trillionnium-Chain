"""Synthetic arithmetic controls only. The historical evidence stays immutable."""
from fractions import Fraction
from itertools import product
import unittest

import panel_scenarios as scenarios
import replay_cell_panel as replay
from test_replay_cell_panel import panel
from test_useful_learning_gate import plan
import useful_learning_gate as gate


class ScenarioTests(unittest.TestCase):
    def test_complementary_hit_rounding_matches_gate_for_every_small_error_count(self):
        for n in range(1, 11):
            for c, r in product(range(n + 1), repeat=2):
                row = dict(target=[1] * n, candidate=[1] * c + [0] * (n - c),
                           parent=[1] * r + [0] * (n - r), reference=[0] * n)
                exact, bounded = scenarios.paired_ppm(row, "parent")
                observation = replay._observation(gate.Group("group", "source", "gain"), row)
                self.assertEqual(exact, Fraction((c - r) * gate.SCALE, n))
                self.assertEqual(bounded, observation.reference_losses_ppm[0]
                                 - observation.candidate_loss_ppm)
                self.assertTrue(0 <= exact - bounded < 2)

    def test_fixed_hypothetical_mean_threshold_brackets_actual_gate(self):
        for mean, floor in [(0, -50_000), (19_121, 0), (31_684, -50_000), (500_000, 0)]:
            n = scenarios.minimum_hoeffding_n(mean, floor)
            self.assertLessEqual(gate.paired_lower_bound(plan(), 1, [mean] * (n - 1))[1], floor)
            self.assertGreater(gate.paired_lower_bound(plan(), 1, [mean] * n)[1], floor)
        self.assertIsNone(scenarios.minimum_hoeffding_n(0, 0))
        self.assertIsNone(scenarios.minimum_hoeffding_n(-1, 0))
        self.assertGreater(scenarios.minimum_hoeffding_n(Fraction(97981, 17), 0),
                           gate.MAX_GROUPS_PER_TRIAL)

    def test_exact_products_match_independent_integer_comparison_on_synthetic_samples(self):
        samples = [
            ([-1_000_000, 999_999, 500_000], 0),
            ([0, 0, 0], -50_000),
            ([10_000, -10_000], 0),
            ([0, 250_000, 500_000, -10_000], 0),
        ]
        for changes, floor in samples:
            components = scenarios.component_products(changes, floor)
            # Synthetic arithmetic identity, with no panel, state or observations created.
            first = next((k for k in range(1, 101)
                          if replay.mixture_at_floor(changes * k, floor, scenarios.ALPHA)), None)
            self.assertEqual(scenarios.minimum_mixture_blocks(components, 100), first)

    def test_strict_equality_and_search_ceiling(self):
        equality = (Fraction(160),) * 8
        self.assertIsNone(scenarios.minimum_mixture_blocks(equality, 1))
        self.assertEqual(scenarios.minimum_mixture_blocks(equality, 2), 2)
        self.assertIsNone(scenarios.minimum_mixture_blocks((Fraction(1),) * 8, 400))
        dip = (Fraction(2),) + (Fraction(0),) * 7
        self.assertIsNone(scenarios.minimum_mixture_blocks(dip, 10))
        self.assertEqual(scenarios.minimum_mixture_blocks(dip, 11), 11)

    def test_capacity_binds_inventory_and_both_strata(self):
        self.assertEqual(scenarios.group_capacity(0), 65_536)
        self.assertEqual(scenarios.group_capacity(109), 65_481)
        self.assertEqual(scenarios.group_capacity(131_072), 0)
        for bad in (-1, True, 131_073):
            with self.assertRaises(ValueError):
                scenarios.group_capacity(bad)
        rows = [dict(stratum=s, observed_groups=n, blocks=k)
                for s, n, k in (("gain", 2, 7), ("gain", 2, 4),
                                ("retain", 3, 2), ("retain", 3, 3))]
        self.assertEqual(scenarios._joint(rows, "blocks"),
                         dict(separate_stratum_groups=23, same_multiplier=7, same_multiplier_groups=35))
        rows[0]["blocks"] = None
        self.assertIsNone(scenarios._joint(rows, "blocks"))

    def test_other_panels_cannot_be_relabeled_as_the_historical_observation(self):
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            scenarios.describe(panel())


if __name__ == "__main__":
    unittest.main()
