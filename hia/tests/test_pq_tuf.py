"""Actual original/native TUF message and ordinary owner qualification."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.pq_tuf import contract
from hia.platform.pq_tuf.qualify import qualify

class PqTufMessageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_PQ_TUF_EVIDENCE")
        cls.directory = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-pq-tuf-")) / "qualification"
        if not cls.directory.is_absolute():
            raise ValueError("HIA_PQ_TUF_EVIDENCE must be an absolute fresh directory")
        rust = os.environ.get("HIA_PQ_TUF_RUST_BIN")
        provider = os.environ.get("HIA_PQ_TUF_PROVIDER_ENV")
        if not rust or not provider:
            raise ValueError("Explicit original Rust and provider environment are required")
        print("Retained TUF message evidence: " + str(cls.directory), file=sys.stderr, flush=True)
        cls.proof = qualify(cls.directory, rust_bin=Path(rust), provider_environment=Path(provider),
                            original_prepared=os.environ.get("HIA_PQ_TUF_ORIGINAL_PREPARED"))

    def test_complete_original_crypto_and_tuf_message_comparisons(self):
        proof = self.proof
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual((proof["full_original"]["tests"], proof["full_original"]["doctests"]), (343, 2))
        self.assertEqual(proof["comparison_count"], 206)
        self.assertTrue(all(row["matches_complete_original"] for row in proof["comparisons"]))
        self.assertEqual(proof["original_tuf"]["public_sign_verify_crosschecks"], 3)
        rows = {row["name"]: row for row in proof["comparisons"]}
        self.assertEqual([rows["nested-count-" + value + "-limit"]["status"]
                          for value in ("below", "at", "over")], [0, 0, 4])
        self.assertFalse(proof["whole_tuf_native_complete"])

    def test_ordinary_protocol_failure_prefixes_and_owned_mapping_lifetime(self):
        proof = self.proof["controls"]
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["protocol_and_os_controls"], 32)
        self.assertTrue(all(row["matches"] for row in proof["rows"]))
        self.assertEqual(proof["ordinary_lifetime_observations"], 8)
        live = proof["live_lifetime"]
        self.assertTrue(live["raw_and_work_mappings_absent_after_each_response"])
        self.assertTrue(live["descriptor_set_unchanged"])
        self.assertTrue(live["no_host_language_or_libc_mapping"])
        self.assertFalse(live["ptrace_or_syscall_injection_used"])

    def test_actual_native_emitter_refusals_and_complete_source_fence(self):
        proof = self.proof
        self.assertEqual(len(proof["native_build"]["emitter_atomic_refusals"]), 9)
        self.assertEqual(proof["native_image"], {"bytes": contract.IMAGE_BYTES, "sha256": contract.IMAGE_SHA256})
        self.assertEqual(proof["source_inputs"], proof["source_after"])
        self.assertFalse(proof["native_build"]["emitter_receipt"]["claims"]["fallback_used"])
        self.assertFalse(proof["runtime_host_language"])
        for name in ("hia/platform/pq_tuf/original.py", "hia/platform/pq_tuf/controls.py",
                     "hia/platform/pq_tuf/authoring/presign.py", "hia/tests/test_pq_tuf.py"):
            self.assertIn(name, proof["source_inputs"])

    def test_filtered_or_missing_original_prerequisite_is_refused(self):
        import json
        from hia.tools import qualify_ml_dsa
        original = self.directory / "full-original"
        actual = json.loads((original / "report.json").read_bytes())
        bindings = qualify_ml_dsa.sources()
        mutated = copy.deepcopy(actual)
        mutated["tests"] = mutated["tests"][:-1]
        with self.assertRaisesRegex(ValueError, "Incomplete original target roster"):
            qualify_ml_dsa.validate_original(mutated, original, bindings)
        mutated = copy.deepcopy(actual)
        changed = next(row for row in mutated["stages"] if row["label"] == "test-00")
        changed["argv"].append("--skip=retained")
        with self.assertRaisesRegex(ValueError, "Changed, filtered or unsuccessful original stage"):
            qualify_ml_dsa.validate_original(mutated, original, bindings)

    def test_changed_native_or_retained_original_source_is_refused(self):
        changed = self.directory / "source-negative"
        changed.mkdir()
        for name in ("presign.hepta", "emitter.hepta", "adapter_linux_x64.S"):
            (changed / name).write_bytes((contract.HERE / name).read_bytes())
        for name in ("presign.hepta", "emitter.hepta", "adapter_linux_x64.S"):
            original = (changed / name).read_bytes()
            (changed / name).write_bytes(original + b"\n")
            with patch.object(contract, "HERE", changed):
                with self.assertRaisesRegex(ValueError, "Reviewed TUF native source changed"):
                    contract.require_source_pins()
            (changed / name).write_bytes(original)
        root = self.directory / "changed-original-root"
        for name in (contract.ORIGINAL, contract.RETAINED_TEST):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((contract.ROOT / name).read_bytes())
        for name, error in ((contract.ORIGINAL, "Retained original TUF function changed"),
                            (contract.RETAINED_TEST, "Retained original TUF tests changed")):
            target = root / name
            original = target.read_bytes()
            target.write_bytes(original + b"\n")
            with patch.object(contract, "ROOT", root):
                with self.assertRaisesRegex(ValueError, error):
                    contract.require_source_pins()
            target.write_bytes(original)

if __name__ == "__main__":
    unittest.main()
