"""Actual original public TUF API versus the normal same-process HIA owner."""
import json,os,sys,tempfile,unittest
from pathlib import Path
from hia.platform.pq_tuf_owner import contract
from hia.platform.pq_tuf_owner.qualify import qualify

class PqTufOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_PQ_TUF_OWNER_EVIDENCE")
        cls.output=Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-tuf-pq-owner-"))/"qualification"
        if not cls.output.is_absolute():raise ValueError("HIA_PQ_TUF_OWNER_EVIDENCE must be absolute and fresh")
        rust=os.environ.get("HIA_PQ_TUF_RUST_BIN");provider=os.environ.get("HIA_PQ_TUF_PROVIDER_ENV")
        if not rust or not provider:raise ValueError("Explicit original Rust and provider environment required")
        print("Retained TUF/PQ owner evidence: "+str(cls.output),file=sys.stderr,flush=True)
        cls.proof=qualify(cls.output,rust_bin=Path(rust),provider_environment=Path(provider),
            original_base=os.environ.get("HIA_PQ_TUF_OWNER_ORIGINAL_BASE"),
            full_original_base=os.environ.get("HIA_PQ_TUF_OWNER_FULL_ORIGINAL"))

    def test_complete_original_and_public_method_results(self):
        p=self.proof
        self.assertEqual(p["status"],"PASS")
        self.assertEqual((p["full_original"]["tests"],p["full_original"]["doctests"]),(343,2))
        self.assertEqual(p["comparison"],{"status":"PASS","cases":206,"signatures":139,
            "borrowed_variants":294,"owned_variants":294,"normalization_byte_comparisons":206})
        self.assertEqual(p["original_observations"],p["native_observations"])
        self.assertTrue(p["actual_public_original_and_native"])

    def test_normal_abi_concurrency_and_independent_owned_lifetimes(self):
        p=json.loads((self.output/"normal-controls/report.json").read_text())
        self.assertEqual((p["status"],len(p["rows"])),("PASS",31))
        rows={r["name"]:r for r in p["rows"]}
        self.assertEqual(rows["concurrent-immutable-shared-inputs"]["calls"],32)
        self.assertEqual(rows["concurrent-immutable-shared-inputs"]["threads"],8)
        self.assertEqual(rows["eight-independent-owned-results-outlive-all-inputs"]["results"],8)
        self.assertIn("ordinary-compiled-c-abi-and-owner-lifetimes",rows)
        self.assertIn("cxx-public-header-admitted",rows)
        self.assertFalse(p["fault_injection"])

    def test_actual_native_emitter_and_source_bound_readback(self):
        p=contract.validate(self.output)
        self.assertEqual(p["image"],contract.IMAGE)
        e=json.loads((self.output/"emitter-controls/report.json").read_text())
        self.assertEqual((e["status"],e["controls"]),("PASS",10))
        self.assertTrue(all(r["atomic_refusal_or_exact_output"] for r in e["rows"]))
        self.assertEqual(p["source_inputs"],p["source_after"])
        self.assertIn("hia/tests/test_pq_tuf_owner.py",p["source_inputs"])
        self.assertFalse(p["runtime_host_business_proxy"])
        self.assertEqual(p["open_scope"],contract.OPEN)

    def test_changed_sources_images_and_observations_are_refused(self):
        p=json.loads((self.output/"source-integrity-controls/report.json").read_text())
        self.assertEqual((p["status"],p["controls"]),("PASS",16))
        self.assertEqual(len(set(p["names"])),16)
        self.assertIn("changed-normalized-value",p["names"])
        self.assertIn("changed-signature",p["names"])
        self.assertIn("missing-row",p["names"])
        self.assertIn("reordered-rows",p["names"])
        self.assertFalse(p["runtime_fault_injection"])

if __name__=="__main__":
    unittest.main()
