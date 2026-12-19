"""Full-size real pipes, unchanged original helpers and actual native ownership."""
from pathlib import Path
import os
import tempfile
import unittest
from hia.platform.worker_pipe_drain.qualify import qualify, validate


class WorkerPipeDrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_WORKER_PIPE_DRAIN_EVIDENCE")
        cls.output=(Path(selected) / "qualification" if selected else
                    Path(tempfile.mkdtemp(prefix="trnm-worker-pipe-")) / "qualification")
        if not cls.output.is_absolute():
            raise ValueError("HIA_WORKER_PIPE_DRAIN_EVIDENCE must be an absolute fresh directory")
        cls.proof=qualify(cls.output)

    def test_complete_original_real_pipe_bytes_and_exact_shared_limit(self):
        proof=self.proof
        self.assertEqual(proof["status"],"PASS")
        self.assertEqual(len(proof["cases"]),26)
        self.assertTrue(all(row["same_original_result"] for row in proof["cases"]))
        self.assertTrue(proof["original"]["original_operation_bodies_unchanged"])
        by_name={row["name"]:row for row in proof["cases"]}
        self.assertEqual(by_name["full-out"]["native"]["output_lengths"],[8388608,0])
        self.assertEqual(by_name["full-mixed"]["native"]["output_lengths"],[4194304,4194304])
        self.assertEqual(by_name["tail-limit"]["native"]["observations"][-1]["remaining"],1)

    def test_actual_fairness_eintr_and_error_order(self):
        rows={row["name"]:row["native"] for row in self.proof["cases"]}
        self.assertEqual(rows["fairness"]["observations"][1]["reads"],[8,2])
        self.assertEqual(rows["read-out-4"]["observations"][-1]["reads"][0],8)
        self.assertEqual(rows["read-err-4"]["observations"][-1]["reads"][1],8)
        self.assertEqual(rows["limit-order"]["observations"][-1]["pending"],[0,1])
        self.assertTrue(all(row["released"] and row["before_fds"]==row["after_fds"] for row in rows.values()))

    def test_native_c_abi_owned_release_protocol_and_emitter(self):
        self.assertEqual(self.proof["callable_controls"]["controls"],5)
        refusal=self.proof["callable_controls"]["rows"][0]
        self.assertEqual(refusal["unrepresentable_borrowed_fd_refusals"],4)
        self.assertTrue(refusal["live_alias_flags_unchanged"])
        self.assertEqual(self.proof["protocol_controls"]["controls"],10)
        self.assertEqual(self.proof["c_callers"]["controls"],2)
        self.assertFalse(self.proof["runtime_host_business_proxy"])
        self.assertFalse(self.proof["whole_worker_native"])
        self.assertFalse(self.proof["production_activation"])

    def test_complete_readback_rejects_omission_and_coincidentally_wrong_bytes(self):
        self.assertEqual(validate(self.output)["status"],"PASS")
        self.assertEqual(self.proof["readback_controls"]["controls"],21)
        self.assertTrue(self.proof["readback_controls"]["baseline_unchanged"])


if __name__=="__main__":
    unittest.main()
