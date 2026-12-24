"""Run with python3 -B -m unittest test_capacity_v3 from this directory."""

from collections import Counter
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from random import Random
import unittest

import capacity_v3 as v3
import capacity_v3_math as math
import replay_cell_panel as cell
import useful_learning_gate as gate


def root(label):
    return gate.digest(["capacity-v3/synthetic-control", label])


OWNER = v3.OwnerPolicy(root("owner"), 50_000)
ALPHA = Fraction(1, 160)
PARENT = root("parent")
REFERENCE = root("reference")


def study(ordinal=1, allocation=50_000):
    task = root(["task", ordinal])
    plan = gate.Plan(OWNER.study_scope(ordinal), root("family"), v3.semantics(task),
                     PARENT, (PARENT, REFERENCE), cell.STRATA, allocation, 2, 3,
                     tuple((name, 0) for name in gate.COST_FIELDS))
    return v3.Open(plan, task)


def reserve(i=1):
    return v3.Reserve(gate.Proposal(root(["model", i]), root(["update", i]), root(["work", i])))


def challenge(rounds=16, nonce=1):
    return v3.Challenge(tuple(gate.Group(root(["group", nonce, i]), root(["source", nonce, i]),
                                         ("gain", "retain")[i % 2]) for i in range(2 * rounds)))


def wins(groups):
    return v3.Observe(tuple(gate.Observation(g.group_root, 0, (gate.SCALE, gate.SCALE))
                            for g in groups))


def pin(events, policy=OWNER):
    current = v3.genesis(policy)
    for event in events:
        current = v3.extend(current, event)
    return current


def read(events, before=None, policy=OWNER):
    # Synthetic local fixtures only. Real head comparisons require external pins.
    return v3.review(policy, events, previous=pin(events[:before], policy),
                     expected=pin(events, policy))


