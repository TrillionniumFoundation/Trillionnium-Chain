"""Exact controls for source/category conjunctions, not model efficacy."""
from fractions import Fraction as F
import hashlib
import itertools
from pathlib import Path
import sqlite3
import tempfile
import unittest

import dev_clustered_usefulness as subject


def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


STRATA = tuple(itertools.product(sorted(map(digest, ("source-a", "source-b"))),
                                 sorted(map(digest, ("category-a", "category-b")))))


def terms(**changes):
    fields = dict(parent_system_sha256=digest("parent"), candidate_system_sha256=digest("candidate"),
                  distribution_and_cluster_rule_sha256=digest("frozen sampling"),
                  loss_and_complete_cost_rule_sha256=digest("complete cost"),
                  cost_weight=F(0), minimum_clusters=1, maximum_clusters=256, strata=STRATA)
    fields.update(changes)
    return subject.StratifiedTerms(**fields)


def measurement(member, score):
    parent, candidate = (F(score), F(0)) if score >= 0 else (F(0), -F(score))
    return subject.Measurement(member, subject.Interval(parent, parent), subject.Interval(candidate, candidate),
                               subject.Interval(0, 0), subject.Interval(0, 0))


class StratifiedKernelTests(unittest.TestCase):
    def test_positive_pooled_gain_masks_a_negative_intersection(self):
        capital, total = (F(1),) * subject.MIXTURE_ACCOUNTS, F(0)
        layers = [(capital, total) for _ in STRATA]
        pooled_crossing = None
        layer_crossings = [None] * len(STRATA)
        for n in range(128):
            layer, score = n % 4, (1 if n % 4 < 3 else -1)
            capital, total, pooled = subject.advance_mixture_capital(capital, n, total, score)
            old_capital, old_total = layers[layer]
            lc, lt, lw = subject.advance_mixture_capital(old_capital, n // 4, old_total, score)
            layers[layer] = (lc, lt)
            if pooled >= 40 and pooled_crossing is None:
                pooled_crossing = n + 1
            if lw >= 40 and layer_crossings[layer] is None:
                layer_crossings[layer] = n // 4 + 1
        self.assertEqual(total / 128, F(1, 2))
        self.assertIsNotNone(pooled_crossing)
        self.assertTrue(all(value is not None for value in layer_crossings[:3]))
        self.assertIsNone(layer_crossings[3])
        self.assertLess(sum(layers[3][0]) / subject.MIXTURE_ACCOUNTS, 1)

    def test_positive_marginals_can_hide_a_negative_intersection(self):
        scores = ((F(1), F(1)), (F(1), F(-1, 2)))
        self.assertTrue(all(sum(row) / 2 > 0 for row in scores))
        self.assertTrue(all(sum(scores[r][c] for r in range(2)) / 2 > 0 for c in range(2)))
        self.assertLess(scores[1][1], 0)

    def test_roster_cannot_omit_reorder_duplicate_or_add_after_outcomes(self):
        canonical = terms().wire()
        for invalid in (STRATA[:-1], tuple(reversed(STRATA)), STRATA + (STRATA[0],)):
            with self.assertRaisesRegex(ValueError, "STRATUM_"):
                terms(strata=invalid).wire()
        self.assertEqual(canonical["strata"], [list(item) for item in STRATA])
        with self.assertRaisesRegex(ValueError, "STRATUM_INSUFFICIENT_TOTAL_CAPACITY"):
            terms(minimum_clusters=20, maximum_clusters=79).wire()

    def test_intersection_union_false_crossing_bound(self):
        # Three fixed positive strata cannot rescue one true null stratum.
        # Every 12-step fair-sign path is enumerated with exact probability.
        alpha, horizon = F(1, 5), 12
        positive, total = (F(1),) * subject.MIXTURE_ACCOUNTS, F(0)
        for n in range(horizon):
            positive, total, positive_wealth = subject.advance_mixture_capital(positive, n, total, 1)
        self.assertGreaterEqual(positive_wealth, 1 / alpha)
        mass = F(0)
        for path in itertools.product((-1, 1), repeat=horizon):
            capital, score_sum = (F(1),) * subject.MIXTURE_ACCOUNTS, F(0)
            crossed = False
            for n, score in enumerate(path):
                capital, score_sum, wealth = subject.advance_mixture_capital(capital, n, score_sum, score)
                crossed |= wealth >= 1 / alpha
            mass += F(int(crossed), 2**horizon)
        self.assertGreater(mass, 0)
        self.assertLessEqual(mass, alpha)


class StratifiedLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "stratified.sqlite"
        self.ledger = subject.StratifiedEvidenceLedger.create(self.path)
        self.trial = self.ledger.reserve(terms())
        self.serial = 0

    def tearDown(self):
        self.ledger.close()
        self.tmp.cleanup()

    def append(self, stratum, score, *, trial=None):
        self.serial += 1
        cluster, member = digest(("cluster", self.serial)), digest(("member", self.serial))
        trial = trial or self.trial
        self.ledger.commit_cluster(trial, cluster, (member,), stratum=stratum)
        rows = (measurement(member, score),)
        return self.ledger.complete_cluster(trial, cluster, rows), cluster, rows

    def cross(self, stratum):
        for _ in range(80):
            result, cluster, rows = self.append(stratum, 1)
            current = next(row for row in result["stratum_results"]
                           if (row["source"], row["category"]) == stratum)
            if current["conditional_status"] == "crossed":
                return result, cluster, rows
        self.fail("deterministic positive control did not cross")

    def test_fresh_namespace_and_old_versions_unchanged(self):
        for cls in (subject.LocalEvidenceLedger, subject.MixtureEvidenceLedger):
            with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
                cls(self.path)
        for cls, term_cls in ((subject.LocalEvidenceLedger, subject.Terms),
                              (subject.MixtureEvidenceLedger, subject.MixtureTerms)):
            old = cls.create(self.path.parent / (cls.schema + ".sqlite"))
            try:
                trial = old.reserve(term_cls(digest(1), digest(2), digest(3), digest(4)))
                with self.assertRaisesRegex(ValueError, "CLUSTER_STRATUM_UNSUPPORTED"):
                    old.commit_cluster(trial, digest("new"), (digest("m"),), stratum=STRATA[0])
                self.assertEqual(old.db.execute("SELECT count(*) FROM clusters").fetchone()[0], 0)
            finally:
                old.close()

    def test_minimum_is_dominated_but_not_a_common_supermartingale(self):
        # Three other layers have stopped above the threshold. A fair-sign
        # null layer is still undersampled after its first positive score.
        # Removing the sample-count cap on its next step can increase the
        # conditional expectation, despite pathwise domination by raw wealth.
        def row(capitals, count):
            return {"capitals": subject.canonical([subject.pair(v) for v in capitals]),
                    "updates": count}
        initial = (F(1),) * subject.MIXTURE_ACCOUNTS
        capitals, total, first = subject.advance_mixture_capital(initial, 0, F(0), 1)
        self.assertEqual(first, F(1151, 1024))
        others = [row((F(40),) * subject.MIXTURE_ACCOUNTS, 2) for _ in range(3)]
        cap_terms = {"minimum_clusters": 2}
        displayed = self.ledger.minimum_evidence(others + [row(capitals, 1)], cap_terms)
        self.assertEqual(displayed, 1)
        future = []
        for score in (-1, 1):
            updated, _, raw = subject.advance_mixture_capital(capitals, 1, total, score)
            minimum = self.ledger.minimum_evidence(others + [row(updated, 2)], cap_terms)
            self.assertLessEqual(minimum, raw)
            future.append(minimum)
        self.assertEqual(sum(future) / 2, first)
        self.assertGreater(sum(future) / 2, displayed)

    def test_no_missing_or_unregistered_stratum_can_be_backfilled(self):
        before = self.ledger.observation(self.trial)
        for stratum in (None, (digest("unknown-source"), STRATA[0][1])):
            with self.assertRaisesRegex(ValueError, "STRATUM_"):
                self.ledger.commit_cluster(self.trial, digest("pending"), (digest("member"),), stratum=stratum)
        self.assertEqual(self.ledger.observation(self.trial), before)
        self.assertEqual(self.ledger.db.execute("SELECT count(*) FROM clusters").fetchone()[0], 0)
        self.ledger.commit_cluster(self.trial, digest("pending"), (digest("member"),), stratum=STRATA[0])
        with self.assertRaisesRegex(ValueError, "STRATUM_COMMIT_CONFLICT"):
            self.ledger.commit_cluster(self.trial, digest("pending"), (digest("member"),), stratum=STRATA[1])

    def test_three_winning_strata_cannot_mask_negative_or_missing_stratum(self):
        for stratum in STRATA[:3]:
            observation, _, _ = self.cross(stratum)
        self.assertEqual(observation["conditional_status"], "open")
        self.assertFalse(observation["all_strata_crossed"])
        for _ in range(32):
            observation, _, _ = self.append(STRATA[3], -1)
        self.assertEqual(observation["conditional_status"], "open")
        self.assertFalse(observation["all_strata_crossed"])
        self.assertLess(subject.unpair(observation["exact_wealth"]), 1)

    def test_four_winning_strata_cross_once_and_survive_cold_reopen(self):
        for stratum in STRATA:
            observation, cluster, rows = self.cross(stratum)
        self.assertEqual(observation["conditional_status"], "crossed")
        self.assertTrue(observation["all_strata_crossed"])
        self.ledger.close()
        self.ledger = subject.StratifiedEvidenceLedger(self.path)
        self.assertEqual(self.ledger.observation(self.trial), observation)
        self.assertEqual(self.ledger.complete_cluster(self.trial, cluster, rows), observation)
        self.assertEqual(self.ledger.reserve(terms()), self.trial)
        self.assertEqual(self.ledger.budget_observation()["allocated_candidates"], 1)

    def test_each_stratum_enforces_its_own_minimum_count(self):
        trial = self.ledger.reserve(terms(candidate_system_sha256=digest("larger minimum"), minimum_clusters=40))
        for stratum in STRATA:
            for _ in range(39):
                observation, _, _ = self.append(stratum, 1, trial=trial)
        self.assertEqual(observation["conditional_status"], "open")
        self.assertFalse(any(row["first_crossing"] is not None for row in observation["stratum_results"]))
        for stratum in STRATA:
            observation, _, _ = self.append(stratum, 1, trial=trial)
        self.assertEqual(observation["conditional_status"], "crossed")

    def test_terminal_stratum_preserves_first_crossing_and_refuses_new_cluster(self):
        observation, cluster, rows = self.cross(STRATA[0])
        with self.assertRaisesRegex(ValueError, "STRATUM_ALREADY_CROSSED"):
            self.ledger.commit_cluster(self.trial, digest("after"), (digest("after-member"),), stratum=STRATA[0])
        self.assertEqual(self.ledger.observation(self.trial), observation)
        self.assertEqual(self.ledger.complete_cluster(self.trial, cluster, rows), observation)

    def test_failure_after_stratum_write_rolls_back_every_piece(self):
        cluster, member = digest("atomic"), digest("atomic-member")
        self.ledger.commit_cluster(self.trial, cluster, (member,), stratum=STRATA[0])
        before = self.ledger.observation(self.trial)
        self.ledger.db.execute("""CREATE TRIGGER fail_trial_update BEFORE UPDATE OF wealth ON trials
                                BEGIN SELECT RAISE(ABORT, 'injected trial write failure'); END""")
        rows = (measurement(member, 1),)
        with self.assertRaisesRegex(sqlite3.DatabaseError, "injected trial write failure"):
            self.ledger.complete_cluster(self.trial, cluster, rows)
        self.assertEqual(self.ledger.observation(self.trial), before)
        self.assertEqual(self.ledger.db.execute("SELECT state FROM clusters WHERE id=?", (cluster,)).fetchone()[0],
                         "pending")
        self.ledger.db.execute("DROP TRIGGER fail_trial_update")
        self.assertEqual(self.ledger.complete_cluster(self.trial, cluster, rows)["closed_clusters"], 1)

    def test_reused_exposure_and_changed_completion_cannot_get_new_evidence(self):
        observation, cluster, rows = self.append(STRATA[0], 1)
        with self.assertRaisesRegex(ValueError, "CLUSTER_COMPLETION_CONFLICT"):
            self.ledger.complete_cluster(self.trial, cluster, (measurement(rows[0].member_sha256, -1),))
        with self.assertRaisesRegex(ValueError, "CLUSTER_EXPOSED_MEMBER"):
            self.ledger.commit_cluster(self.trial, digest("different-cluster"), (rows[0].member_sha256,),
                                       stratum=STRATA[1])
        self.assertEqual(self.ledger.observation(self.trial), observation)

    def test_missing_stratum_exhausts_without_refunding_candidate_risk(self):
        first = self.ledger.reserve(terms(candidate_system_sha256=digest("exhaust"), maximum_clusters=4))
        for _ in range(4):
            observation, _, _ = self.append(STRATA[0], 1, trial=first)
        self.assertEqual(observation["conditional_status"], "exhausted")
        self.assertFalse(observation["all_strata_crossed"])
        second = self.ledger.reserve(terms(candidate_system_sha256=digest("successor")))
        self.assertEqual(subject.unpair(self.ledger.observation(first)["alpha"]), F(1, 120))
        self.assertEqual(subject.unpair(self.ledger.observation(second)["alpha"]), F(1, 240))
        self.assertEqual(subject.unpair(self.ledger.budget_observation()["allocated_alpha"]), F(3, 80))

    def test_crossing_never_grants_authenticity_permission_or_future_stability(self):
        for stratum in STRATA:
            observation, _, _ = self.cross(stratum)
        for key in ("source_category_authenticity_verified", "future_drift_stability_verified",
                    "simultaneous_individual_stratum_claims", "sampling_authenticity_verified",
                    "complete_cost_authenticity_verified", "remote_rollback_resistance",
                    "sybil_independence_verified", "evaluation_permission_issued", "useful_work_authorized",
                    "adoption_authorized", "settlement_authorized"):
            self.assertIs(observation[key], False)


if __name__ == "__main__":
    unittest.main()
