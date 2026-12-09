"""Exact statistical and persistent-state controls for the fresh V2 account."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import dev_clustered_usefulness as v1


def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def terms(**changes):
    fields = dict(parent_system_sha256=digest("parent"),
                  candidate_system_sha256=digest("candidate"),
                  distribution_and_cluster_rule_sha256=digest("sampling"),
                  loss_and_complete_cost_rule_sha256=digest("cost-rule"),
                  cost_weight=Fraction(0), minimum_clusters=1, maximum_clusters=100)
    fields.update(changes)
    return v1.MixtureTerms(**fields)


def measurement(member, score):
    p, c = (Fraction(score), Fraction(0)) if score >= 0 else (Fraction(0), -Fraction(score))
    return v1.Measurement(member, v1.Interval(p, p), v1.Interval(c, c),
                          v1.Interval(0, 0), v1.Interval(0, 0))


class MixtureKernelTests(unittest.TestCase):
    def test_bets_use_prior_history_and_quantization_converges(self):
        self.assertEqual(v1.predictable_mixture_bet(0, 0), 0)
        self.assertEqual(v1.predictable_mixture_bet(10, -1), 0)
        for n in (1, 3, 10, 100, 1000, 10000):
            exact = Fraction(1, 20)
            bet = v1.predictable_mixture_bet(n, Fraction(n, 10))
            resolution = 1 << (n + 1).bit_length()
            self.assertLessEqual(bet, exact)
            self.assertLess(exact - bet, Fraction(1, resolution))
        positive, _, _ = v1.advance_mixture_capital((Fraction(1),) * 8, 0, 0, 1)
        negative, _, _ = v1.advance_mixture_capital((Fraction(1),) * 8, 0, 0, -1)
        self.assertEqual(positive[-1], negative[-1])

    def test_conditional_one_step_validity_for_arbitrary_past_capitals(self):
        capital = tuple(Fraction(k + 1, k + 2) for k in range(8))
        prior_wealth = sum(capital) / 8
        for n, total in ((0, 0), (4, 3), (10, -2), (20, Fraction(1, 2))):
            up = v1.advance_mixture_capital(capital, n, total, 1)[2]
            down = v1.advance_mixture_capital(capital, n, total, -1)[2]
            self.assertEqual((up + down) / 2, prior_wealth)
            self.assertLessEqual(Fraction(2, 5) * up + Fraction(3, 5) * down, prior_wealth)

    def test_aggregation_is_average_not_selected_maximum(self):
        capital, total = (Fraction(1),) * 8, Fraction(0)
        for n in range(10):
            capital, total, wealth = v1.advance_mixture_capital(capital, n, total, 1)
        self.assertEqual(wealth, sum(capital) / 8)
        self.assertGreaterEqual(max(capital), 40)
        self.assertLess(wealth, 40)

    def test_complete_path_enumeration_has_exact_null_crossing_bound(self):
        alpha, horizon = Fraction(1, 5), 12
        stack = [(0, (Fraction(1),) * 8, Fraction(0), Fraction(1))]
        crossed = Fraction(0)
        while stack:
            n, capital, total, mass = stack.pop()
            if n == horizon:
                continue
            for score in (-1, 1):
                new, new_total, wealth = v1.advance_mixture_capital(capital, n, total, score)
                if wealth >= 1 / alpha:
                    crossed += mass / 2
                else:
                    stack.append((n + 1, new, new_total, mass / 2))
        self.assertGreater(crossed, 0)
        self.assertLessEqual(crossed, alpha)

    def test_positive_small_gain_path_crosses_without_restart(self):
        # An exposed deterministic control, not independent sampled utility.
        capital, total = (Fraction(1),) * 8, Fraction(0)
        original = Fraction(1)
        original_crossing = None
        mixture_crossing = None
        for n in range(4096):
            score = 1 if n % 20 < 11 else -1
            capital, total, wealth = v1.advance_mixture_capital(capital, n, total, score)
            original *= 1 + Fraction(1, 2) * score
            if n + 1 >= 20 and original >= 40 and original_crossing is None:
                original_crossing = n + 1
            if n + 1 >= 20 and wealth >= 40 and mixture_crossing is None:
                mixture_crossing = n + 1
        self.assertIsNone(original_crossing)
        self.assertIsNotNone(mixture_crossing)
        self.assertLess(mixture_crossing, 4096)


class MixtureLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "v2.sqlite"
        self.ledger = v1.MixtureEvidenceLedger.create(self.path)

    def tearDown(self):
        if self.ledger is not None:
            self.ledger.close()
        self.temp.cleanup()

    def append(self, trial, name, score):
        cluster, member = digest("cluster" + name), digest("member" + name)
        self.ledger.commit_cluster(trial, cluster, (member,))
        rows = (measurement(member, score),)
        return self.ledger.complete_cluster(trial, cluster, rows), cluster, rows

    def test_fresh_namespace_and_bidirectional_v1_file_refusal(self):
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            v1.LocalEvidenceLedger(self.path)
        old_path = self.path.parent / "v1.sqlite"
        original = v1.LocalEvidenceLedger.create(old_path)
        original.close()
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            v1.MixtureEvidenceLedger(old_path)
        old_terms = v1.Terms(digest(1), digest(2), digest(3), digest(4))
        with self.assertRaisesRegex(ValueError, "CLUSTER_TERMS_SCHEMA"):
            self.ledger.reserve(old_terms)
        self.assertEqual(self.ledger.budget_observation()["allocated_candidates"], 0)

    def test_cold_reopen_preserves_capitals_and_exact_replay(self):
        trial = self.ledger.reserve(terms())
        for n, score in enumerate((1, -1, 1, 1)):
            before, cluster, rows = self.append(trial, str(n), score)
        self.ledger.close()
        self.ledger = v1.MixtureEvidenceLedger(self.path)
        self.assertEqual(self.ledger.observation(trial), before)
        self.assertEqual(self.ledger.complete_cluster(trial, cluster, rows), before)
        self.assertEqual(self.ledger.reserve(terms()), trial)
        self.assertEqual(self.ledger.budget_observation()["allocated_candidates"], 1)
        with self.assertRaisesRegex(ValueError, "CLUSTER_COMPLETION_CONFLICT"):
            self.ledger.complete_cluster(trial, cluster, (measurement(rows[0].member_sha256, -1),))
        self.assertEqual(self.ledger.observation(trial), before)

    def test_candidate_risk_is_consumed_without_refund(self):
        first = self.ledger.reserve(terms(maximum_clusters=1))
        obs, _, _ = self.append(first, "first", 0)
        self.assertEqual(obs["conditional_status"], "exhausted")
        second = self.ledger.reserve(terms(candidate_system_sha256=digest("new")))
        self.assertEqual(v1.unpair(self.ledger.observation(first)["alpha"]), Fraction(1, 40))
        self.assertEqual(v1.unpair(self.ledger.observation(second)["alpha"]), Fraction(1, 120))
        self.assertEqual(v1.unpair(self.ledger.budget_observation()["allocated_alpha"]), Fraction(1, 30))

    def test_incomplete_or_reused_members_never_advance_capital(self):
        trial = self.ledger.reserve(terms())
        members = (digest("one"), digest("two"))
        cluster = digest("cluster")
        self.ledger.commit_cluster(trial, cluster, members)
        before = self.ledger.observation(trial)
        with self.assertRaisesRegex(ValueError, "CLUSTER_COMPLETE_ORDERED_MEMBERS_REQUIRED"):
            self.ledger.complete_cluster(trial, cluster, (measurement(members[0], 1),))
        self.assertEqual(self.ledger.observation(trial), before)
        self.ledger.complete_cluster(trial, cluster, tuple(measurement(member, 1) for member in members))
        other = self.ledger.reserve(terms(candidate_system_sha256=digest("other")))
        with self.assertRaisesRegex(ValueError, "CLUSTER_EXPOSED_MEMBER"):
            self.ledger.commit_cluster(other, digest("new-cluster"), (members[0],))
        self.assertEqual(self.ledger.observation(other)["closed_clusters"], 0)

    def test_original_authority_flags_remain_false(self):
        trial = self.ledger.reserve(terms())
        obs, _, _ = self.append(trial, "one", 1)
        for name in ("sampling_authenticity_verified", "complete_cost_authenticity_verified",
                     "remote_rollback_resistance", "sybil_independence_verified",
                     "evaluation_permission_issued", "useful_work_authorized",
                     "adoption_authorized", "settlement_authorized"):
            self.assertIs(obs[name], False)

    def test_failure_after_capital_write_rolls_back_the_entire_completion(self):
        trial = self.ledger.reserve(terms())
        cluster, member = digest("atomic-cluster"), digest("atomic-member")
        self.ledger.commit_cluster(trial, cluster, (member,))
        before = self.ledger.observation(trial)
        self.ledger.db.execute("""CREATE TRIGGER fail_trial_update BEFORE UPDATE OF wealth ON trials
                                BEGIN SELECT RAISE(ABORT, 'injected trial write failure'); END""")
        rows = (measurement(member, 1),)
        with self.assertRaisesRegex(sqlite3.DatabaseError, "injected trial write failure"):
            self.ledger.complete_cluster(trial, cluster, rows)
        self.assertEqual(self.ledger.observation(trial), before)
        self.assertEqual(self.ledger.db.execute("SELECT state FROM clusters WHERE id=?", (cluster,)).fetchone()[0],
                         "pending")
        self.ledger.db.execute("DROP TRIGGER fail_trial_update")
        self.assertEqual(self.ledger.complete_cluster(trial, cluster, rows)["closed_clusters"], 1)

    def test_separately_preallocated_version_shares_bound_total_risk(self):
        # Local files do not authenticate this split; the external risk owner
        # must allocate it before either version sees any evaluation outcome.
        ledgers = (v1.LocalEvidenceLedger.create(self.path.parent / "old-share.sqlite", Fraction(1, 40)),
                   v1.MixtureEvidenceLedger.create(self.path.parent / "new-share.sqlite", Fraction(1, 40)))
        try:
            for ledger, cls in zip(ledgers, (v1.Terms, v1.MixtureTerms)):
                for n in range(5):
                    ledger.reserve(cls(digest("p"), digest(n), digest("s"), digest("c")))
            budgets = [ledger.budget_observation() for ledger in ledgers]
            self.assertEqual(sum(v1.unpair(value["total_alpha"]) for value in budgets), Fraction(1, 20))
            self.assertEqual(sum(v1.unpair(value["allocated_alpha"]) for value in budgets), Fraction(1, 24))
        finally:
            for ledger in ledgers:
                ledger.close()

    def test_concurrent_wal_completion_has_one_consistent_read_snapshot(self):
        self.ledger.db.execute("PRAGMA journal_mode=WAL")
        trial = self.ledger.reserve(terms())
        cluster, member = digest("concurrent-cluster"), digest("concurrent-member")
        self.ledger.commit_cluster(trial, cluster, (member,))
        before = self.ledger.observation(trial)
        other = v1.MixtureEvidenceLedger(self.path)
        original = self.ledger.state_observation
        def interleaved(row):
            self.ledger.state_observation = original
            other.complete_cluster(trial, cluster, (measurement(member, 1),))
            return original(row)
        self.ledger.state_observation = interleaved
        try:
            self.assertEqual(self.ledger.observation(trial), before)
            self.assertEqual(self.ledger.observation(trial)["closed_clusters"], 1)
        finally:
            self.ledger.state_observation = original
            other.close()

    def test_actual_process_exit_after_intent_then_cold_completion(self):
        trial = self.ledger.reserve(terms())
        cluster, member = digest("crash-cluster"), digest("crash-member")
        self.ledger.close()
        self.ledger = None
        source = ("import os; from dev_clustered_usefulness import MixtureEvidenceLedger; "
                  f"ledger=MixtureEvidenceLedger({str(self.path)!r}); "
                  f"ledger.commit_cluster({trial!r},{cluster!r},({member!r},)); os._exit(77)")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parent) + os.pathsep + env.get("PYTHONPATH", "")
        child = subprocess.run([sys.executable, "-c", source], env=env, capture_output=True, timeout=10)
        self.assertEqual(child.returncode, 77, child.stderr.decode())
        self.ledger = v1.MixtureEvidenceLedger(self.path)
        self.assertEqual(self.ledger.observation(trial)["closed_clusters"], 0)
        rows = (measurement(member, 1),)
        once = self.ledger.complete_cluster(trial, cluster, rows)
        self.assertEqual(once["closed_clusters"], 1)
        self.assertEqual(self.ledger.complete_cluster(trial, cluster, rows), once)

    def test_actual_exit_mid_completion_leaves_all_capital_unadvanced(self):
        trial = self.ledger.reserve(terms())
        cluster, member = digest("mid-crash-cluster"), digest("mid-crash-member")
        self.ledger.commit_cluster(trial, cluster, (member,))
        before = self.ledger.observation(trial)
        self.ledger.close()
        self.ledger = None
        source = f'''import os
from dev_clustered_usefulness import MixtureEvidenceLedger, Measurement, Interval
class CrashLedger(MixtureEvidenceLedger):
    def advance_wealth(self, trial, terms, lower):
        super().advance_wealth(trial, terms, lower)
        os._exit(77)
ledger = CrashLedger({str(self.path)!r})
row = Measurement({member!r}, Interval(1,1), Interval(0,0), Interval(0,0), Interval(0,0))
ledger.complete_cluster({trial!r}, {cluster!r}, (row,))
'''
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parent) + os.pathsep + env.get("PYTHONPATH", "")
        child = subprocess.run([sys.executable, "-c", source], env=env, capture_output=True, timeout=10)
        self.assertEqual(child.returncode, 77, child.stderr.decode())
        self.ledger = v1.MixtureEvidenceLedger(self.path)
        self.assertEqual(self.ledger.observation(trial), before)
        row = measurement(member, 1)
        self.assertEqual(self.ledger.complete_cluster(trial, cluster, (row,))["closed_clusters"], 1)


if __name__ == "__main__":
    unittest.main()
