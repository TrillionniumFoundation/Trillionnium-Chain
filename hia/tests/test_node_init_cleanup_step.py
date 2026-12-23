"""Actual pure native HIA cleanup plan tests; no filesystem syscalls."""
from pathlib import Path
import unittest
from hia.tests.native_support import NativeModule
from hia.tests.node_init_cleanup_vectors import vectors

SOURCE = Path(__file__).resolve().parents[1] / "platform/node_init_cleanup_v1/step.hepta"

class NodeInitCleanupStepTests(unittest.TestCase):
    def check_backend(self, backend):
        all_cases = vectors()
        # Direct's established fixture wrapper is capped at1MiB; the public
        # selected entry is pinned Selfhost. Keep every wide case on that real
        # backend using the existing explicit private-input opt-in.
        wide = [c for c in all_cases if len(c["arguments"][0]) > (1 << 20)]
        self.assertEqual([c["name"] for c in wide], [
            "wide-marker-no-host-cap", "wide-marker-late-nul", "wide-directory-late-nul"])
        cases = all_cases if backend == "selfhost" else [c for c in all_cases if c not in wide]
        options = {"max_input_extent": 17 << 20} if backend == "selfhost" else {}
        with NativeModule(SOURCE, byte_exports=("f0",), backend=backend, **options) as module:
            observed = module.call_many([("f0", c["arguments"]) for c in cases], timeout=60)
            self.assertEqual(len(observed), len(cases))
            for case, call in zip(cases, observed):
                with self.subTest(backend=backend, case=case["name"]):
                    call.require_returned()
                    self.assertEqual(call.value, case["status"])
                    self.assertEqual(call.arguments, case["expected_arguments"])

    def test_direct_complete_cleanup_decisions_and_atomic_refusal(self):
        self.check_backend("direct")

    def test_selfhost_complete_cleanup_decisions_and_atomic_refusal(self):
        self.check_backend("selfhost")

if __name__ == "__main__":
    unittest.main()
