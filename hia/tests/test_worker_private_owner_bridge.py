"""Run the complete private-owner Rust boundary gate in the Worker CI shard."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests import check_worker_private_owner_bridge as gate


class WorkerPrivateOwnerBridge(unittest.TestCase):
    def test_complete_safe_boundary_without_ordinary_worker_selection(self):
        selected = os.environ.get("HIA_PRIVATE_OWNER_BRIDGE_EVIDENCE")
        output = (Path(selected).resolve() if selected else
                  Path(tempfile.mkdtemp(prefix="trnm-private-owner-bridge-")) / "qualification")
        gate.require(not output.is_relative_to(gate.ROOT), "Keep bridge evidence outside the checkout")
        output.mkdir(parents=True, exist_ok=False)
        target = Path(tempfile.mkdtemp(prefix="trnm-private-owner-bridge-target-"))
        caller = Path(__file__).resolve()
        before = gate.identity(caller)
        try:
            proof = gate.qualify(output, target)
        finally:
            after = gate.identity(caller)
            gate.save(output / "unittest-source.json", {
                "source": caller.relative_to(gate.ROOT).as_posix(),
                "before": before, "after": after, "source_unchanged": before == after,
                "cargo_target": str(target),
            })
        self.assertEqual(before, after)
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["native_test_roster"], sorted(gate.TESTS))
        self.assertEqual(proof["execution"]["passed"], 8)
        self.assertTrue(proof["execution"]["complete_roster_executed"])
        self.assertTrue(proof["source_unchanged"])
        self.assertEqual(len(proof["ownership_compile_controls"]), 4)
        self.assertEqual(len(proof["final_image"]["genuine_hia_text"]), 11)
        self.assertTrue(proof["final_image"]["exactly_one_private_context_and_cache"])
        self.assertTrue(proof["strict_clippy"])
        self.assertTrue(proof["ordinary_worker_default_built"])
        self.assertTrue(proof["ordinary_worker_selection_refused"])
        self.assertTrue(proof["unknown_profile_refused"])
        self.assertTrue(proof["partial_link_receipt_refusal"])
        for key in ("worker_consumer_selected", "original_rust_error_equivalence",
                    "allocator_panic_poisoning_clock_equivalence", "ptrace_invoked",
                    "production_activation"):
            self.assertFalse(proof[key], key)


if __name__ == "__main__":
    unittest.main()