class EvidenceTests(unittest.TestCase):
    def test_alpha_spends_telescope(self):
        self.assertEqual(math.per_comparison(50_000, 1), ALPHA)
        self.assertEqual(math.per_comparison(50_000, 2), Fraction(1, 480))
        self.assertEqual(sum(4 * math.per_comparison(50_000, t) for t in range(1, 101)),
                         Fraction(1, 20) * Fraction(100, 101))

    def test_stream_and_exact_match_independent_cell_diagnostic(self):
        random = Random(2026122401)
        for floor in (0, -50_000):
            for alpha in (ALPHA, Fraction(1, 480), Fraction(37, 100)):
                stream = math.Comparison(floor, alpha)
                first = None
                prefix = []
                for t in range(1, 90):
                    d = random.randint(-123_457, 999_999)
                    prefix.append(d)
                    direct = cell.mixture_at_floor(prefix, floor, alpha)
                    self.assertEqual(math.exact_above(Counter(prefix), floor, alpha), direct)
                    if direct and first is None:
                        first = t
                    self.assertEqual(stream.observe(d), first)
                self.assertIsNotNone(first)

    def test_exact_equality_and_unresolved_rounding(self):
        # 1 + (1/8) sum_b 1/(b*10^6), with non-dyadic terms.
        d = 1
        tie = 1 / (1 + sum(Fraction(d, b * gate.SCALE) for b in math.BETS) / 8)
        for epsilon, expected in [(0, False), (-1, False), (1, True)]:
            alpha = tie + Fraction(epsilon, 10**60)
            stream = math.Comparison(0, alpha)
            self.assertEqual(stream.observe(d) is not None, expected)
            self.assertLessEqual(sum(stream.lower) * alpha.numerator, stream.threshold)
            self.assertGreater(sum(stream.upper) * alpha.numerator, stream.threshold)
            self.assertEqual(math.exact_above({d: 1}, 0, alpha), expected)

    def test_zero_account_and_strict_boundaries(self):
        for floor in (0, -50_000):
            stream = math.Comparison(floor, ALPHA)
            self.assertIsNone(stream.observe(-gate.SCALE))
            self.assertEqual((stream.lower[0], stream.upper[0]), (0, 0))
            for bad in (True, 0., None, -gate.SCALE - 1, gate.SCALE + 1):
                with self.assertRaises(ValueError):
                    stream.observe(bad)
        for bad in ({}, {0: 65_537}, {0: 0}, {0: True}):
            with self.assertRaises(ValueError):
                math.exact_above(bad, 0, ALPHA)

    def test_constant_thresholds_and_latch(self):
        for floor, delta, first in [(0, gate.SCALE, 11), (0, 6_000, 1190), (-50_000, 0, 139)]:
            self.assertFalse(math.exact_above({delta: first - 1}, floor, ALPHA))
            self.assertTrue(math.exact_above({delta: first}, floor, ALPHA))
            stream = math.Comparison(floor, ALPHA)
            for i in range(first):
                self.assertEqual(stream.observe(delta), first if i + 1 == first else None)
            self.assertEqual(stream.observe(-gate.SCALE), first)
            with self.assertRaises(ValueError):
                stream.observe(False)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.challenge = challenge()
        self.groups = self.challenge.groups
        self.base = (study(), reserve(), self.challenge)
        self.abort = v3.Abort("consent_withdrawn", root("withdrawn"))

    def test_incremental_pins_and_no_rights(self):
        events = ()
        old = v3.genesis(OWNER)
        for extension in [(study(), reserve()), (self.challenge,), (wins(self.groups[:20]),),
                          (wins(self.groups[20:22]),), (v3.Stop(),), (v3.Close(),)]:
            events += extension
            new = pin(events)
            report = v3.review(OWNER, events, previous=old, expected=new)
            old = new
            for key, value in report.items():
                if key.endswith(("_authorized", "_authenticated", "_admitted", "_activation",
                                 "_measured", "_committed")):
                    self.assertIs(value, False)
            if len(events) == 4:
                self.assertFalse(report["last_attempt"]["statistical_indication"])
        self.assertEqual(report["last_attempt"], dict(
            study=1, trial=1, alpha="1/160", status="stopped", reserved_groups=32,
            observed_groups=22, first_crossings=[11, 11, 10, 10], statistical_indication=True))
        self.assertEqual(report["exposed_identities"], 219 + 64)
        self.assertEqual(report["allocated_alpha_ppm"], 50_000)

    def test_independent_prior_and_final_head_required(self):
        events = self.base + (wins(self.groups),)
        old, new = pin(self.base), pin(events)
        for prior, expected in [(None, new), (old, None), (pin(self.base[:2]), new),
                                (pin((study(), reserve(2), self.challenge)), new),
                                (old, pin(self.base + (wins(self.groups[:2]),))),
                                (old, old), (replace(old, count=True), new)]:
            with self.assertRaises(ValueError):
                v3.review(OWNER, events, previous=prior, expected=expected)
        with self.assertRaisesRegex(ValueError, "pin sequence"):
            v3.review(OWNER, self.base, previous=new, expected=old)
        with self.assertRaisesRegex(ValueError, "reservation"):
            read(self.base, 1)
        with self.assertRaisesRegex(ValueError, "challenge"):
            read(events, 2)
        with self.assertRaisesRegex(ValueError, "substituted"):
            v3.review(
                OWNER, self.base, previous=replace(old, root=root("stale")), expected=old)

    def test_stale_scope_or_plan(self):
        opened = study()
        for plan in [replace(opened.plan, owner_study_scope=OWNER.study_scope(2)),
                     replace(opened.plan, reference_roots=(REFERENCE, PARENT)),
                     replace(opened.plan, semantics_root=root("different protocol")),
                     replace(opened.plan, strata=(cell.STRATA[0], gate.Stratum("retain", -60_000))),
                     replace(opened.plan, minimum_groups=3)]:
            with self.assertRaises(ValueError):
                read((v3.Open(plan, opened.task_root),))
        with self.assertRaisesRegex(ValueError, "lifetime"):
            v3.genesis(replace(OWNER, lifetime_alpha_ppm=50_001))
        with self.assertRaisesRegex(ValueError, "history size"):
            read(self.base, policy=replace(OWNER, maximum_operations=2))

    def test_historical_source_and_derived_group_refused_in_all_roles(self):
        # A previously public simulated benchmark identifier. No labels or outcomes.
        source = sha256(b"cell-v1/airline/6").hexdigest()
        group = gate.digest([cell.PROFILE, source])
        for denied in (source, group):
            for field in ["training", "calibration"]:
                with self.assertRaisesRegex(ValueError, "historical exposure"):
                    read((study(), replace(reserve(), **{field: (denied,)})))
            for field in ["exposure_root", "group_root"]:
                changed = replace(self.groups[0], **{field: denied})
                with self.assertRaisesRegex(ValueError, "historical exposure"):
                    read(self.base[:2] + (v3.Challenge((changed,) + self.groups[1:]),))

    def test_wrong_missing_extra_or_invalid_observation(self):
        valid = wins(self.groups).rows
        for rows in [(), valid[1:2], valid + valid[:1], valid[:1] * 2,
                     (replace(valid[0], candidate_loss_ppm=False),),
                     (replace(valid[0], reference_losses_ppm=(0,)),),
                     (replace(valid[0], reference_losses_ppm=(0, None)),),
                     (replace(valid[0], reference_losses_ppm=(0, 1_000_001)),)]:
            with self.assertRaises(ValueError):
                read(self.base + (v3.Observe(rows),))

    def test_unbalanced_or_duplicate_challenges(self):
        one = self.groups[0]
        for groups in [self.groups[:-1], self.groups[::-1], self.groups[:2],
                       (replace(one, exposure_root=one.group_root),) + self.groups[1:],
                       (replace(one, exposure_root=self.groups[1].group_root),) + self.groups[1:]]:
            with self.assertRaises(ValueError):
                read(self.base[:2] + (v3.Challenge(groups),))

    def test_terminal_abort_spends_even_if_positive_and_new_trial_costs(self):
        events = self.base + (wins(self.groups), self.abort)
        report = read(events)
        self.assertFalse(report["last_attempt"]["statistical_indication"])
        self.assertEqual(report["last_attempt"]["status"], "aborted")
        for terminal in (self.abort, v3.Stop()):
            closed = self.base + (wins(self.groups[:2]), terminal)
            next_attempt = closed + (reserve(2),)
            report = read(next_attempt)
            self.assertEqual(report["last_attempt"]["alpha"], "1/480")
            self.assertEqual(report["spent_attempts"], 2)
            with self.assertRaisesRegex(ValueError, "nonfresh"):
                read(next_attempt + (self.challenge,))
            with self.assertRaises(ValueError):
                read(closed + (wins(self.groups[:2]),))

    def test_cross_study_budget_exposure_and_alias_retained(self):
        known = replace(reserve(), training=(root("train"),), calibration=(root("cal"),))
        after = (study(1, 20_000), known, self.challenge, self.abort, v3.Close())
        with self.assertRaisesRegex(ValueError, "lifetime alpha"):
            read(after + (study(2, 30_001),))
        opened = after + (study(2, 30_000),)
        for key in ["candidate_root", "update_digest"]:
            alias = replace(reserve(2).proposal, **{key: getattr(known.proposal, key)})
            with self.assertRaisesRegex(ValueError, "alias"):
                read(opened + (v3.Reserve(alias),))
        fresh = opened + (reserve(2),)
        report = read(fresh)
        self.assertEqual(report["spent_attempts"], 2)
        self.assertEqual(report["allocated_alpha_ppm"], 50_000)
        self.assertEqual(report["last_attempt"]["alpha"], "3/800")
        self.assertEqual(report["exposed_identities"], 219 + 2 + 64)
        groups = challenge(3, 2).groups
        for blocked in (root("train"), root("cal"), self.groups[-1].group_root,
                        self.groups[-1].exposure_root):
            bad = (replace(groups[0], exposure_root=blocked),) + groups[1:]
            with self.assertRaisesRegex(ValueError, "nonfresh"):
                read(fresh + (v3.Challenge(bad),))

    def test_invalid_state_transitions(self):
        for events in [(reserve(),), (study(), study()), (study(), self.challenge),
                       self.base[:2] + (wins(self.groups),), self.base + (self.challenge,),
                       self.base + (reserve(2),), self.base + (v3.Close(),),
                       self.base + (v3.Stop(),), self.base + (self.abort, self.abort),
                       self.base + (replace(self.abort, reason="refund"),)]:
            with self.assertRaises(ValueError):
                read(events)

    def test_capacity_never_discounts_denied_or_unseen_groups(self):
        self.assertEqual(read(())["additional_balanced_rounds"], 32_713)
        self.assertEqual(read(self.base)["additional_balanced_rounds"], 32_713 - 16)
        self.assertEqual(v3.remaining_rounds(131_072), 0)
        self.assertEqual(v3.remaining_rounds(131_069), 0)
        self.assertEqual(v3.remaining_rounds(131_068), 1)
        with self.assertRaises(ValueError):
            v3.remaining_rounds(131_073)
        with self.assertRaisesRegex(ValueError, "challenge capacity"):
            read(self.base[:2] + (v3.Challenge(self.groups * 2045),))


