"""Execute the complete HIA I/O decision source on both pinned native backends."""
from pathlib import Path
import unittest
from hia.tests.native_support import NativeModule
from hia.tests.node_init_io_step_vectors import vectors

SOURCE = Path(__file__).resolve().parents[1] / "platform/node_init_io_v1/step.hepta"


class NodeInitIoStepNativeTests(unittest.TestCase):
    def check_backend(self, backend):
        cases = vectors()
        with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
            sent = [("f0", [case["request"], b"\xa5" * case["size"], b"\xce" * 31]) for case in cases]
            results = module.call_many(sent, timeout=60)
            self.assertEqual(len(results), len(cases))
            for case, result in zip(cases, results):
                with self.subTest(backend=backend, case=case["name"]):
                    result.require_returned()
                    expected = b"\xa5" * case["size"] if case["expected"] is None else (
                        case["expected"] + b"\xa5" * (case["size"] - 48)
                    )
                    self.assertEqual(result.value, case["status"])
                    self.assertEqual(result.arguments, [case["request"], expected, b"\xce" * 31])

    def test_direct_complete_transition_and_atomic_refusal(self):
        self.check_backend("direct")

    def test_selfhost_complete_transition_and_atomic_refusal(self):
        self.check_backend("selfhost")


if __name__ == "__main__":
    unittest.main()
