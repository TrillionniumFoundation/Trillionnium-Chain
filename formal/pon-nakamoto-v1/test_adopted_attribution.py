"""Controls on the original bounded adapter fixtures and independent permutations."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from itertools import permutations
from math import factorial
import unittest

import adopted_attribution as selected
from evaluation_bundle import artifact_id
import model_attribution as model
import test_model_attribution as original


def as_fraction(pair):
    return Fraction(int(pair[0]), int(pair[1]))


class SelectedAttributionTests(unittest.TestCase):
    def setUp(self):
        self.parent = original.fixture_parent()
        self.contract = model.integer_linear_contract(self.parent)
        self.rows = original.fixture_rows()
        self.bundle = original.identity("fixed-panel")

    def freeze(self, weights, origins=None, caps=None, perturbation=0, copies=()):
        items, sources = [], {}
        for i, (coord, weight) in enumerate(weights):
            name = original.identity(str(i))
            adapter = original.adapter(self.contract, coord, weight, alternate=i in copies)
            items.append(dict(id=name, adapter=adapter))
            sources[name] = original.identity("owner-" + str(origins[i] if origins else i))
        limits = {s: (caps[i] if caps else 1_000_000) for i, s in enumerate(sources.values())}
        raw, digest = model.freeze_attribution_plan(
            parent=self.parent, evaluation_bundle=self.bundle, partition="evaluation",
            rows=self.rows, submissions=items, admitted_sources=sources,
            source_caps=limits, perturbation_linf=perturbation)
        self.raw = raw
        self.plan = model.verify_attribution_plan(raw, digest)
        self.digest = digest

    def replay(self, mask):
        snapshot = model._subset_model(self.plan, mask)
        group_ids = tuple(g["id"] for i, g in enumerate(self.plan["groups"]) if mask & (1 << i))
        self.expected = selected.Selection(
            self.digest, artifact_id(self.parent), self.bundle, artifact_id(snapshot), group_ids)
        self.reported = model.evaluate_attribution_plan(
            self.raw, self.digest, self.rows, candidate_mask=mask)
        return selected.describe_selection(self.raw, self.expected, self.rows, self.reported)

    def test_joint_complementarity_cannot_be_claimed_by_a_single_member(self):
        self.freeze([(0, 5), (1, 5)])
        for mask in (0, 1, 2, 3):
            result = self.replay(mask)
            self.assertEqual([r["finite_group_shapley"] for r in self.reported["attribution"]],
                             [["1", "2"], ["1", "2"]])
            self.assertEqual(result["all_groups_gain"], ["1", "1"])
            self.assertEqual(as_fraction(result["selected_gain"]), int(mask == 3))
            self.assertEqual([as_fraction(r["signed_shapley"]) for r in result["groups"]],
                             [Fraction(1, 2)] * 2 if mask == 3 else [0, 0])

    def test_selected_winner_and_destructive_join_have_different_value_games(self):
        self.freeze([(0, 10), (1, -3)])
        full = self.replay(3)
        winner = self.reported["bounded_optimum"]["winner_mask"]
        self.assertIn(winner, (1, 2))
        self.assertEqual(full["selected_gain"], ["0", "1"])
        self.assertEqual(sorted(as_fraction(r["signed_shapley"]) for r in full["groups"]),
                         [Fraction(-1, 2), Fraction(1, 2)])
        self.assertEqual(full["diagnostic_used"], 0)
        chosen = self.replay(winner)
        self.assertEqual(chosen["selected_gain"], ["1", "1"])
        for row in chosen["groups"]:
            self.assertEqual(as_fraction(row["signed_shapley"]), int(row["selected"]))
            self.assertEqual(row["diagnostic_score"], 1_000_000 if row["selected"] else 0)

    def test_negative_marginal_never_inflates_positive_scores_above_net_gain(self):
        for row in self.rows[3:]:
            row["x"][1] = 0
        self.freeze([(0, 10), (1, -3)])
        result = self.replay(3)
        self.assertEqual(as_fraction(result["selected_gain"]), Fraction(7, 8))
        self.assertEqual(sorted(as_fraction(r["signed_shapley"]) for r in result["groups"]),
                         [Fraction(-1, 16), Fraction(15, 16)])
        self.assertEqual(sorted(r["diagnostic_score"] for r in result["groups"]), [0, 875_000])
        self.assertEqual(result["diagnostic_ceiling"], 875_000)

    def test_negative_total_and_small_cohort_have_zero_diagnostic_ceiling(self):
        for row in self.rows:
            row["label"] = 0
        self.freeze([(0, 10)])
        loss = self.replay(1)
        self.assertEqual((loss["selected_gain"], loss["diagnostic_used"]), (["-1", "1"], 0))
        self.rows = original.fixture_rows(count=3)
        self.freeze([(0, 10)])
        small = self.replay(1)
        self.assertEqual((small["selected_gain"], small["diagnostic_used"]), (["1", "1"], 0))
        self.assertFalse(small["parent_gate_passed"])

    def test_equivalent_factor_copy_uses_one_group_and_smaller_cap(self):
        self.freeze([(0, 10), (0, 10)], caps=[23, 500], copies=(1,))
        result = self.replay(1)
        self.assertEqual(len(result["groups"]), 1)
        row = result["groups"][0]
        self.assertEqual((row["collapsed_aliases"], row["distinct_sources"]), (1, 2))
        self.assertEqual((result["diagnostic_used"], result["diagnostic_unused"]), (23, 999_977))

    def test_same_owner_split_and_declared_near_copy_do_not_multiply_caps(self):
        self.freeze([(0, 5), (1, 5)], origins=[0, 0], caps=[17, 17])
        joint = self.replay(1)
        self.assertEqual(len(joint["groups"]), 1)
        self.assertEqual(joint["diagnostic_used"], 17)
        self.freeze([(0, 10), (0, 11)], caps=[0, 200], perturbation=1)
        near = self.replay(1)
        self.assertEqual(len(near["groups"]), 1)
        self.assertEqual(near["groups"][0]["collapsed_aliases"], 1)
        self.assertEqual(near["diagnostic_used"], 0)

    def test_unused_room_is_not_transferred_to_another_group(self):
        self.freeze([(0, 5), (1, 5)], caps=[13, 1_000_000])
        result = self.replay(3)
        self.assertEqual(sorted(r["diagnostic_score"] for r in result["groups"]), [13, 500_000])
        self.assertEqual(result["diagnostic_unused"], 499_987)

    def test_every_restricted_coalition_matches_independent_permutation_oracle(self):
        # Include signed marginals, interactions, ties and the empty coalition.
        for size in range(1, 6):
            values = [Fraction((i * i + 7 * i + 2) % 11, 11) for i in range(1 << size)]
            for mask in range(1 << size):
                members = [i for i in range(size) if mask & (1 << i)]
                sums = [Fraction()] * size
                for order in permutations(members):
                    prefix = 0
                    for i in order:
                        nxt = prefix | (1 << i)
                        sums[i] += values[nxt] - values[prefix]
                        prefix = nxt
                self.assertEqual(selected._restricted_shapley(values, mask),
                                 [v / factorial(len(members)) for v in sums])

    def test_wrong_parent_bundle_plan_or_artifact_rejected(self):
        self.freeze([(0, 10)])
        self.replay(1)
        for key in ("parent_artifact", "evaluation_bundle", "plan_digest", "candidate_artifact"):
            wrong = replace(self.expected, **{key: original.identity("other")})
            with self.subTest(field=key), self.assertRaises(ValueError):
                selected.describe_selection(self.raw, wrong, self.rows, self.reported)

    def test_unknown_duplicate_unordered_or_replaced_group_refuses(self):
        self.freeze([(0, 5), (1, 5)])
        self.replay(3)
        ids = self.expected.group_ids
        for supplied in (ids[::-1], (ids[0],) * 2, ids[:1], (original.identity("other"),), list(ids)):
            with self.subTest(groups=supplied), self.assertRaises(ValueError):
                selected.describe_selection(self.raw, replace(self.expected, group_ids=supplied),
                                             self.rows, self.reported)

    def test_equal_artifact_with_different_ancestry_does_not_authorize_table_reuse(self):
        self.freeze([(0, 5), (0, -5)])
        self.replay(0)
        old = self.reported
        self.replay(3)
        self.assertEqual(self.expected.candidate_artifact, self.expected.parent_artifact)
        with self.assertRaisesRegex(ValueError, "ATTRIBUTION_RESULT_BINDING"):
            selected.describe_selection(self.raw, self.expected, self.rows, old)

    def test_table_mask_and_row_tampering_refuse_even_for_excluded_groups(self):
        self.freeze([(0, 10), (1, -3)])
        self.replay(1)
        tampered = deepcopy(self.reported)
        tampered["bounded_optimum"]["table"][2]["value"] = ["11", "7"]
        for changed in (tampered, dict(self.reported, candidate_mask=True),
                        dict(self.reported, public_reward_eligible=True)):
            with self.assertRaisesRegex(ValueError, "ATTRIBUTION_RESULT_BINDING"):
                selected.describe_selection(self.raw, self.expected, self.rows, changed)
        self.rows[0]["x"][1] = 0
        with self.assertRaisesRegex(ValueError, "ATTRIBUTION_TASKS"):
            selected.describe_selection(self.raw, self.expected, self.rows, self.reported)

    def test_even_full_gain_never_opens_authority_and_altered_reports_refuse(self):
        self.freeze([(0, 10)])
        result = self.replay(1)
        self.assertEqual(result["diagnostic_ceiling"], 1_000_000)
        args = self.raw, self.expected, self.rows, self.reported
        self.assertEqual(selected.verify_selection(*args, result), result)
        for key in ("adoption_authenticated", "source_independence_authenticated",
                    "independent_evaluation_certified", "public_reward_eligible",
                    "credit_authorized", "reward_authorized", "external_payment_executed",
                    "model_adoption_authorized", "consensus_work_admitted", "production_activation"):
            self.assertIs(result[key], False)
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "SELECTION_REPORT_BINDING"):
                selected.verify_selection(*args, dict(result, **{key: True}))
        with self.assertRaisesRegex(ValueError, "SELECTION_REPORT_BINDING"):
            selected.verify_selection(*args, dict(result, diagnostic_used=0))


if __name__ == "__main__":
    unittest.main()
