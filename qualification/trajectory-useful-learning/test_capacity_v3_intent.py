"""Offline format and evidence controls. Run the native process script separately."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

from capacity_v3_intent import NS, PROTOCOL, _durable, _validate
from capacity_v3_owner import _request
from checkpoint_transport import canonical
from test_capacity_v3 import reserve, root
import useful_learning_gate as gate


HERE = Path(__file__).resolve().parent
RECORDED = HERE / "capacity_v3_intent_results.json"


def normalized(result):
    """Exclude elapsed time only after checking the samples and summary."""
    data = deepcopy(result)
    for row in data["costs"].values():
        times = row.pop("elapsed_ns")
        gate.require(type(times) is list and len(times) == 3
                     and all(type(t) is int and t > 0 for t in times), "invalid elapsed samples")
        gate.require(row.pop("median_ns") == sorted(times)[1], "median mismatch")
        gate.require(row.pop("range_ns") == [min(times), max(times)], "range mismatch")
    return canonical(data)


class IntentControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(RECORDED.read_bytes())

    def test_no_overwrite_and_canonical_requests(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "1.intent"
            _durable(path, b"first")
            with self.assertRaises(FileExistsError):
                _durable(path, b"other")
            self.assertEqual(path.read_bytes(), b"first")
            self.assertEqual(list(path.parent.iterdir()), [path])
        req = _request(root("id"), root("prior"), reserve(), None)
        self.assertEqual(_validate(req), req)
        for wrong in [dict(req, comment="unregistered"), dict(req, kind="Other"),
                      dict(req, draws=dict(count=True, root=root("bad")))]:
            with self.assertRaises(ValueError):
                _validate(wrong)

    def test_recorded_sources_and_no_authority(self):
        data = self.record
        self.assertEqual(data["schema"], NS + "/process-results")
        self.assertEqual(data["protocol"], PROTOCOL)
        self.assertEqual(len(data["source_sha256"]), 4)
        for file, expected in data["source_sha256"].items():
            self.assertEqual(sha256((HERE / file).read_bytes()).hexdigest(), expected)
        for field in ("credit_authorized", "reward_authorized", "production_activation",
                      "independent_custody_verified", "consensus_work_admitted"):
            self.assertIs(data[field], False)

    def test_cut_points_and_exact_retry(self):
        phases = {"before-intent": ("new", 1, 1, 1, 1),
                  "after-intent": ("original-retried", 2, 1, 1, 1),
                  "exit-before-export": ("target-verified", 2, 2, 1, 1),
                  "exit-after-export": ("target-verified", 2, 2, 2, 1),
                  "after-confirm": ("already-confirmed", 2, 2, 2, 2)}
        self.assertEqual(set(self.record["failures"]), set(phases))
        for stage, (route, intents, journal, exports, confirmed) in phases.items():
            row = self.record["failures"][stage]
            self.assertEqual(row["before"], dict(intents=intents, native_log_bytes=1461 * journal,
                                                 exports=exports, confirmed=confirmed))
            self.assertEqual(row["after"], dict(intents=2, native_log_bytes=2922,
                                                exports=2, confirmed=2))
            self.assertEqual(row["spent_attempts"], 1)
            self.assertEqual(row["recovery"], route)
            self.assertEqual(len(row["rejected_alternatives"]), 0 if intents == 1 else 2)
        self.assertEqual(self.record["concurrent"]["routes"], ["already-confirmed", "target-verified"])
        self.assertEqual(self.record["concurrent"]["final"]["native_log_bytes"], 2922)

    def test_counterexamples_are_preserved(self):
        conflicts = self.record["conflicts"]
        self.assertEqual(conflicts["legacy_unknown_without_intent"], "NativeRefusal")
        self.assertEqual(conflicts["unregistered_same_height_fork"], "NativeRefusal")
        self.assertEqual(conflicts["target_missing_event"], "FileNotFoundError")
        self.assertFalse(conflicts["unconfirmed_rollback"]["actual_previous_cas_identifiable"])
        self.assertTrue(conflicts["unconfirmed_rollback"]["same_target"])
        rollbacks = self.record["rollback"]
        self.assertTrue(rollbacks["all_three"]["warm_reader_refused"])
        self.assertTrue(rollbacks["all_three"]["reused_id_allowed"])
        self.assertTrue(rollbacks["only_unexecuted_intent_lost"]["different_candidate_accepted"])
        for label in ("ordinary_and_native", "witness"):
            for request in ("original", "alternative"):
                self.assertIn(rollbacks[label][request], ("FileNotFoundError", "ValueError"))

    def test_cost_accounting_and_comparison(self):
        normalized(self.record)
        ordinary, witnessed = (self.record["costs"][name] for name in ("ordinary", "witnessed"))
        self.assertEqual(ordinary["final_checkpoint"], witnessed["final_checkpoint"])
        self.assertEqual((ordinary["native_calls"], witnessed["native_calls"]), (21, 28))
        self.assertEqual(witnessed["scratch_copied_bytes"], sum(84 + 1461*i for i in range(7)))
        for name, amount in ordinary["retained_logical_bytes"].items():
            self.assertEqual(amount, witnessed["retained_logical_bytes"][name])
        malformed = deepcopy(self.record)
        malformed["costs"]["ordinary"]["elapsed_ns"][0] = False
        with self.assertRaises(ValueError):
            normalized(malformed)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--compare":
        gate.require(normalized(json.loads(Path(sys.argv[2]).read_bytes()))
                     == normalized(json.loads(RECORDED.read_bytes())), "deterministic result mismatch")
        print("exact deterministic results and logical costs match")
    else:
        unittest.main()
