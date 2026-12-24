"""Actual current V4 21-path transition; preserved historical V3 controls separate."""
from pathlib import Path
import gzip,hashlib,json,shutil,sys,tempfile,subprocess,unittest
import pq_lifetime_current_v4 as current
import pq_lifetime_current_v3 as previous
import pq_lifetime_budget as legacy
ROOT=Path(__file__).resolve().parents[2]
STORE="trillionnium/crates/trnm-pon-node/src/store.rs"
FIXTURE="config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz"
class CurrentV4Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="pq-current-v4-")
        self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.mapping=json.loads((ROOT/current.DEFAULT_MAP).read_bytes())
        paths=set(self.mapping["current_source_files_sha256"])|{current.DEFAULT_MAP,previous.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,legacy.DEFAULT_MANIFEST,legacy.DEFAULT_SOURCE_LOCK}
        for path in paths:
            p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True)
            from pq_lifetime_v4_historical_fixture import historical_if_exact
            expected=self.mapping["current_source_files_sha256"].get(path)
            historical=historical_if_exact(ROOT,path,expected) if expected else None
            from pq_lifetime_v5_historical_fixture import historical_if_exact as v5_historical_if_exact
            if historical is None and expected:historical=v5_historical_if_exact(ROOT,path,expected)
            if historical is not None:p.write_bytes(historical)
            else:shutil.copyfile(ROOT/path,p)
    def refuses(self):
        with self.assertRaises(current.CurrentBudgetError):current.inspect(self.root)
    def test_actual_current_21_and_exact_reviewed_one_source_transition(self):
        result=current.inspect(self.root);self.assertEqual(result["schema"],current.SCHEMA);self.assertEqual(result["status"],"HOLD")
        self.assertIsNone(result["actual_lifetime_failure_bound"])
        self.assertTrue(all(result[k] is False for k in current.QUALIFICATION if k!="actual_lifetime_failure_bound"))
        row=result["current_source_correspondence"];self.assertEqual(len(row["source_files_sha256"]),21)
        self.assertEqual(row["reviewed_changed_paths"],[STORE]);self.assertEqual(row["map_sha256"],current.EXPECTED_MAP_SHA256)
        self.assertTrue(row["source_files_checked"]);self.assertFalse(row["source_revision_bound"])
        self.assertEqual(row["source_files_sha256"],self.mapping["current_source_files_sha256"])
    def test_previous_v3_refuses_actual_current_and_old_store_refused_by_v4(self):
        with self.assertRaises(previous.CurrentBudgetError):previous.inspect(self.root)
        old=gzip.decompress((ROOT/FIXTURE).read_bytes())
        prior=json.loads((self.root/previous.DEFAULT_MAP).read_bytes())
        self.assertEqual(hashlib.sha256(old).hexdigest(),prior["current_source_files_sha256"][STORE])
        (self.root/STORE).write_bytes(old)
        self.assertEqual(previous.inspect(self.root)["status"],"HOLD")
        self.refuses()
    def test_older_and_previous_maps_and_current_map_missing_or_changed_refuse(self):
        for n in (previous.predecessor.DEFAULT_MAP,previous.DEFAULT_MAP,current.DEFAULT_MAP):
            with self.subTest(n=n):
                p=self.root/n;b=p.read_bytes();p.unlink();self.refuses();p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
    def test_prior_map_cannot_replace_current_map(self):
        (self.root/current.DEFAULT_MAP).write_bytes((self.root/previous.DEFAULT_MAP).read_bytes());self.refuses()
    def test_wrong_nontransition_source_and_symlink_refuse(self):
        n=next(x for x in current.EXPECTED_PATHS if x!=STORE);p=self.root/n;b=p.read_bytes()
        p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
        alternate=p.with_suffix(".copy");p.rename(alternate);p.symlink_to(alternate);self.refuses()
    def test_current_report_recomputed_and_qualification_laundering_refused(self):
        result=current.inspect(self.root)
        current.verify_report(self.root,json.dumps(result).encode())
        result["whole_chain_pq_qualified"]=True
        with self.assertRaises(current.CurrentBudgetError):current.verify_report(self.root,json.dumps(result).encode())
    def test_current_cli_positive_hold_and_refusal(self):
        argv=[sys.executable,str(ROOT/"scripts/ci/pq_lifetime_current_v4.py"),"--root",str(self.root)]
        x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,0,x.stderr)
        self.assertEqual(json.loads(x.stdout)["status"],"HOLD")
        (self.root/STORE).unlink();x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertNotEqual(x.returncode,0)
if __name__=="__main__":unittest.main()
