"""Pure contracts for the ordinary profile selector and qualification boundary."""
from __future__ import annotations
import hashlib,json,tempfile,unittest
from pathlib import Path
from hia.platform.worker_profiles_current_v1 import qualification_common as q
class CurrentProfiles(unittest.TestCase):
 def test_exact_public_profile_matrix(self):
  expected={
   "default":[],
   "feature-unselected":["worker-decisions-candidate","worker-task-lock-candidate","worker-task-state-candidate"],
   "task-lock":["worker-task-lock-candidate"],
   "ack":["worker-task-state-candidate"],"log-and-ack":["worker-task-state-candidate"],
   "ingress":["worker-task-state-candidate"],
   "four-combined":["worker-task-lock-candidate","worker-task-state-candidate"],
   "decisions":["worker-decisions-candidate"],
   "all-current":["worker-decisions-candidate","worker-task-lock-candidate","worker-task-state-candidate"]}
  self.assertEqual(list(q.MODES),list(expected))
  for mode,features in expected.items():self.assertEqual(q.features(mode),features)
 def test_log_requires_same_ack_in_every_declared_positive_mode(self):
  for names in q.MODES.values():
   if "log_append" in names:self.assertIn("ack_append",names)
 def test_unrelated_profile_environment_is_removed(self):
  original={"PATH":"/safe","CARGO_HOME":"/cache","TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE":"selfhost",
   "TRNM_WORKER_TASK_STATE_PROFILE":"selfhost","TRNM_WORKER_PAYLOAD_DIGEST_PROFILE":"selfhost",
   "TRNM_NODE_INIT_IO_PROFILE":"selfhost","TRNM_WORKER_LOG_APPEND_PROFILE":"unknown"}
  for mode,names in q.MODES.items():
   selected=q.selected_environment(original,mode,Path("/owned")/mode)
   self.assertEqual({k:v for k,v in selected.items() if k.startswith("TRNM_") and k.endswith("_PROFILE")},
                    {q.SELECTORS[name][0]:"selfhost" for name in names})
   self.assertEqual(selected["CARGO_HOME"],"/cache")
   self.assertEqual(selected["CARGO_TARGET_DIR"],str(Path("/owned")/mode))
   self.assertEqual(selected["CARGO_NET_OFFLINE"],"true")
  self.assertEqual(original["TRNM_WORKER_LOG_APPEND_PROFILE"],"unknown")
 def test_unknown_profile_is_not_interpreted_as_default(self):
  for function,args in ((q.features,("bogus",)),(q.selected_environment,({},"bogus",Path("/owned"))),
                        (q.expected_roster,("bogus","trnm-worker-agent",[]))):
   with self.assertRaises(ValueError):function(*args)
 def test_complete_parent_roster_and_only_declared_native_additions(self):
  base=sorted({"original::fixture",*q.log.ADDED_TESTS})
  for mode,names in q.MODES.items():
   expected=set(base)
   for name,values in (("task_lock",q.retained.ADDED_TESTS),("ack_append",q.ack.ADDED_TESTS),
                       ("ingress_flush_update",q.ingress.ADDED_TESTS),("decisions",q.decisions.ADDED_TESTS)):
    if name in names:expected.update(values)
   self.assertEqual(q.expected_roster(mode,"trnm-worker-agent",base),sorted(expected))
   self.assertEqual(q.expected_roster(mode,"flush_bounded_runtime",["original"]),["original"])
 def test_original_log_observations_cannot_disappear_from_roster(self):
  with self.assertRaises(ValueError):q.expected_roster("default","trnm-worker-agent",["original"])
 def test_native_only_test_leak_into_baseline_is_refused(self):
  base=sorted({*q.log.ADDED_TESTS,*q.retained.ADDED_TESTS})
  with self.assertRaises(ValueError):q.expected_roster("default","trnm-worker-agent",base)
 def report(self):
  return {"status":"PASS","source_unchanged":True,"native_artifacts_unchanged":True,"clock_inputs_unchanged":True,
   "modes":{"default":{"suites":{name:{"roster":[name+"::original"],
     "execution":{"status":"PASS","complete_roster_executed":True}} for name in q.SUITES}}}}
 def read_fixture(self,report,digest=None):
  with tempfile.TemporaryDirectory(prefix="current-profiles-pure-") as directory:
   path=Path(directory)/"report.json";raw=(json.dumps(report)+"\n").encode();path.write_bytes(raw)
   return q.baseline_report(path,hashlib.sha256(raw).hexdigest() if digest is None else digest)
 def test_report_requires_exact_identity(self):
  with self.assertRaises(ValueError):self.read_fixture(self.report(),"0"*64)
 def test_report_preserves_failures_and_incomplete_execution(self):
  for field in ("status","source_unchanged","native_artifacts_unchanged","clock_inputs_unchanged"):
   report=self.report();report[field]="FAIL" if field=="status" else False
   with self.assertRaises(ValueError):self.read_fixture(report)
  report=self.report();report["modes"]["default"]["suites"]["trnm-worker-agent"]["execution"]["complete_roster_executed"]=False
  with self.assertRaises(ValueError):self.read_fixture(report)
 def test_report_refuses_duplicate_or_missing_suite(self):
  report=self.report();row=report["modes"]["default"]["suites"]["trnm-worker-agent"];row["roster"]*=2
  with self.assertRaises(ValueError):self.read_fixture(report)
  report=self.report();del report["modes"]["default"]["suites"]["private_submit_stdio"]
  with self.assertRaises(ValueError):self.read_fixture(report)
 def ar(self,entries):
  data=bytearray(b"!<arch>\n")
  for name,raw in entries:
   header=f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(raw):<10}\x60\n".encode("ascii")
   self.assertEqual(len(header),60);data.extend(header+raw+(b"\n" if len(raw)&1 else b""))
  return bytes(data)
 def test_archive_accepts_exact_member_bytes_and_gnu_long_names(self):
  raw=self.ar([("first.o/",b"\x00body"),("second.o/",b"other")])
  self.assertEqual(q.archive_members(raw),{"first.o":b"\x00body","second.o":b"other"})
  raw=self.ar([("//",b"long-native-member.o/\n"),("/0",b"body")])
  self.assertEqual(q.archive_members(raw),{"long-native-member.o":b"body"})
 def test_archive_refuses_duplicate_unsafe_and_truncated_members(self):
  for raw in (self.ar([("one.o/",b"a"),("one.o/",b"b")]),
              self.ar([("../one.o/",b"a")]),self.ar([("one.o/",b"abc")])[:-1],b"not-an-archive"):
   with self.assertRaises((ValueError,AssertionError)):q.archive_members(raw)
 def test_actual_four_adapter_bodies_restore_the_unchanged_originals(self):
  for profile in q.common.PROFILES:
   current=q.ROOT/q.common.BOUNDARY_REL/(profile+"_current_build.rs")
   original=q.retained.BOUNDARY/(profile+"_build.rs")
   self.assertEqual(q.restore_adapter(current.read_bytes(),profile),original.read_bytes())
 def test_namespace_corruption_is_refused_before_inverse(self):
  profile="task_lock"
  raw=(q.ROOT/q.common.BOUNDARY_REL/(profile+"_current_build.rs")).read_bytes()
  with self.assertRaises(ValueError):q.restore_adapter(raw.replace(b"trnm.worker-four-profiles-current.v1",b"wrong.namespace"),profile)
if __name__=="__main__":unittest.main()
