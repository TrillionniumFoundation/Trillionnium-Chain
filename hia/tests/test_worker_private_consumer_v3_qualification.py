"""Full ordinary/selected Worker gate; every original failure remains a failure."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_consumer_v3_qualification import contract as c, qualify


def evidence_parent():
    configured = os.environ.get("HIA_PRIVATE_CONSUMER_V3_EVIDENCE")
    inherited = os.environ.get("HIA_WORKER_SUITE_EVIDENCE")
    if configured:
        return Path(configured).resolve()
    if inherited:
        return Path(inherited).resolve() / "private-consumer-v3-qualification"
    return Path(tempfile.mkdtemp(prefix="trnm-private-consumer-v3-", dir="/tmp"))


class WorkerPrivateConsumerV3Qualification(unittest.TestCase):
    def test_complete_original_and_selected_actual_worker(self):
        parent = evidence_parent()
        c.require(not parent.is_relative_to(c.ROOT), "Keep evidence outside the actual producer checkout")
        parent.mkdir(parents=True, exist_ok=True)
        target_parent = Path(tempfile.mkdtemp(prefix="trnm-private-consumer-v3-targets-", dir="/tmp"))
        source = Path(__file__).resolve()
        before = sha256(source.read_bytes()).hexdigest()
        try:
            result = qualify.qualify(parent / "qualification", target_parent / "cargo")
        finally:
            after = sha256(source.read_bytes()).hexdigest()
            (parent / "unittest-entry.json").write_text(json.dumps({
                "source": str(source), "source_before": before, "source_after": after,
                "evidence": str(parent / "qualification"), "target": str(target_parent / "cargo"),
                "retained_on_success_and_failure": True, "production_activation": False,
            }, sort_keys=True, indent=2) + "\n")
        self.assertEqual(before, after)
        self.assertEqual(result["status"], "PASS", result.get("failure"))
        self.assertTrue(result["all_actual_source_domains_unchanged"])
        self.assertTrue(result["full_worker_accepted"])
        self.assertNotEqual(result["actual_reference"]["head"], result["actual_candidate"]["head"])
        self.assertEqual(result["reference_source_admission"]["source_count"], 439)
        self.assertEqual(result["candidate_source_admission"]["source_count"], 444)
        self.assertEqual(result["static_owner_reproduction"]["archive"], c.ARCHIVE_IDENTITY)
        self.assertEqual(result["static_owner_reproduction"]["members"], 19)
        self.assertEqual(result["static_owner_reproduction"]["public_entries"], 23)
        self.assertEqual(result["static_owner_reproduction"]["native_globals"], 43)
        self.assertEqual(result["static_owner_reproduction"]["genuine_hia_objects"], 11)
        for role, counts in c.COUNTS.items():
            phase = result["actual_worker_phases"][role]
            self.assertEqual(phase["status"], "PASS", role)
            self.assertTrue(phase["source_unchanged"], role)
            self.assertTrue(phase["registry_sources_unchanged"], role)
            self.assertEqual(phase["native_selection"], role == "candidate", role)
            self.assertEqual(phase["fmt"]["status"], "PASS", role)
            self.assertEqual(phase["strict_clippy"]["status"], "PASS", role)
            for name, count in counts.items():
                suite = phase["suites"][name]
                self.assertEqual(len(suite["roster"]), count, (role, name))
                self.assertEqual(suite["execution"]["passed"], count, (role, name))
                self.assertEqual(suite["execution"]["failed"], 0, (role, name))
                self.assertTrue(suite["execution"]["complete_roster_executed"], (role, name))
                self.assertEqual(suite["timeout_seconds"], c.DEADLINES[name], (role, name))
                self.assertFalse(suite["filtered"], (role, name))
        self.assertTrue(result["comparison"]["all_400_original_outcomes_equal"])
        self.assertTrue(result["comparison"]["all_eight_additions_passed"])
        self.assertFalse(result["original_source_pack_is_selected_pack_acceptance"])
        self.assertFalse(result["selected_distributed_source_pack"]["selected_pack_acceptance"])
        self.assertFalse(result["production_activation"])
        self.assertFalse(result["ptrace_invoked"])
        self.assertFalse(result["runtime_failure_relabelled_as_pass"])


if __name__ == "__main__":
    unittest.main()
