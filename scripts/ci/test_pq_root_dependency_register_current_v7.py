"""Current V7 exact sole source lock transition and historical V6 lock refusal."""
from pathlib import Path
import json,shutil,subprocess,sys,tempfile,unittest
import pq_root_dependency_register_current_v7 as current
import pq_root_dependency_register_current_v6 as previous
import pq_root_dependency_register as frozen
ROOT=Path(__file__).resolve().parents[2]
class CurrentRootV7Tests(unittest.TestCase):
 def setUp(self):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
  self.mapping=json.loads((ROOT/current.DEFAULT_MAP).read_bytes())
  paths=set(self.mapping["current_source_files_sha256"])|{current.DEFAULT_MAP,previous.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,previous.predecessor.predecessor.DEFAULT_MAP,frozen.DEFAULT_MANIFEST,current.OLD_LOCK_FIXTURE}
  for n in paths:
   p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/n,p)
 def refuses(self):
  with self.assertRaises(frozen.RegisterError):current.inspect(self.root)
 def test_exact_current46_single_lock_transition(self):
  j=current.inspect(self.root);self.assertEqual(j["schema"],current.SCHEMA);self.assertEqual(j["status"],"HOLD");self.assertEqual(j["source_files_sha256"],self.mapping["current_source_files_sha256"]);self.assertEqual(len(j["source_files_sha256"]),46);self.assertEqual(j["current_source_correspondence"]["reviewed_changed_paths"],[current.LOCK]);self.assertIsNone(j["actual_lifetime_failure_bound"]);self.assertFalse(j["source_revision_bound"])
 def test_historical_V6_refuses_current_and_exact_projected_old_lock_remains(self):
  with self.assertRaises(frozen.RegisterError):previous.inspect(self.root)
  with current.historical_v6_root(self.root) as old:self.assertEqual(previous.inspect(old)["status"],"HOLD")
  (self.root/current.LOCK).write_bytes((self.root/current.OLD_LOCK_FIXTURE).read_bytes());self.refuses()
 def test_prior_maps_and_exact_current_source_mutations_refuse(self):
  for n in (current.DEFAULT_MAP,previous.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,previous.predecessor.predecessor.DEFAULT_MAP,current.OLD_LOCK_FIXTURE,current.LOCK):
   p=self.root/n;b=p.read_bytes();p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
 def test_missing_source_and_symlink_refuse(self):
  n=next(x for x in self.mapping["current_source_files_sha256"] if x!=current.LOCK);p=self.root/n;b=p.read_bytes();p.unlink();self.refuses();p.symlink_to(ROOT/n);self.refuses();p.unlink();p.write_bytes(b)
 def test_prior_map_cannot_replace_current(self):
  (self.root/current.DEFAULT_MAP).write_bytes((self.root/previous.DEFAULT_MAP).read_bytes());self.refuses()
 def test_current_qualification_false_null(self):
  j=current.inspect(self.root);self.assertTrue(all(j[k] is False or j[k] is None for k in current.QUALIFICATION));self.assertEqual(j["declared_source_snapshot_sha256"],frozen.REVIEWED_SOURCE_SNAPSHOT_SHA256)
 def test_current_cli_exact_source_and_refusal(self):
  cmd=[sys.executable,str(ROOT/"scripts/ci/pq_root_dependency_register_current_v7.py"),"--root",str(self.root)];p=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)["status"],"HOLD");(self.root/current.LOCK).unlink();p=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(p.returncode,2)
if __name__=="__main__":unittest.main()
