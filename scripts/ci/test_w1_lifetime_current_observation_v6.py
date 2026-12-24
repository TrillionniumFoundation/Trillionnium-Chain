#!/usr/bin/env python3
"""Current V6 exact sole security lock transition and retained historical V5."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/"scripts"))
import w1_lifetime_current_observation_v6 as current
class CurrentV6SourceTransitionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.v5,cls.v4,cls.v3,cls.v2=current.prior_reader(ROOT)
  cls.prior,cls.legacy,cls.contract,cls.sources,cls.pins,cls.doc=current.load(ROOT)
 def setUp(self):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
  v5,v4,v3,v2=self.v5,self.v4,self.v3,self.v2
  paths={current.PRIOR,current.TRANSITION,current.OLD,v5.PRIOR,v5.TRANSITION,v5.OLD,v5.STORE_FIXTURE,v5.STORE_MANIFEST,v5.CRYPTO_OLD_FIXTURE,v4.PRIOR,v4.TRANSITION,v4.OLD,v4.STORE_HELPER,v3.PRIOR,v3.TRANSITION,v3.OLD,v2.LEGACY,v2.CONTRACT,"config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz","config/pon/pq128-v3-historical-event-source-fixture/manifest.json",*self.sources}
  for n in paths:
   p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/n,p)
 def test_actual_current_all20_and_unqualified(self):
  j=current.report(self.root);self.assertEqual(j["schema"],current.SCHEMA);self.assertEqual(j["status"],"CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD")
  rows={x["path"]:x for x in j["selected_source_survey"]["sources"]};self.assertEqual(set(rows),set(self.sources));self.assertEqual(len(rows),20)
  for n,b in self.sources.items():self.assertEqual(rows[n]["sha256"],hashlib.sha256(b).hexdigest());self.assertEqual(int(rows[n]["bytes"]),len(b))
  self.assertEqual(j["qualification"],current.QUALIFICATION);self.assertIsNone(j["lifetime_ledger"]["conditional_union"]["project_total_error_upper"])
 def test_prior_V5_refuses_current_lock_and_exact_historical_view_retained(self):
  with self.assertRaises(ValueError):self.v5.report(self.root)
  with current.historical_v5_root(self.root) as old:
   j=self.v5.report(old);self.assertEqual(j["schema"],self.v5.SCHEMA);self.assertEqual(j["status"],"CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD")
 def test_exact_current_security_package_lock_transition(self):
  self.assertEqual(self.doc["exact_package_version_transition"]["package"],"serde_json");self.assertEqual(self.doc["exact_package_version_transition"]["previous"]["version"],"1.0.149");self.assertEqual(self.doc["exact_package_version_transition"]["current"]["version"],"1.0.157");self.assertEqual(len(self.doc["exact_byte_edits"]),1);self.assertNotEqual(current.OLD_ID,current.CURRENT_ID)
  self.assertIs(self.doc["prior_observation_is_current_acceptance"],False)
 def test_changed_source_and_historical_fixture_refuse(self):
  for n in (current.LOCK,current.OLD,current.TRANSITION,current.PRIOR,self.v5.TRANSITION,self.v5.STORE_FIXTURE,self.v5.CRYPTO_OLD_FIXTURE,next(x for x in self.sources if x!=current.LOCK)):
   p=self.root/n;b=p.read_bytes();p.write_bytes(b+b"\n")
   with self.subTest(path=n),self.assertRaises(ValueError):current.report(self.root)
   p.write_bytes(b)
 def test_symlink_source_and_historical_fixture_refuse(self):
  for n in (current.LOCK,current.OLD,self.v5.STORE_FIXTURE,self.v5.CRYPTO_OLD_FIXTURE):
   p=self.root/n;b=p.read_bytes();p.unlink();p.symlink_to(ROOT/n)
   with self.assertRaises((OSError,ValueError)):current.report(self.root)
   p.unlink();p.write_bytes(b)
 def test_original_unknown_ledger_and_false_authority_unchanged(self):
  raw=self.legacy.template();j=current.report(self.root,raw);self.assertEqual(j["lifetime_ledger"],self.legacy.serializable(self.legacy.evaluate(raw)));self.assertEqual(j["counterexamples"],self.legacy.serializable(self.legacy.counterexamples()))
  raw["whole_chain_post_quantum_qualified"]=True
  with self.assertRaises(ValueError):current.report(self.root,raw)
 def test_exact_current_cli_and_old_lock_refusal(self):
  cmd=[sys.executable,str(ROOT/"scripts/w1_lifetime_current_observation_v6.py"),"--root",str(self.root)]
  p=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)["schema"],current.SCHEMA)
  (self.root/current.LOCK).write_bytes((self.root/current.OLD).read_bytes());p=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(p.returncode,2);self.assertEqual(p.stdout,b"")
if __name__=="__main__":unittest.main()