class SyntheticTests(unittest.TestCase):
    def test_full_enumeration_and_crosscheck(self):
        import capacity_v3_simulation as sim
        expected = dict(paths=4096, never=4094, first_crossings=[0] * 10 + [2, 0],
                        probability="1/2048")
        self.assertEqual(sim.enumerate_signs(), expected)

    def test_monotone_cutoffs_match_actual_v2_and_v3_at_adjacent_counts(self):
        import capacity_v3_simulation as sim
        plan = study().plan
        for n in sim.HORIZONS:
            for low, high, floor in [(-500_000, 400_000, -50_000), (-500_000, 500_000, 0),
                                     (-40_000, 40_000, 0), (-gate.SCALE, gate.SCALE, 0)]:
                h, e = sim.cutoffs(n, low, high, floor)
                for k in {max(0, h - 1), min(n, h)}:
                    sample = [low] * (n - k) + [high] * k
                    _, lower, alpha = gate.paired_lower_bound(plan, 1, sample)
                    self.assertEqual(alpha, ALPHA)
                    self.assertEqual(lower > floor, k >= h)
                for k in {max(0, e - 1), min(n, e)}:
                    sample = [low] * (n - k) + [high] * k
                    self.assertEqual(cell.mixture_at_floor(sample, floor, ALPHA), k >= e)

    def test_saved_counts_grid_latching_and_invalid_stress(self):
        import capacity_v3_simulation as sim
        report = json.loads((v3.HERE / "capacity_v3_results.json").read_text())
        self.assertEqual(report["preregistration"], v3.PREREG)
        self.assertEqual(report["paths_per_scenario"], 16_384)
        self.assertEqual(len(report["scenarios"]), 9)
        for scenario in report["scenarios"]:
            self.assertEqual(tuple(r["rounds"] for r in scenario["looks"]), sim.HORIZONS)
            counts = [r["v3_latched"]["joint"]["count"] for r in scenario["looks"]]
            self.assertEqual(counts, sorted(counts))
            for row in scenario["looks"]:
                for method in ("v2_fixed", "v3_latched"):
                    result = row[method]
                    for label in ("joint", "any_null"):
                        if label in result:
                            self.assertEqual(result[label], sim.wilson(result[label]["count"]))
                    if scenario["null_indices"]:
                        self.assertLessEqual(result["joint"]["count"], result["any_null"]["count"])
        persistent, drift = [s["looks"][-1] for s in report["scenarios"][-2:]]
        self.assertEqual(persistent["v3_latched"]["exact_joint"], .5)
        self.assertEqual(drift["v3_latched"]["exact_joint"], 1)
        self.assertEqual(drift["v2_fixed"]["exact_joint"], 0)


if __name__ == "__main__":
    unittest.main()
