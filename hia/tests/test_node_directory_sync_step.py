"""Execute directory-sync decisions on both real native backends."""
from pathlib import Path
import unittest
from hia.tests.native_support import NativeModule
from hia.tests.node_directory_sync_vectors import vectors
SOURCE=Path(__file__).resolve().parents[1]/"platform/node_directory_sync_v1/step.hepta"
class NodeDirectorySyncStepTests(unittest.TestCase):
    def check_backend(self,backend):
        all_cases=vectors()
        wide=[c for c in all_cases if len(c["arguments"][0])>(1<<20)]
        self.assertEqual([c["name"] for c in wide],["wide-path-no-cap","wide-path-late-nul"])
        cases=all_cases if backend=="selfhost" else [c for c in all_cases if len(c["arguments"][0])<=(1<<20)]
        options={"max_input_extent":17<<20} if backend=="selfhost" else {}
        with NativeModule(SOURCE,byte_exports=("f0",),backend=backend,**options) as module:
            for begin in range(0,len(cases),512):
                batch=cases[begin:begin+512]
                observed=module.call_many([("f0",c["arguments"]) for c in batch],timeout=60)
                self.assertEqual(len(observed),len(batch))
                for case,call in zip(batch,observed):
                    with self.subTest(backend=backend,case=case["name"]):
                        call.require_returned()
                        self.assertEqual(call.value,case["status"])
                        self.assertEqual(call.arguments,case["expected_arguments"])
    def test_direct_directory_sync_and_atomic_refusal(self):
        self.check_backend("direct")
    def test_selfhost_directory_sync_and_atomic_refusal(self):
        self.check_backend("selfhost")
if __name__=="__main__":
    unittest.main()
