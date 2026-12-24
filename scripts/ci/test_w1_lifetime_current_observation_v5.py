#!/usr/bin/env python3
"""Current V5 W1 exact two owner-source edits and retained lock/historical V4."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import w1_lifetime_current_observation_v5 as current
import w1_lifetime_current_observation_v6 as successor
import w1_lifetime_historical_store_fixture as older_store
class CurrentV5SourceTransitionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  historical=successor.historical_v5_root(ROOT);cls.historical_root=historical.__enter__();cls.addClassCleanup(historical.__exit__,None,None,None)
  cls.v4,cls.v3,cls.v2=current.prior_reader(cls.historical_root)
  cls.prior,cls.legacy,cls.contract,cls.sources,cls.pins,cls.doc=current.load(cls.historical_root)
 def setUp(self):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
  for n in {current.PRIOR,current.TRANSITION,current.OLD,current.STORE_FIXTURE,current.STORE_MANIFEST,current.CRYPTO_OLD_FIXTURE,self.v4.PRIOR,self.v4.TRANSITION,self.v4.OLD,self.v4.STORE_HELPER,self.v3.PRIOR,self.v3.TRANSITION,self.v3.OLD,self.v2.LEGACY,self.v2.CONTRACT,older_store.FIXTURE,older_store.MANIFEST,*self.sources}:
   q=self.root/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(self.historical_root/n,q)
 def test_actual_current_all20_and_retained_unqualified_authority(self):
  j=current.report(self.root)
  self.assertEqual(j["schema"],current.SCHEMA);self.assertEqual(j["status"],"CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD")
  rows={x['path']:x for x in j["selected_source_survey"]["sources"]};self.assertEqual(set(rows),set(self.sources));self.assertEqual(len(rows),20)
  for n,b in self.sources.items():self.assertEqual(rows[n]["sha256"],hashlib.sha256(b).hexdigest());self.assertEqual(int(rows[n]["bytes"]),len(b))
  self.assertEqual(j["current_lock_transition"],self.doc);self.assertEqual(j["qualification"],current.QUALIFICATION)
  self.assertEqual(j["current_source_transition"],self.doc["store_transition"]);self.assertEqual(j["current_crypto_cargo_transition"],self.doc["crypto_cargo_transition"])
  self.assertEqual(self.doc["exact_byte_edits"],[]);self.assertIsNone(self.doc["exact_package_version_transition"]);self.assertEqual(current.OLD_ID,current.CURRENT_ID)
  self.assertTrue(all(x is False or x is None for x in j["qualification"].values()));self.assertIsNone(j["lifetime_ledger"]["conditional_union"]["project_total_error_upper"])
 def test_prior_V4_refuses_live_and_exact_old_fixture_remains_historical_only(self):
  with self.assertRaises(ValueError):self.v4.load(self.root)
  with current.historical_v4_root(self.root) as old:
   result=self.v4.report(old);self.assertEqual(result["schema"],self.v4.SCHEMA);self.assertEqual(result["status"],"CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD")
  (self.root/current.STORE).write_bytes(current.historical_store(self.root,self.v2.read_regular))
  with self.assertRaises(ValueError):current.report(self.root)
 def test_actual_current_source_and_historical_fixture_mutations_refuse(self):
  for n in (current.LOCK,current.STORE,current.CRYPTO_CARGO,current.OLD,current.STORE_FIXTURE,current.STORE_MANIFEST,current.CRYPTO_OLD_FIXTURE,current.PRIOR,self.v4.TRANSITION,self.v3.TRANSITION):
   p=self.root/n;b=p.read_bytes();p.write_bytes(b+b"\n")
   with self.subTest(path=n),self.assertRaises(ValueError):current.report(self.root)
   p.write_bytes(b)
 def test_symlink_current_and_historical_fixture_refuse(self):
  for n in (current.LOCK,current.STORE,current.CRYPTO_CARGO,current.OLD,current.STORE_FIXTURE,current.CRYPTO_OLD_FIXTURE):
   p=self.root/n;b=p.read_bytes();p.unlink();p.symlink_to(ROOT/n)
   with self.assertRaises((ValueError,OSError)):current.report(self.root)
   p.unlink();p.write_bytes(b)
 def test_source_transition_map_tamper_and_qualification_refuse(self):
  p=self.root/current.TRANSITION;b=p.read_bytes();doc=json.loads(b);doc["crypto_cargo_transition"]["prior_observation_is_current_acceptance"]=True;p.write_text(json.dumps(doc))
  with self.assertRaises(ValueError):current.report(self.root)
  p.write_bytes(b);raw=self.legacy.template();raw["whole_chain_post_quantum_qualified"]=True
  with self.assertRaises(ValueError):current.report(self.root,raw)
 def test_other_selected_source_and_old_immutable_reader_mutations_refuse(self):
  for n in (self.v2.CONTRACT,self.v2.LEGACY,next(x for x in self.sources if x not in (current.LOCK,current.STORE,current.CRYPTO_CARGO))):
   p=self.root/n;b=p.read_bytes();p.write_bytes(b+b"\n")
   with self.assertRaises(ValueError):current.report(self.root)
   p.write_bytes(b)
 def test_original_unknown_ledger_unchanged_and_cli_current_only(self):
  raw=self.legacy.template();j=current.report(self.root,raw)
  self.assertEqual(j["lifetime_ledger"],self.legacy.serializable(self.legacy.evaluate(raw)));self.assertEqual(j["counterexamples"],self.legacy.serializable(self.legacy.counterexamples()))
  cmd=[sys.executable,str(ROOT/"scripts/w1_lifetime_current_observation_v5.py"),"--root",str(self.root)]
  ok=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(ok.returncode,0,ok.stderr);self.assertEqual(json.loads(ok.stdout)["schema"],current.SCHEMA)
  (self.root/current.CRYPTO_CARGO).write_bytes((self.root/current.CRYPTO_OLD_FIXTURE).read_bytes())
  no=subprocess.run(cmd,capture_output=True,timeout=30);self.assertEqual(no.returncode,2);self.assertEqual(no.stdout,b"")
if __name__=="__main__":unittest.main()
