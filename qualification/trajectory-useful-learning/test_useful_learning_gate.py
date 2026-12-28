"""Finite local evidence controls; no actual learner or independent operator here."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
import json
import math
import unittest
from unittest.mock import patch

import useful_learning_gate as gate


def pin(label):
    return gate.digest(label)


def plan():
    parent = pin("whole-parent-model")
    return gate.Plan(
        owner_study_scope=pin("existing-owner-frozen-study"),
        family_root=pin("encoder-head-router-family"),
        semantics_root=pin("feature-normalization-action-loss-semantics"),
        parent_root=parent,
        reference_roots=(parent, pin("strong-control-selected-before-challenge")),
        strata=(gate.Stratum("new_tasks", 10_000), gate.Stratum("retention", -250_000)),
        total_alpha_ppm=50_000, minimum_groups=32, max_trials=8,
        resource_caps=tuple((name, 1000) for name in gate.COST_FIELDS),
    )


def proposal(label="first"):
    return gate.Proposal(pin(label + "/full-release"), pin(label + "/head-update"), pin(label + "/root-work"))


def groups(label="first", count=256):
    return tuple(
        gate.Group(pin(f"{label}/{s}/{i}/group"), pin(f"{label}/{s}/{i}/source"), s)
        for s in ("new_tasks", "retention") for i in range(count)
    )


def observed(gs, candidate=200_000, references=(800_000, 750_000)):
    return tuple(gate.Observation(g.group_root, candidate, references) for g in gs)


def costs():
    # Deliberately synthetic bounded counters. They do not measure a model run.
    return {name: 100 for name in gate.COST_FIELDS}


def reserve_with_groups(p, state, head, candidate, gs, training_roots=(), calibration_roots=()):
    frozen = gate.reserve_trial(p, state, head, candidate, training_roots, calibration_roots)
    return gate.admit_challenge(p, frozen, gate.digest(frozen), gs)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan()
        self.initial = gate.initial_state(self.plan)
        self.groups = groups()
        self.pending = reserve_with_groups(
            self.plan, self.initial, gate.digest(self.initial), proposal(), self.groups,
        )

    def finish(self, observations=None, measured_costs=None):
        return gate.finish_trial(
            self.plan, self.pending, gate.digest(self.pending),
            observed(self.groups) if observations is None else observations,
            costs() if measured_costs is None else measured_costs,
        )

    def test_paired_statistics_pass_without_installing_or_authorizing_rewards(self):
        terminal, receipt = self.finish()
        self.assertEqual(receipt["decision"], "EligibleForOwnerReview")
        self.assertEqual(receipt["installed_parent_root"], self.plan.parent_root)
        self.assertEqual(terminal["plan_digest"], gate.digest(self.plan))
        self.assertIsNone(terminal["pending"])
        self.assertTrue(all(c["independent_groups_claimed"] == 256 for c in receipt["checks"]))
        for field in ("execution_authenticated", "independence_authenticated", "reward_authorized", "consensus_work_admitted", "production_activation"):
            self.assertFalse(receipt[field])

    def test_improvement_over_parent_cannot_hide_stronger_control_failure(self):
        _, receipt = self.finish(observed(self.groups, references=(800_000, 100_000)))
        self.assertEqual(receipt["decision"], "NoUpdate")
        self.assertTrue(any(not c["passes"] for c in receipt["checks"]))
        self.assertEqual(receipt["installed_parent_root"], self.plan.parent_root)

    def test_retention_cohort_cannot_be_compensated_by_large_target_gain(self):
        rows = tuple(
            gate.Observation(g.group_root, 0 if g.stratum == "new_tasks" else 900_000, (700_000, 700_000))
            for g in self.groups
        )
        _, receipt = self.finish(rows)
        self.assertEqual(receipt["decision"], "NoUpdate")
        self.assertTrue(all(c["passes"] for c in receipt["checks"] if c["stratum"] == "new_tasks"))
        self.assertTrue(all(not c["passes"] for c in receipt["checks"] if c["stratum"] == "retention"))

    def test_small_observed_gain_is_not_promoted_to_statistical_gain(self):
        _, receipt = self.finish(observed(self.groups, candidate=490_000, references=(510_000, 510_000)))
        self.assertEqual(receipt["decision"], "NoUpdate")
        target = [c for c in receipt["checks"] if c["stratum"] == "new_tasks"]
        self.assertTrue(all(Decimal(c["mean_gain_ppm"]) > 0 > Decimal(c["lower_gain_ppm"]) for c in target))

    def test_closed_form_bound_and_lifetime_alpha_spending(self):
        mean, lower, alpha = gate.paired_lower_bound(self.plan, 1, [500_000] * 256)
        expected = 500_000 - 1_000_000 * math.sqrt(2 * math.log(1 / float(alpha)) / 256)
        self.assertEqual(mean, 500_000)
        self.assertAlmostEqual(float(lower), expected, places=8)
        comparisons = len(self.plan.reference_roots) * len(self.plan.strata)
        spent = sum((Fraction(self.plan.total_alpha_ppm, gate.SCALE * t * (t + 1)) for t in range(1, 9)), Fraction())
        self.assertEqual(spent, Fraction(50_000, gate.SCALE) * Fraction(8, 9))
        self.assertLess(spent, Fraction(50_000, gate.SCALE))
        self.assertEqual(alpha * comparisons, Fraction(50_000, 2 * gate.SCALE))
        self.assertLess(gate.paired_lower_bound(self.plan, 2, [500_000] * 256)[1], lower)

    def test_duplicate_episodes_and_source_aliases_do_not_increase_sample_size(self):
        variants = (
            self.groups + (self.groups[0],),
            self.groups + (replace(self.groups[0], group_root=pin("renamed-episode")),),
        )
        for gs in variants:
            with self.subTest(variant=gs[-1]):
                with self.assertRaisesRegex(ValueError, "duplicate episode"):
                    reserve_with_groups(self.plan, self.initial, gate.digest(self.initial), proposal(), gs)

    def test_observation_repetition_cannot_replace_a_missing_episode(self):
        rows = observed(self.groups)
        with self.assertRaisesRegex(ValueError, "observation identity"):
            self.finish(rows[:-1] + (rows[0],))
        self.assertEqual(self.pending["next_trial"], 2)
        self.assertIsNotNone(self.pending["pending"])

    def test_training_calibration_and_heldout_exposures_are_disjoint(self):
        for kw in ({"training_roots": (self.groups[0].exposure_root,)}, {"calibration_roots": (self.groups[0].group_root,)}):
            with self.subTest(kw=kw):
                with self.assertRaisesRegex(ValueError, "nonfresh"):
                    reserve_with_groups(self.plan, self.initial, gate.digest(self.initial), proposal(), self.groups, **kw)
        with self.assertRaisesRegex(ValueError, "training/calibration"):
            reserve_with_groups(self.plan, self.initial, gate.digest(self.initial), proposal(), self.groups, (pin("same"),), (pin("same"),))

    def test_reservation_permanently_records_training_and_calibration_exposure(self):
        training, calibration = pin("previous-training"), pin("previous-calibration")
        before = json.loads(json.dumps(self.initial))
        reserved = gate.reserve_trial(
            self.plan, self.initial, gate.digest(self.initial), proposal(), (training,), (calibration,),
        )
        self.assertEqual(reserved["exposure_roots"], sorted((training, calibration)))
        self.assertIsNone(reserved["pending"]["groups"])
        self.assertEqual(self.initial, before)

    def test_aborted_reservation_cannot_relabel_prior_training_or_calibration_as_fresh(self):
        training, calibration = pin("previous-training"), pin("previous-calibration")
        reserved = gate.reserve_trial(
            self.plan, self.initial, gate.digest(self.initial), proposal(), (training,), (calibration,),
        )
        terminal, _ = gate.abort_trial(
            self.plan, reserved, gate.digest(reserved), "cancelled", pin("prior-abort"),
        )
        terminal = json.loads(json.dumps(terminal))
        later = gate.reserve_trial(self.plan, terminal, gate.digest(terminal), proposal("later"))
        for known in (training, calibration):
            for field in ("group_root", "exposure_root"):
                with self.subTest(known=known, field=field):
                    challenge = (replace(self.groups[0], **{field: known}),) + self.groups[1:]
                    with self.assertRaisesRegex(ValueError, "nonfresh"):
                        gate.admit_challenge(self.plan, later, gate.digest(later), challenge)
        self.assertEqual(terminal["exposure_roots"], sorted((training, calibration)))
        self.assertIsNone(later["pending"]["groups"])

    def test_complete_trial_retains_nonchallenge_exposures_for_both_decisions(self):
        training, calibration = pin("finished-training"), pin("finished-calibration")
        pending = reserve_with_groups(
            self.plan, self.initial, gate.digest(self.initial), proposal(), self.groups,
            (training,), (calibration,),
        )
        for candidate, expected in ((200_000, "EligibleForOwnerReview"), (900_000, "NoUpdate")):
            with self.subTest(decision=expected):
                terminal, receipt = gate.finish_trial(
                    self.plan, pending, gate.digest(pending), observed(self.groups, candidate), costs(),
                )
                self.assertEqual(receipt["decision"], expected)
                self.assertTrue({training, calibration}.issubset(terminal["exposure_roots"]))
                later = gate.reserve_trial(self.plan, terminal, gate.digest(terminal), proposal("later"))
                fresh = groups("later")
                for known in (training, calibration):
                    challenge = (replace(fresh[0], exposure_root=known),) + fresh[1:]
                    with self.assertRaisesRegex(ValueError, "nonfresh"):
                        gate.admit_challenge(self.plan, later, gate.digest(later), challenge)

    def test_reservation_exposure_capacity_is_checked_before_trial_consumption(self):
        known, training, calibration = pin("known"), pin("training"), pin("calibration")
        with patch.object(gate, "MAX_EXPOSURE_ROOTS", 3):
            initial = gate.initial_state(self.plan, (known,))
            before = json.loads(json.dumps(initial))
            accepted = gate.reserve_trial(
                self.plan, initial, gate.digest(initial), proposal(), (known, training), (calibration,),
            )
            self.assertEqual(accepted["exposure_roots"], sorted((known, training, calibration)))
            with self.assertRaisesRegex(ValueError, "exposure capacity"):
                gate.reserve_trial(
                    self.plan, initial, gate.digest(initial), proposal(),
                    (training, pin("overflow")), (calibration,),
                )
            self.assertEqual(initial, before)

    def test_v1_state_is_not_reinterpreted_as_complete_exposure_history(self):
        legacy = json.loads(json.dumps(self.initial))
        legacy["schema"] = "trajectory-useful-learning-research-v1"
        before = json.loads(json.dumps(legacy))
        with self.assertRaisesRegex(ValueError, "state context"):
            gate.reserve_trial(self.plan, legacy, gate.digest(legacy), proposal())
        self.assertEqual(legacy, before)

    def test_pending_v2_state_requires_its_known_source_inventory(self):
        reserved = gate.reserve_trial(
            self.plan, self.initial, gate.digest(self.initial), proposal(), (pin("training"),),
        )
        reserved["exposure_roots"] = []
        before = json.loads(json.dumps(reserved))
        with self.assertRaisesRegex(ValueError, "pending known-source exposure missing"):
            gate.admit_challenge(self.plan, reserved, gate.digest(reserved), self.groups)
        self.assertEqual(reserved, before)

    def test_reservation_survives_json_reload_and_aborts_consume_exposure(self):
        restored = json.loads(json.dumps(self.pending))
        self.assertEqual(gate.digest(restored), gate.digest(self.pending))
        terminal, receipt = gate.abort_trial(self.plan, restored, gate.digest(restored), "execution_failed", pin("owner-failure"))
        self.assertEqual(receipt["decision"], "Aborted")
        self.assertEqual(terminal["next_trial"], 2)
        self.assertEqual(terminal["exposure_roots"], self.pending["exposure_roots"])
        with self.assertRaisesRegex(ValueError, "nonfresh"):
            reserve_with_groups(self.plan, terminal, gate.digest(terminal), proposal("new"), self.groups)
        later = reserve_with_groups(self.plan, terminal, gate.digest(terminal), proposal("new"), groups("new"))
        self.assertEqual(later["pending"]["trial"], 2)

    def test_candidate_and_update_aliases_cannot_multiply_contributions(self):
        terminal, _ = self.finish()
        for candidate in (
            replace(proposal(), root_work_id=pin("different-root-work")),
            replace(proposal(), candidate_root=pin("different-wrapper"), root_work_id=pin("different-root-work")),
            replace(proposal(), update_digest=pin("different-representation")),
        ):
            with self.subTest(candidate=candidate):
                with self.assertRaisesRegex(ValueError, "already exposed|duplicate contribution"):
                    reserve_with_groups(self.plan, terminal, gate.digest(terminal), candidate, groups("new"))

    def test_stale_head_changed_semantics_and_pending_concurrency_refuse(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            gate.finish_trial(self.plan, self.pending, gate.digest(self.initial), observed(self.groups), costs())
        with self.assertRaisesRegex(ValueError, "state context"):
            gate.finish_trial(replace(self.plan, semantics_root=pin("changed-loss")), self.pending, gate.digest(self.pending), observed(self.groups), costs())
        with self.assertRaisesRegex(ValueError, "pending trial"):
            reserve_with_groups(self.plan, self.pending, gate.digest(self.pending), proposal("new"), groups("new"))

    def test_missing_measurements_are_incomplete_and_excess_cost_means_no_update(self):
        missing = costs()
        del missing["resident_bytes"]
        with self.assertRaisesRegex(ValueError, "complete measured costs"):
            self.finish(measured_costs=missing)
        excessive = costs()
        excessive["resident_bytes"] = 1001
        _, receipt = self.finish(measured_costs=excessive)
        self.assertEqual((receipt["decision"], receipt["resource_failures"]), ("NoUpdate", ["resident_bytes"]))

    def test_nonfinite_boolean_negative_and_unbounded_losses_refuse(self):
        rows = observed(self.groups)
        for bad in (True, float("nan"), float("inf"), -1, gate.SCALE + 1):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "candidate loss"):
                    self.finish((replace(rows[0], candidate_loss_ppm=bad),) + rows[1:])

    def test_group_and_observation_order_do_not_change_evidence(self):
        reordered = reserve_with_groups(self.plan, self.initial, gate.digest(self.initial), proposal(), tuple(reversed(self.groups)))
        self.assertEqual(reordered, self.pending)
        self.assertEqual(self.finish(tuple(reversed(observed(self.groups)))), self.finish())

    def test_trial_budget_and_terminal_replay_are_not_reset(self):
        short = replace(self.plan, max_trials=1)
        initial = gate.initial_state(short)
        pending = reserve_with_groups(short, initial, gate.digest(initial), proposal(), self.groups)
        terminal, _ = gate.abort_trial(short, pending, gate.digest(pending), "cancelled", pin("cancel-owner"))
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            reserve_with_groups(short, terminal, gate.digest(terminal), proposal("new"), groups("new"))
        with self.assertRaisesRegex(ValueError, "no pending trial"):
            gate.finish_trial(short, terminal, gate.digest(terminal), observed(self.groups), costs())

    def test_candidate_freeze_precedes_challenge_and_challenge_cannot_change(self):
        frozen = gate.reserve_trial(self.plan, self.initial, gate.digest(self.initial), proposal())
        self.assertIsNone(frozen["pending"]["groups"])
        self.assertEqual(frozen["next_trial"], 2)
        self.assertEqual(frozen["pending"]["proposal"]["candidate_root"], proposal().candidate_root)
        with self.assertRaisesRegex(ValueError, "not been admitted"):
            gate.finish_trial(self.plan, frozen, gate.digest(frozen), observed(self.groups), costs())
        exposed = gate.admit_challenge(self.plan, frozen, gate.digest(frozen), self.groups)
        self.assertEqual(exposed["pending"]["proposal"], frozen["pending"]["proposal"])
        with self.assertRaisesRegex(ValueError, "already frozen"):
            gate.admit_challenge(self.plan, exposed, gate.digest(exposed), groups("replacement"))


if __name__ == "__main__":
    unittest.main()
