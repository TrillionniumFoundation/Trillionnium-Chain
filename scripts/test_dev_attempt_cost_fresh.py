"""Fresh local wait4 measurements and historical-schema shape tests; never funding."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import dev_attempt_cost_readback as attempt
from dev_circuit_evaluation import read, record, sha


class FreshAttemptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.job = Path(self.tmp.name)
        self.admission = {"schema":"trnm-isolated-circuit-evaluation-request-v1","scope":"fresh-local-fixture"}
        record(self.job/"ADMISSION.json", self.admission)

    def run_child(self, body, timeout=5):
        return attempt.measure(self.job,[sys.executable,"-B","-c",body],dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),timeout_seconds=timeout)

    def successful(self):
        cpu,wall=self.run_child("print(sum(i*i for i in range(10000)))")
        self.assertGreater(cpu,0)
        self.assertGreater(wall,0)
        self.assertEqual((self.job/"evaluation.stdout").read_text().strip(),str(sum(i*i for i in range(10000))))
        return dict(schema="trnm-isolated-circuit-evaluation-cost-v3",cpu_ns=cpu,wall_ns=wall,**attempt.attempt_cost_fields(self.job))

    def verify(self,cost):
        return attempt.verify_attempt_cost(self.job,cost,admission=self.admission)

    def rewrite(self,name,value):
        p=self.job/name;p.unlink();record(p,value)

    def test_actual_owned_wait4_and_retained_readback(self):
        cost=self.successful()
        result=self.verify(cost)
        self.assertEqual(result["scope"],"owned_child_and_reaped_descendants")
        self.assertTrue(result["attempt_receipt_bound"])
        self.assertFalse(result["cost_completeness_verified"])
        self.assertFalse(result["execution_authenticated"])

    def test_actual_nonzero_exit_cannot_be_read_as_success(self):
        with self.assertRaises(subprocess.CalledProcessError): self.run_child("raise SystemExit(7)")
        a=read(self.job/attempt.ATTEMPT_FILE)
        self.assertEqual((a["child_status"],a["returncode"],a["error_type"]),("failed",7,"CalledProcessError"))
        cost=dict(schema="trnm-isolated-circuit-evaluation-cost-v3",cpu_ns=a["cpu_ns"],wall_ns=a["wall_ns"],**attempt.attempt_cost_fields(self.job))
        with self.assertRaisesRegex(ValueError,"attempt scope"): self.verify(cost)

    def test_actual_timeout_reaps_child_and_never_claims_success(self):
        with self.assertRaises(subprocess.TimeoutExpired): self.run_child("import time;time.sleep(2)",.05)
        a=read(self.job/attempt.ATTEMPT_FILE)
        self.assertEqual(a["child_status"],"failed")
        self.assertEqual(a["error_type"],"TimeoutExpired")
        self.assertFalse(a["execution_authority"])

    def test_no_second_launch_after_attempt(self):
        self.successful()
        before=(self.job/attempt.ATTEMPT_FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,"already recorded"): self.run_child("raise SystemExit(9)")
        self.assertEqual((self.job/attempt.ATTEMPT_FILE).read_bytes(),before)

    def test_tampered_log_refusal(self):
        cost=self.successful()
        with (self.job/"evaluation.stdout").open("ab") as f:f.write(b"tamper")
        with self.assertRaisesRegex(ValueError,"logs differ"): self.verify(cost)

    def test_rehashed_counter_mismatch_refusal(self):
        cost=self.successful()
        cost["cpu_ns"]+=1
        with self.assertRaisesRegex(ValueError,"counters differ"): self.verify(cost)

    def test_rehashed_invalid_authority_refusal(self):
        cost=self.successful()
        a=read(self.job/attempt.ATTEMPT_FILE);a["execution_authority"]=True
        self.rewrite(attempt.ATTEMPT_FILE,a)
        cost["evaluation_attempt_sha256"]=sha((self.job/attempt.ATTEMPT_FILE).read_bytes())
        with self.assertRaisesRegex(ValueError,"attempt scope"): self.verify(cost)

    def test_no_epoch_upgrade(self):
        cost={"schema":"trnm-isolated-circuit-evaluation-cost-v1"}
        self.assertFalse(self.verify(cost)["attempt_receipt_bound"])
        cost["cost_completeness_verified"]=True
        with self.assertRaisesRegex(ValueError,"historical cost"): self.verify(cost)
        old={"schema":"trnm-isolated-circuit-evaluation-cost-v3"}
        self.admission["schema"]="trnm-isolated-circuit-evaluation-request-v3"
        with self.assertRaisesRegex(ValueError,"exact cost epoch"): self.verify(old)

    def test_fresh_v2_shape_remains_nonisolated_and_unauthenticated(self):
        # Authored wire shape only; these counters are not measured historical data.
        request = sha((self.job/"ADMISSION.json").read_bytes())
        cmd = "a"*64
        intent = record(self.job/attempt.INTENT_FILE,{"schema":attempt.INTENT_SCHEMA_V1,"request_sha256":request,
            "command_sha256":cmd,"attempt_nonce":"b"*32,"execution_authority":False})
        logs={}
        for name in ("evaluation.stdout","evaluation.stderr"):
            (self.job/name).write_bytes(b"fresh shape")
            logs[name]=sha(b"fresh shape")
        pin=record(self.job/attempt.ATTEMPT_FILE,{"schema":attempt.ATTEMPT_SCHEMA_V1,"request_sha256":request,
            "command_sha256":cmd,"intent_sha256":intent,"child_status":"succeeded","returncode":0,
            "error_type":None,"cpu_ns":11,"wall_ns":22,"cpu_scope":attempt.CPU_SCOPE_V1,
            "logs":logs,"cost_completeness_verified":False,"execution_authority":False})
        result=self.verify({"schema":"trnm-isolated-circuit-evaluation-cost-v2","cpu_ns":11,"wall_ns":22,
            "evaluation_attempt_sha256":pin,"cpu_scope":attempt.CPU_SCOPE_V1,"cost_completeness_verified":False})
        self.assertEqual(result["scope"],"historical_process_children_delta")
        self.assertIs(result["concurrent_child_cpu_isolation_declared"],False)
        self.assertIs(result["execution_authenticated"],False)

    def test_scope_and_family_refused(self):
        cost=self.successful()
        other=dict(cost,schema="trnm-isolated-plain-paired-evaluation-cost-v3")
        with self.assertRaisesRegex(ValueError,"cost family"): self.verify(other)
        prior=dict(cost,schema="trnm-isolated-circuit-evaluation-cost-v2")
        with self.assertRaisesRegex(ValueError,"cost scope"): self.verify(prior)


if __name__ == "__main__":
    unittest.main()
