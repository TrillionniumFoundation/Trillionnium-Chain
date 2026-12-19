"""Execute complete real Worker suites in both reviewed source domains."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_main_split_v2 import contract as c, qualify


class WorkerPrivateMainSplitV2Qualification(unittest.TestCase):
    def test_real_split_reference_and_candidate_complete_worker(self):
        configured = os.environ.get("HIA_PRIVATE_MAIN_SPLIT_V2_EVIDENCE")
        parent = (Path(configured).resolve() if configured else
                  Path(tempfile.mkdtemp(prefix="trnm-private-main-split-v2-")))
        parent.mkdir(parents=True, exist_ok=True)
        targets = Path(tempfile.mkdtemp(prefix="trnm-private-main-split-targets-"))
        source = Path(__file__).resolve()
        before = sha256(source.read_bytes()).hexdigest()
        evidence = parent / "qualification"
        try:
            proof = qualify.qualify(evidence, targets)
        finally:
            after = sha256(source.read_bytes()).hexdigest()
            (parent / "unittest-entry.json").write_text(json.dumps({
                "module": str(source), "source_before": before, "source_after": after,
                "evidence": str(evidence), "targets": str(targets),
                "retained_on_success_and_failure": True, "production_activation": False,
            }, sort_keys=True, indent=2) + "\n")
        self.assertEqual(before, after)
        self.assertEqual(proof["status"], "PASS")
        self.assertTrue(proof["all_actual_source_domains_unchanged"])
        self.assertNotEqual(proof["actual_candidate"]["head"], proof["actual_reference"]["head"])
        self.assertEqual(proof["historical_union_count"], 231)
        self.assertEqual(proof["historical_gate_count"], 16)
        self.assertEqual(len(proof["negative_controls"]), 9)
        self.assertTrue(proof["unchanged_raw_gate_refuses_actual_candidate"])
        self.assertEqual(proof["reference_static_reproduction"]["archive"], c.original.STATIC_ARCHIVE)
        self.assertTrue(proof["scope"]["default_worker_compiled_and_executed_in_both_domains"])
        for name in ("legacy_raw_gate_accepts_projection", "legacy_raw_gates_changed",
                     "native_consumer_source_routing_implemented", "native_worker_profile_accepted",
                     "production_dispatch_changed", "production_activation",
                     "runtime_error_poisoning_equivalence", "debug_source_locations_equivalent",
                     "ptrace_invoked"):
            self.assertFalse(proof["scope"][name], name)
        expected = {"trnm-worker-agent": 390, "flush_bounded_runtime": 5, "private_submit_stdio": 5}
        self.assertEqual(set(proof["actual_worker_phases"]), {"reference", "candidate"})
        for role, phase in proof["actual_worker_phases"].items():
            self.assertEqual(phase["status"], "PASS", role)
            self.assertTrue(phase["source_unchanged"], role)
            self.assertFalse(phase["native_selection"], role)
            self.assertEqual(set(phase["suites"]), set(expected), role)
            for name, count in expected.items():
                suite = phase["suites"][name]
                with self.subTest(role=role, suite=name):
                    self.assertEqual(len(suite["roster"]), count)
                    self.assertEqual(suite["execution"]["status"], "PASS")
                    self.assertEqual(suite["execution"]["passed"], count)
                    self.assertEqual(suite["execution"]["failed"], 0)
                    self.assertTrue(suite["execution"]["complete_roster_executed"])
        self.assertTrue(proof["actual_worker_phases"]["candidate"]["unchanged_native_profile_refuses_candidate"])


if __name__ == "__main__":
    unittest.main()
