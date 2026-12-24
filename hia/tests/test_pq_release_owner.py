"""Actual complete original release APIs versus the normal native initial owner."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from hia.platform.pq_release_owner import contract
from hia.platform.pq_release_owner.qualify import qualify

class PqReleaseInitialOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_PQ_RELEASE_OWNER_EVIDENCE")
        cls.output = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-release-owner-")) / "qualification"
        if not cls.output.is_absolute():
            raise ValueError("HIA_PQ_RELEASE_OWNER_EVIDENCE must be absolute and fresh")
        rust = os.environ.get("HIA_PQ_RELEASE_RUST_BIN")
        provider = os.environ.get("HIA_PQ_RELEASE_PROVIDER_ENV")
        if not rust or not provider:
            raise ValueError("Explicit original Rust and provider environment required")
        print("Retained release owner evidence: " + str(cls.output), file=sys.stderr, flush=True)
        cls.proof = qualify(
            cls.output, rust_bin=Path(rust), provider_environment=Path(provider),
            full_original_base=os.environ.get("HIA_PQ_RELEASE_OWNER_FULL_ORIGINAL"),
            original_repository=os.environ.get("HIA_PQ_RELEASE_OWNER_ORIGINAL_REPOSITORY"),
            original_target=os.environ.get("HIA_PQ_RELEASE_OWNER_ORIGINAL_TARGET"))
    def test_complete_original_public_methods_and_error_order(self):
        proof = self.proof
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual((proof["full_original"]["tests"], proof["full_original"]["doctests"]), (343, 2))
        self.assertEqual(proof["comparison"], {
            "status": "PASS", "cases": 143, "public_observation_fields": 6,
            "complete_original_error_order_controls": 9, "maximum_real_public_keys": 80,
            "root_messages_compared": 143, "root_digests_compared": 143})
        self.assertEqual(proof["original_observations"], proof["native_observations"])
        self.assertTrue(proof["actual_public_original_and_native"])
    def test_normal_abi_concurrency_and_owned_lifetimes(self):
        proof = json.loads((self.output / "normal-controls/report.json").read_text())
        self.assertEqual((proof["status"], len(proof["rows"])), ("PASS", 14))
        rows = {row["name"]: row for row in proof["rows"]}
        self.assertEqual(rows["all-short-transport-extents"]["cases"], 107)
        self.assertEqual(rows["canonical-transport-rejections"]["cases"], 45)
        self.assertEqual(rows["concurrent-shared-material"]["fresh_authorities"], 32)
        self.assertEqual(rows["concurrent-shared-material"]["threads"], 8)
        self.assertEqual(rows["independent-owners-outlive-root-material-and-pin"]["authorities"], 32)
        self.assertIn("ordinary-compiled-c-abi-and-independent-owners", rows)
        self.assertIn("cxx-public-header-admitted", rows)
        self.assertEqual(proof["owned_handles_remaining"], 0)
        self.assertFalse(proof["fault_injection"])
    def test_actual_native_emitter_and_source_bound_readback(self):
        proof = contract.validate(self.output)
        self.assertEqual(proof["image"], contract.IMAGE)
        emitter = json.loads((self.output / "emitter-controls/report.json").read_text())
        self.assertEqual((emitter["status"], emitter["controls"]), ("PASS", 10))
        self.assertTrue(all(row["atomic_refusal_or_exact_output"] for row in emitter["rows"]))
        self.assertEqual(proof["source_inputs"], proof["source_after"])
        self.assertIn("hia/tests/test_pq_release_owner.py", proof["source_inputs"])
        self.assertFalse(proof["runtime_host_business_proxy"])
        self.assertEqual(proof["open_scope"], contract.OPEN)
    def test_changed_sources_images_and_observations_are_refused(self):
        proof = json.loads((self.output / "source-integrity-controls/report.json").read_text())
        self.assertEqual((proof["status"], proof["controls"]), ("PASS", 21))
        self.assertEqual(len(set(proof["names"])), 21)
        for name in ("changed-root-message", "changed-checkpoint", "changed-business-error",
                     "coincidentally-wrong-expiry", "absolute-memory-ds", "absolute-memory-plain",
                     "missing-row", "reordered-rows"):
            self.assertIn(name, proof["names"])
        self.assertFalse(proof["runtime_fault_injection"])

if __name__ == "__main__":
    unittest.main()
