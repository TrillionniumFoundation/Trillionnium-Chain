"""Exact synthetic controls plus offline checks against two frozen aggregate archives."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import unittest

import public_observed as observed
import public_split as split


HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Row:
    sample: str
    source: str = "t"
    teacher: str = "gpt"
    success: bool = True
    x: tuple = (1,)+(0,)*63
    y: int = 1
    parallel: bool = False


class FrozenTasks(unittest.TestCase):
    def test_retries_permutation_and_empty(self):
        batch = [Row("1"), Row("2")]
        owner = split.Inventory(["t"], batch)
        self.assertTrue(owner.submit("t", "gpt", batch[::-1]))
        self.assertFalse(owner.submit("t", "gpt", batch))
        with self.assertRaises(ValueError):
            owner.finish()
        self.assertTrue(owner.submit("t", "claude", []))
        self.assertFalse(owner.submit("t", "claude", []))
        self.assertEqual(owner.finish(), 2)

    def test_alias_clones_and_typed_binding(self):
        a, b = Row("1"), Row("2")
        for roster, batch in ((["t", "t"], [a]), (["t"], [a, replace(a, teacher="claude")]),
                              (["t"], [replace(a, success=False)])):
            with self.assertRaises(ValueError):
                split.Inventory(roster, batch)
        owner = split.Inventory(["t"], [a, b])
        bad = [replace(a, **kw) for kw in (dict(y=True), dict(parallel=0), dict(y=0),
               dict(sample="copy"), dict(source="u"), dict(teacher="claude"), dict(x=(True,)+(0,)*63))]
        for batch in [[a], [a, b, b], [a, a], *[[r, b] for r in bad]]:
            with self.assertRaises(ValueError):
                owner.submit("t", "gpt", batch)
        for key in (("u", "gpt"), ("t", "alias"), ("t", "claude")):
            with self.assertRaises(ValueError):
                owner.submit(*key, [a, b])
        owner.submit("t", "claude", [])
        with self.assertRaises(ValueError):
            owner.finish()
        owner.submit("t", "gpt", [a, b])
        with self.assertRaises(ValueError):
            owner.submit("t", "gpt", [a, a])
        self.assertEqual(owner.finish(), 2)


class SignedAllocations(unittest.TestCase):
    def test_all_625_games_against_chain_exact_shapley(self):
        for game in product([F(i, 4) for i in range(5)], repeat=4):
            n, g, c, f = game
            row = split.analyze(*game)
            other = split.analyze(n, c, g, f)
            exact = observed.prior.adopted._restricted_shapley(game, 3)
            self.assertEqual(row.signed, tuple(exact))
            self.assertEqual(row.signed, other.signed[::-1])
            self.assertEqual(row.bias, f+n-c-g)
            self.assertEqual(row.clip_gap(row.signed) > 0, row.signed[0]*row.signed[1] < 0)
            self.assertEqual(split.budget_check([row])["reserved_units"], int(row.joint <= 0))

    def test_nonadditivity_and_strict_reversal(self):
        for game, bias in (((0, 0, 0, 1), 1), ((0, 1, 1, 1), -1)):
            self.assertEqual(split.analyze(*game).bias, bias)
        row = split.analyze(F(1, 4), F(3, 4), F(3, 4), F(1, 2))
        self.assertEqual((row.joint, row.separate), (F(1, 4), -F(1, 2)))
        self.assertEqual(row.clip_gap(row.delete), -F(1, 4))
        self.assertEqual(split.summarize([row])["opposite_sign"], 1)

    def test_zero_envelope_and_clipping(self):
        row = split.analyze(F(1, 2), 1, 0, F(1, 2))
        self.assertEqual((row.joint, row.clip_gap(row.signed)), (0, F(1, 2)))
        self.assertEqual(split.normalized(row.signed, 0), ((0, 0), 0))
        for g in (F(1, 3), F(-1, 3), F(0)):
            no_claude = split.analyze(0, g, 0, g)
            self.assertEqual(no_claude.signed, (g, 0))
        with self.assertRaises(ValueError):
            split.analyze(0, 0, 0, True)
        for amount in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                split.normalized([1], amount)

    def test_cap_survives_repartition_but_inner_share_does_not(self):
        # Any nonempty subset suffices. Without locked slots one contributor
        # can submit two substitutes while leaving the task's total unchanged.
        ordinary = split.analyze(0, 1, 1, 1)
        cloned = observed.prior.adopted._restricted_shapley([0]+[1]*7, 7)
        cap = F(1, 2)
        before, _ = split.normalized(ordinary.signed, cap)
        after, _ = split.normalized(cloned, cap)
        self.assertEqual(sum(before), sum(after))
        self.assertEqual((before[0], sum(after[:2])), (F(1, 4), F(1, 3)))
        # If every task is essential, splitting one externally into two
        # essential parts also increases its aggregate share of the outer cap.
        before, _ = split.normalized([1, 1], 1)
        after, _ = split.normalized([1, 1, 1], 1)
        self.assertEqual((before[0], sum(after[:2])), (F(1, 2), F(2, 3)))

    def test_multiple_groups_nonnegative_and_conserved(self):
        for weights in product((-1, 0, 1, 2), repeat=4):
            shares, reserve = split.normalized(weights, F(7, 3))
            self.assertEqual(sum(shares)+reserve, F(7, 3))
            for weight, x in zip(weights, shares, strict=True):
                self.assertTrue(0 <= x <= F(7, 3))
                self.assertEqual(x > 0, weight > 0)


class Historical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads((HERE / "public_split_results.json").read_bytes())

    def test_frozen_and_unpaid(self):
        record = self.result
        self.assertEqual(record["experiment_plan"], "f7d75d3f88b8bba6d99a83adcb0c680cfed3bf1e")
        raw = (HERE / "public_split_protocol.md").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), split.PROTOCOL)
        self.assertEqual(record["protocol_sha256"], split.PROTOCOL)
        self.assertEqual(record["hepta"], observed.HEPTA)
        self.assertEqual(record["results_sha256"], observed.FILES["attribution/results.json"])
        self.assertEqual(record["panel"], observed.Scope().panel)
        self.assertEqual(record["known_excluded"], 358)
        self.assertEqual(record["costs"], dict.fromkeys(observed.gate.COST_FIELDS))
        self.assertEqual(record["historical_decision"], "Aborted")
        self.assertTrue(record["original_summary_reproduced"] and record["synthetic_budget_only"])
        for name in ("new_independent_groups", "additional_alpha_ppm", "new_trial_attempts"):
            self.assertEqual(record[name], 0)
        for name in ("individual_values", "net_value"):
            self.assertIsNone(record[name])
        for field, value in observed.prior._scope().items():
            if field != "schema":
                self.assertIs(record[field], value)

    def test_identical_exposure_and_native_work(self):
        for domain, tasks, rows, steps, empty in (("airline", 33, 1583, 649, 5),
                                                   ("retail", 76, 6142, 1881, 1)):
            work = self.result["work"][domain]
            inv, native = work["inventory"], work["native"]
            self.assertEqual((work["direct_rebuilds"], work["direct_heads"], work["rust_rebuilds"]),
                             (3*tasks, 9*tasks, 9))
            self.assertEqual((native["spot_stat_calls"], native["spot_replay_rows"]), (27, 27*steps))
            self.assertEqual((native["shard_stat_rows"], native["retrained_replay_calls"]), (rows, 9*tasks))
            self.assertEqual(inv["no_teacher"], empty)
            self.assertEqual(empty+inv["one_teacher"]+inv["both_teachers"], tasks)
            self.assertEqual(inv["empty_slots"], empty*2+inv["one_teacher"])
            for key in ("slots", "idempotent_retries", "alias", "unknown_task"):
                self.assertEqual(inv[key], tasks*2)
            for key in ("partial", "duplicate", "changed", "wrong_teacher"):
                self.assertEqual(inv[key], tasks*2-inv["empty_slots"])
            self.assertEqual((inv["duplicate_assignment"], inv["missing_inventory"]), (1, 1))
            self.assertEqual(work["exact_games"], tasks*4)
            self.assertEqual(work["bottleneck_changes"], {"reference": 0, "candidate": 0})

    def test_legacy_joint_counts_means_and_zero_empty_effects(self):
        old = json.loads((HERE / "public_observed_results.json").read_bytes())
        for name, metrics in self.result["models"].items():
            for d in ("airline", "retail"):
                previous = old["models"][name]["by_training_domain"][d]
                now = metrics["joint_margin"][d]["joint"]
                self.assertEqual(previous["joint_positive_zero_negative"],
                                 [now[k] for k in ("positive", "zero", "negative")])
                self.assertEqual(F(previous["reported_joint_mean_ppm"]), F(str(now["mean_ppm"])))
                both = self.result["work"][d]["inventory"]["both_teachers"]
                for metric in metrics.values():
                    row = metric[d]
                    self.assertLessEqual(row["tasks"]-row["bias"]["zero"], both)
                    self.assertLessEqual(row["offsetting_signed"], both)
                    self.assertLessEqual(row["unequal_sign"], both)

    def test_summary_arithmetic_without_identity_release(self):
        for metrics in self.result["models"].values():
            self.assertEqual(set(metrics), set(split.METRICS))
            for values in metrics.values():
                self.assertEqual(set(values), {"airline", "retail", "overall", "unit_check"})
                whole = values["overall"]
                self.assertEqual(values["unit_check"], dict(tasks=109, reserved_units=0, total_units=1,
                                 positive_envelopes=whole["joint"]["positive"], within_task_conserved=True))
                for name in ("joint", "separate", "bias", "deletion_clip_gap", "signed_clip_gap"):
                    t = whole[name]
                    self.assertEqual(set(t), {"positive", "zero", "negative", "mean_ppm"})
                    for field in ("positive", "zero", "negative"):
                        self.assertEqual(t[field], values["airline"][name][field]+values["retail"][name][field])
                    expected = sum(n*values[d][name]["mean_ppm"] for n, d in ((33, "airline"), (76, "retail")))
                    self.assertLessEqual(abs(expected/109-t["mean_ppm"]), .001001)
                for d, n in (("airline", 33), ("retail", 76), ("overall", 109)):
                    row = values[d]
                    self.assertEqual(set(row), {"tasks", "joint", "separate", "bias", "deletion_clip_gap",
                        "signed_clip_gap", "unequal_sign", "opposite_sign", "mean_absolute_bias_ppm",
                        "offsetting_signed"})
                    self.assertEqual(row["tasks"], n)
                    self.assertEqual(row["offsetting_signed"], row["signed_clip_gap"]["positive"])
                    self.assertEqual(row["signed_clip_gap"]["negative"], 0)
                    self.assertLessEqual(row["opposite_sign"], row["unequal_sign"])
                    self.assertGreaterEqual(row["mean_absolute_bias_ppm"], abs(row["bias"]["mean_ppm"]))
                    self.assertLessEqual(abs(row["separate"]["mean_ppm"]-row["joint"]["mean_ppm"]
                                             - row["bias"]["mean_ppm"]), .001501)

    def test_matching_sign_counts_do_not_identify_sign_agreement(self):
        whole = self.result["models"]["candidate"]["joint_margin"]["overall"]
        for field in ("positive", "zero", "negative"):
            self.assertEqual(whole["joint"][field], whole["separate"][field])
        self.assertEqual(whole["opposite_sign"], 2)
        self.assertEqual(self.result["models"]["reference"]["joint_margin"]["overall"]["opposite_sign"], 8)


if __name__ == "__main__":
    unittest.main()
