"""Operational/statistical controls; these are not independent-user outcomes."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from dev_clustered_usefulness import (Interval, LocalEvidenceLedger, Measurement,
                                      Terms, pair, unpair)


def digest(label):
    return hashlib.sha256(label.encode()).hexdigest()


def terms(candidate="candidate", **kwargs):
    return Terms(digest("parent"), digest(candidate), digest("prospective-user-clusters"),
                 digest("frozen-loss-full-cost"), **kwargs)


def measured(member, gain=1, parent_cost=0, candidate_cost=0):
    p, c = (1, 1 - gain) if gain >= 0 else (1 + gain, 1)
    return Measurement(member, Interval(F(p), F(p)), Interval(F(c), F(c)),
                       Interval(F(parent_cost), F(parent_cost)),
                       Interval(F(candidate_cost), F(candidate_cost)))


class ClusteredUsefulnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.sqlite3"
        self.ledger = LocalEvidenceLedger.create(self.path)

    def tearDown(self):
        self.ledger.close()
        self.temp.cleanup()

    def add(self, trial, index, rows):
        cluster = digest("cluster" + str(index))
        self.ledger.commit_cluster(trial, cluster, tuple(r.member_sha256 for r in rows))
        return self.ledger.complete_cluster(trial, cluster, tuple(rows))

    def test_correlated_members_count_as_one_cluster(self):
        trial = self.ledger.reserve(terms(cost_weight=F(0)))
        rows = [measured(digest(str(i))) for i in range(64)]
        result = self.add(trial, 1, rows)
        self.assertEqual(result["closed_clusters"], 1)
        self.assertEqual(unpair(result["exact_wealth"]), F(3, 2))
        self.assertIsNone(result["first_crossing"])
        # Treating 64 correlated copies as independent would falsely cross.
        self.assertGreater(F(3, 2)**64, 1 / F(1, 40))

    def test_member_relabel_does_not_reset_risk_allocation(self):
        trial = self.ledger.reserve(terms())
        again = self.ledger.reserve(terms())
        self.assertEqual(trial, again)
        self.assertEqual(self.ledger.budget_observation()["allocated_candidates"], 1)
        for i in range(1, 20):
            self.ledger.reserve(terms(candidate=str(i)))
        self.assertEqual(unpair(self.ledger.budget_observation()["allocated_alpha"]), F(1, 21))

    def test_pending_commit_and_budget_survive_real_process_exit(self):
        trial = self.ledger.reserve(terms())
        command = ("from dev_clustered_usefulness import LocalEvidenceLedger;import os;"
                   "l=LocalEvidenceLedger(" + repr(str(self.path)) + ");"
                   "l.commit_cluster(" + repr(trial) + "," + repr(digest("crash")) +
                   ",(" + repr(digest("crash-member")) + ",));os._exit(77)")
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).parent))
        result = subprocess.run([sys.executable, "-c", command], env=env, check=False,
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 77, result.stderr)
        self.ledger.close()
        self.ledger = LocalEvidenceLedger(self.path)
        self.assertEqual(self.ledger.reserve(terms()), trial)
        self.assertEqual(self.ledger.budget_observation()["allocated_candidates"], 1)
        with self.assertRaisesRegex(ValueError, "PRIOR_UNRESOLVED"):
            self.ledger.commit_cluster(trial, digest("skip"), (digest("new-member"),))
        self.ledger.complete_cluster(trial, digest("crash"), (measured(digest("crash-member")),))

    def test_missing_unfavorable_member_cannot_close_cluster(self):
        trial = self.ledger.reserve(terms())
        a, b = digest("positive"), digest("negative")
        self.ledger.commit_cluster(trial, digest("all"), (a, b))
        with self.assertRaisesRegex(ValueError, "COMPLETE_ORDERED"):
            self.ledger.complete_cluster(trial, digest("all"), (measured(a),))
        result = self.ledger.complete_cluster(trial, digest("all"),
                                              (measured(a), measured(b, gain=-1)))
        self.assertEqual(unpair(result["exact_wealth"]), 1)

    def test_replay_after_reopen_is_idempotent_but_changed_result_refuses(self):
        trial = self.ledger.reserve(terms())
        row = measured(digest("member"))
        result = self.add(trial, 1, [row])
        self.ledger.close()
        self.ledger = LocalEvidenceLedger(self.path)
        self.assertEqual(self.ledger.complete_cluster(trial, digest("cluster1"), (row,)), result)
        with self.assertRaisesRegex(ValueError, "COMPLETION_CONFLICT"):
            self.ledger.complete_cluster(trial, digest("cluster1"),
                                         (measured(row.member_sha256, gain=-1),))
        self.assertEqual(self.ledger.observation(trial), result)

    def test_exposed_member_cannot_be_reused_by_another_candidate(self):
        first = self.ledger.reserve(terms())
        second = self.ledger.reserve(terms(candidate="second"))
        member = digest("member")
        self.add(first, 1, [measured(member)])
        with self.assertRaisesRegex(ValueError, "EXPOSED_MEMBER"):
            self.ledger.commit_cluster(second, digest("another-cluster"), (member,))
        self.assertIsNone(self.ledger.db.execute("SELECT id FROM clusters WHERE id=?",
                                                (digest("another-cluster"),)).fetchone())

    def test_conservative_complete_cost_interval_prevents_false_net_gain(self):
        t = self.ledger.reserve(terms(minimum_clusters=1))
        member = digest("expensive")
        row = Measurement(member, Interval(F(1), F(1)), Interval(F(0), F(0)),
                          Interval(F(0), F(0)), Interval(F(0), F(1)))
        self.assertEqual(row.bounds(F(1), F(1)), (F(0), F(1)))
        result = self.add(t, 1, [row])
        self.assertEqual(unpair(result["exact_wealth"]), 1)
        # An unbounded cost is not silently substituted with a zero cost.
        with self.assertRaisesRegex(ValueError, "EXACT_RATIONAL"):
            Measurement(member, row.parent_loss, row.candidate_loss,
                        row.parent_cost, Interval(F(0), None)).bounds(F(1), F(1))

    def test_interval_direction_and_equal_cluster_weight(self):
        row = Measurement(digest("intervals"), Interval(F(3, 4), F(1)),
                          Interval(F(0), F(1, 4)), Interval(F(1, 4), F(1, 2)),
                          Interval(F(1, 2), F(3, 4)))
        self.assertEqual(row.bounds(F(1), F(2)), (F(-1, 2), F(1)))

    def test_exact_boundary_and_terminal_no_more_sampling(self):
        t = self.ledger.reserve(terms(cost_weight=F(0), minimum_clusters=1))
        for i in range(10):
            result = self.add(t, i, [measured(digest("m" + str(i)))])
        self.assertEqual(result["conditional_status"], "crossed")
        self.assertEqual(result["first_crossing"], 10)
        self.assertEqual(unpair(result["exact_wealth"]), F(3, 2)**10)
        self.assertFalse(result["useful_work_authorized"])
        self.assertFalse(result["settlement_authorized"])
        with self.assertRaisesRegex(ValueError, "TRIAL_TERMINAL"):
            self.ledger.commit_cluster(t, digest("after"), (digest("unused"),))

    def test_maximum_cluster_exhaustion_is_not_no_gain_proof_or_refund(self):
        t = self.ledger.reserve(terms(minimum_clusters=1, maximum_clusters=2))
        self.add(t, 1, [measured(digest("a"), gain=0)])
        result = self.add(t, 2, [measured(digest("b"), gain=0)])
        self.assertEqual(result["conditional_status"], "exhausted")
        self.assertEqual(self.ledger.reserve(terms(minimum_clusters=1, maximum_clusters=2)), t)
        self.assertEqual(unpair(self.ledger.budget_observation()["allocated_alpha"]), F(1, 40))

    def test_arithmetic_and_type_domain(self):
        for invalid in (True, 0.0, float("nan"), float("inf"), "1/2"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.ledger.reserve(terms(cost_weight=invalid))
        for interval in (Interval(F(-1), F(0)), Interval(F(1), F(0)), Interval(F(0), F(2))):
            with self.assertRaises(ValueError):
                interval.checked(1)
        # This exceeds Python's default decimal conversion ceiling.
        giant = F(3, 2)**20000
        self.assertEqual(unpair(pair(giant)), giant)

    def test_independent_sqlite_connection_cannot_double_spend_cluster(self):
        t = self.ledger.reserve(terms())
        row = measured(digest("once"))
        self.ledger.commit_cluster(t, digest("once-cluster"), (row.member_sha256,))
        other = LocalEvidenceLedger(self.path)
        try:
            a = self.ledger.complete_cluster(t, digest("once-cluster"), (row,))
            b = other.complete_cluster(t, digest("once-cluster"), (row,))
            self.assertEqual(a, b)
            self.assertEqual(a["closed_clusters"], 1)
        finally:
            other.close()


if __name__ == "__main__":
    unittest.main()
