#!/usr/bin/env python3
"""Exact W1 V4 dependency-lock/source controls, never security qualification."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import w1_lifetime_current_observation_v4 as current
import w1_lifetime_historical_store_fixture as historical_store
import w1_lifetime_current_observation_v5 as v5_historical

class CurrentV4LockTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history_context=v5_historical.historical_v4_root(ROOT)
        cls.historical_root=cls.history_context.__enter__()
        cls.addClassCleanup(cls.history_context.__exit__,None,None,None)
        cls.v3,cls.v2=current.prior_reader(cls.historical_root)
        cls.prior,cls.legacy,cls.contract,cls.sources,cls.pins,cls.transition=current.load(cls.historical_root)

    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        for relative in [current.PRIOR,current.TRANSITION,current.OLD,self.v3.PRIOR,self.v3.TRANSITION,self.v3.OLD,
                         self.v2.LEGACY,self.v2.CONTRACT,current.STORE_HELPER,historical_store.FIXTURE,historical_store.MANIFEST,*self.sources]:
            target=self.root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(self.historical_root/relative,target)

    def test_current_source_exact_all_twenty_prior_sources_and_hold(self):
        result=current.report(self.root)
        self.assertEqual(result["schema"],current.SCHEMA)
        self.assertEqual(result["status"],"CURRENT_SELECTED_SOURCE_OBSERVED_SECURITY_HOLD")
        self.assertEqual(len(self.sources),20)
        actual={row["path"]:row for row in result["selected_source_survey"]["sources"]}
        for path,raw in self.sources.items():
            self.assertEqual(actual[path]["sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(int(actual[path]["bytes"]),len(raw))
        self.assertEqual(actual[current.LOCK]["sha256"],current.CURRENT_ID["sha256"])
        self.assertEqual(result["previous_store_transition"],self.v2.STORE_SOURCE_TRANSITION)
        self.assertEqual(result["current_source_transition"],self.transition["store_transition"])
        self.assertEqual(actual[current.STORE]["sha256"],current.STORE_CURRENT_ID["sha256"])
        self.assertEqual(result["current_lock_transition"],self.transition)
        self.assertIs(result["current_lock_transition"]["prior_observation_is_current_acceptance"],False)
        self.assertEqual(result["lock_transition_contract"],{"path":current.TRANSITION,"sha256":current.TRANSITION_SHA})
        self.assertEqual(result["qualification"],current.QUALIFICATION)
        self.assertTrue(all(x is False or x is None for x in result["qualification"].values()))
        self.assertIsNone(result["lifetime_ledger"]["conditional_union"]["project_total_error_upper"])
        self.assertFalse(result["selected_source_survey"]["whole_repository_build_or_behavior_verified"])

    def test_original_v3_and_v2_refuse_physical_v4_and_exact_v3_still_observes(self):
        with self.assertRaises(ValueError):self.v3.load(self.root)
        with self.assertRaises(ValueError):self.v2.load(self.root)
        path=self.root/current.LOCK;path.write_bytes((self.root/current.OLD).read_bytes())
        (self.root/current.STORE).write_bytes(historical_store.read(self.root,self.v2.read_regular))
        old=self.v3.report(self.root);self.assertEqual(old["schema"],self.v3.SCHEMA)
        _,_,_,sources,pins,_=self.v3.load(self.root)
        self.assertEqual(pins[current.LOCK],current.OLD_ID["sha256"])
        self.assertEqual(set(sources),set(self.sources))
        for rel in sources:
            if rel not in (current.LOCK,current.STORE):self.assertEqual(sources[rel],self.sources[rel]);self.assertEqual(pins[rel],self.pins[rel])
        with self.assertRaisesRegex(ValueError,"current V4 lock identity differs"):current.report(self.root)
        path.write_bytes(self.sources[current.LOCK])
        with self.assertRaisesRegex(ValueError,"current V4 Store identity differs"):current.report(self.root)

    def test_unchanged_existing_ledger_and_hold(self):
        raw=self.legacy.template();report=current.report(self.root,raw)
        self.assertEqual(report["lifetime_ledger"],self.legacy.serializable(self.legacy.evaluate(raw)))
        self.assertEqual(report["counterexamples"],self.legacy.serializable(self.legacy.counterexamples()))
        raw["whole_chain_post_quantum_qualified"]=True
        with self.assertRaises(ValueError):current.report(self.root,raw)

    def test_exact_current_old_lock_and_all_prior_transition_mutations(self):
        for rel in (current.LOCK,current.OLD,self.v3.OLD,self.v3.TRANSITION,current.PRIOR,self.v3.PRIOR,current.STORE,current.STORE_HELPER,historical_store.FIXTURE,historical_store.MANIFEST):
            path=self.root/rel;original=path.read_bytes()
            for bad in (original+b"\n",bytes([original[0]^1])+original[1:]):
                path.write_bytes(bad)
                with self.subTest(rel=rel),self.assertRaises(ValueError):current.report(self.root)
                path.write_bytes(original)
        for rel in (current.LOCK,current.OLD,current.STORE,historical_store.FIXTURE):
            path=self.root/rel;raw=path.read_bytes();path.unlink();path.symlink_to(ROOT/rel)
            with self.assertRaises(OSError):current.report(self.root)
            path.unlink();path.write_bytes(raw)

    def test_new_map_mutation_and_pin_laundering_refused(self):
        path=self.root/current.TRANSITION;raw=path.read_bytes();path.write_bytes(raw+b"\n")
        with self.assertRaisesRegex(ValueError,"unreviewed V4 lock transition"):current.report(self.root)
        path.write_bytes(raw)
        lock=self.root/current.LOCK;lock.write_bytes(lock.read_bytes()+b"\n")
        fake=json.loads(raw);fake["current"].update(current.identity(lock.read_bytes()))
        path.write_text(json.dumps(fake,sort_keys=True,indent=2)+"\n")
        with self.assertRaisesRegex(ValueError,"unreviewed V4 lock transition"):current.report(self.root)

    def test_other_prior_source_mutations_refused(self):
        for rel in (self.v2.CONTRACT,self.v2.LEGACY,self.v2.CHANGED[0]):
            path=self.root/rel;raw=path.read_bytes();path.write_bytes(raw+b"\n")
            with self.subTest(rel=rel),self.assertRaises(ValueError):current.report(self.root)
            path.write_bytes(raw)

    def test_cli_does_not_emit_success_for_historical_or_new_lock_mutation(self):
        command=[sys.executable,str(ROOT/"scripts/w1_lifetime_current_observation_v4.py"),"--root",str(self.root)]
        ok=subprocess.run(command,capture_output=True,text=True,timeout=30)
        self.assertEqual(ok.returncode,0,ok.stderr);self.assertEqual(json.loads(ok.stdout)["schema"],current.SCHEMA)
        for data in ((self.root/current.OLD).read_bytes(),(self.root/current.LOCK).read_bytes()+b"\n"):
            (self.root/current.LOCK).write_bytes(data)
            failed=subprocess.run(command,capture_output=True,text=True,timeout=30)
            self.assertEqual(failed.returncode,2,failed.stderr);self.assertEqual(failed.stdout,"")
            self.assertEqual(json.loads(failed.stderr)["qualification"],current.QUALIFICATION)

if __name__=="__main__":unittest.main()
