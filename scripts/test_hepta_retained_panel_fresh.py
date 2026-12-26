"""Actual fresh local development target/retained-panel state-machine controls."""
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest


BIN = Path(sys.argv.pop(1)).resolve(strict=True)
BUNDLE = Path(sys.argv.pop(1)).resolve(strict=True)
CASES = json.loads(BUNDLE.read_bytes())["cases"]
OP = "20" * 32


class RetainedPanelFreshTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="fresh-retained-panel-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "target-probe"

    def call(self, *args, expected=0):
        result = subprocess.run([str(BIN), *map(str,args)], cwd=self.base,
                                capture_output=True, timeout=30)
        if expected is None:
            self.assertNotEqual(result.returncode,0, result.stdout.decode(errors="replace"))
        else:
            self.assertEqual(result.returncode,expected,result.stderr.decode(errors="replace"))
        if result.returncode == 0:
            return json.loads(result.stdout)
        self.assertEqual(result.stdout,b"")
        return result.stderr.decode(errors="replace")

    def prepare(self, name):
        case = CASES[name]
        inputs = self.base / "inputs"
        inputs.mkdir(mode=0o700)
        for role, filename in (("worker","worker.json"),("contract","pair.json"),
                               ("parent","parent.json"),("candidate","candidate.json")):
            (inputs/filename).write_bytes(bytes.fromhex(case[role]))
        labels=self.base/"labels.json"; labels.write_bytes(bytes.fromhex(case["plan"]))
        exposure=self.base/"exposure.json"; exposure.write_bytes(bytes.fromhex(case["exposure"]))
        self.assertEqual(hashlib.sha256(labels.read_bytes()).hexdigest(),case["plan_sha256"])
        self.assertEqual(hashlib.sha256(exposure.read_bytes()).hexdigest(),case["exposure_sha256"])
        prepared=self.call("prepare",self.root,inputs)
        self.assertEqual(prepared["status"],"PREPARED_DEVELOPMENT_TARGET")
        self.assertFalse(prepared["evaluation_authorization_created"])
        self.assertEqual(prepared["target_checkpoint"]["sequence"],0)
        return case,labels,exposure

    def panel(self, name):
        case,labels,exposure=self.prepare(name)
        status=self.call("panel-prepare",self.root,labels,exposure)
        self.assertEqual(status["phase"],"ready")
        self.assertFalse(status["revoked"])
        self.assertIsNone(status["historical_result_sha256"])
        self.assertEqual(set(status["commitment"]),{"profile","owner_id","context_sha256","hidden_labels_commitment"})
        self.assertNotEqual(bytes(status["commitment"]["hidden_labels_commitment"]).hex(),case["plan_sha256"])
        self.assertFalse((self.root/"inputs"/"labels.json").exists())
        self.assertFalse((self.root/"inputs"/"exposure.json").exists())
        return case

    def m12(self, begun):
        # Borsh Event variants are Reserve=0, Begin=1, Costs=2, Complete=3,
        # Delivery=4, Payment=5. Only read fresh private local SQLite, never write it.
        db=(self.root/"operation.sqlite").resolve()
        with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as connection:
            payloads=connection.execute("SELECT payload FROM task_operation_events_v2 ORDER BY sequence").fetchall()
        self.assertEqual([p[0][0] for p in payloads],[0,1] if begun else [])

    def attempts(self):
        return self.root/"target"/"process-owner"/"attempts"

    def assert_unchanged_fence(self, root_phase, attempt_count):
        if root_phase is None:
            self.assertIn("HEAD_TARGET_UNKNOWN_OPERATION",self.call("inspect",self.root,expected=None))
        else:
            history=self.call("inspect",self.root)
            self.assertEqual(history["phase"],root_phase)
        self.assertEqual(len(list(self.attempts().iterdir())), attempt_count)

    def finish(self,name):
        case=self.panel(name)
        received=self.call("panel-run",self.root,"finish")
        self.assertEqual(received["status"],"RETAINED_PANEL_UNQUALIFIED_OBSERVATION")
        self.assertTrue(received["m12_unsettled"])
        self.assertFalse(received["evaluation_source_permission"])
        self.assertFalse(received["independent_panel_administration"])
        obs=received["observation"]
        self.assertEqual(obs["outcome"],"declared_counts")
        for key in ("future","retention","future_success_count_delta","old_parent_successes_preserved"):
            self.assertEqual(obs["counts"][key],case["expected"][key])
        self.assertEqual(obs["process"]["requested_process_cpu_seconds"],1)
        self.assertGreater(obs["process"]["cpu_ns"],0)
        self.assertEqual(obs["target_checkpoint"]["sequence"],3)
        status=self.call("panel-status",self.root)
        self.assertEqual(status["phase"],"retired")
        self.assertFalse(status["revoked"])
        self.assertIsNotNone(status["historical_result_sha256"])
        self.m12(True)
        self.call("panel-run",self.root,"finish",expected=None)
        self.assert_unchanged_fence("complete",1)
        self.m12(True)

    def test_unsigned_finish(self): self.finish("unsigned-gain")
    def test_unique_tie_finish(self): self.finish("unique-tie")

    def test_known_future_refuses_before_custody(self):
        _,labels,exposure=self.prepare("known-future-input")
        self.assertIn("DENSE_EVAL_KNOWN_FUTURE_INPUT",
                      self.call("panel-prepare",self.root,labels,exposure,expected=None))
        self.assertFalse((self.root/"retained-panel").exists())
        self.assert_unchanged_fence(None,0)
        self.m12(False)

    def test_revoke_ready(self):
        self.panel("unsigned-gain")
        status=self.call("panel-revoke",self.root)
        self.assertTrue(status["revoked"]); self.assertEqual(status["phase"],"ready")
        self.call("panel-run",self.root,"finish",expected=None)
        self.assert_unchanged_fence(None,0)
        self.m12(False)

    def interrupted(self,phase,revoked=False):
        self.panel("unsigned-gain")
        mode=("revoke-" if revoked else "")+phase
        error=self.call("panel-run",self.root,mode,expected=None if revoked else 77)
        self.assertIn("actual second-connection revocation" if revoked else "actual process exit",error)
        status=self.call("panel-status",self.root)
        self.assertEqual(status["revoked"],revoked)
        self.assertEqual(status["phase"],"retired" if phase=="graded" else "reserved")
        self.assertEqual(status["historical_result_sha256"] is not None,phase=="graded")
        root_phase=(None if phase=="reserved" else
                    "running_unresolved" if phase=="running" or (phase=="computed" and not revoked)
                    else "complete")
        count=0 if phase in ("reserved","running") else 1
        self.assert_unchanged_fence(root_phase,count)
        self.m12(phase!="reserved")
        self.call("panel-run",self.root,"finish",expected=None)
        self.assert_unchanged_fence(root_phase,count)
        self.m12(phase!="reserved")

    def test_crash_reserved(self): self.interrupted("reserved")
    def test_crash_running(self): self.interrupted("running")
    def test_crash_computed(self): self.interrupted("computed")
    def test_crash_complete(self): self.interrupted("complete")
    def test_crash_graded(self): self.interrupted("graded")
    def test_revoke_reserved(self): self.interrupted("reserved",True)
    def test_revoke_running(self): self.interrupted("running",True)
    def test_revoke_computed(self): self.interrupted("computed",True)
    def test_revoke_complete(self): self.interrupted("complete",True)
    def test_revoke_graded(self): self.interrupted("graded",True)

    def test_concurrent_panel_once_only(self):
        case=self.panel("unique-gain")
        args=[str(BIN),"panel-run",str(self.root),"finish"]
        children=[subprocess.Popen(args,cwd=self.base,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(2)]
        outcomes=[]
        try:
            for child in children:
                out,err=child.communicate(timeout=30)
                outcomes.append((child.returncode,out,err))
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill();child.communicate()
        good=[value for value in outcomes if value[0]==0]
        bad=[value for value in outcomes if value[0]!=0]
        self.assertEqual(len(good),1,outcomes)
        self.assertEqual(len(bad),1,outcomes)
        self.assertEqual(bad[0][1],b"")
        value=json.loads(good[0][1]);self.assertTrue(value["m12_unsettled"])
        self.assertEqual(value["observation"]["counts"]["future"],case["expected"]["future"])
        self.assert_unchanged_fence("complete",1)
        self.m12(True)


if __name__ == "__main__":
    unittest.main()
