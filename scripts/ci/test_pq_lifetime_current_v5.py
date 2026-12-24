"""Actual current V5 event source transition; old V4 current bytes historical only."""
from pathlib import Path
import hashlib,json,shutil,sys,tempfile,subprocess,unittest
import pq_lifetime_current_v5 as current
import pq_lifetime_current_v4 as previous
import pq_lifetime_budget as legacy
from pq_lifetime_v4_historical_fixture import historical_if_exact
ROOT=Path(__file__).resolve().parents[2]
CHANGED=('trillionnium/crates/trnm-data-availability/src/cell/pq.rs',)
class CurrentV5Tests(unittest.TestCase):
 def setUp(self):
    temp=tempfile.TemporaryDirectory(prefix="pq-event-current-v5-");self.addCleanup(temp.cleanup);self.root=Path(temp.name)
    self.mapping=json.loads((ROOT/current.DEFAULT_MAP).read_bytes())
    paths=set(self.mapping["current_source_files_sha256"])|{current.DEFAULT_MAP,previous.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,previous.predecessor.predecessor.DEFAULT_MAP,legacy.DEFAULT_MANIFEST,legacy.DEFAULT_SOURCE_LOCK}
    for n in paths:
        p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True)
        from pq_lifetime_v5_historical_fixture import historical_if_exact as v5_historical_if_exact
        expected=self.mapping["current_source_files_sha256"].get(n)
        b=v5_historical_if_exact(ROOT,n,expected) if expected else None
        if b is None:shutil.copyfile(ROOT/n,p)
        else:p.write_bytes(b)
 def refuses(self):
    with self.assertRaises(current.CurrentBudgetError):current.inspect(self.root)
 def test_current_exact_21_and_reviewed_owner_source_transition(self):
    result=current.inspect(self.root);self.assertEqual(result["schema"],current.SCHEMA);self.assertEqual(result["status"],"HOLD")
    self.assertIsNone(result["actual_lifetime_failure_bound"])
    self.assertTrue(all(result[k] is False for k in current.QUALIFICATION if k!="actual_lifetime_failure_bound"))
    row=result["current_source_correspondence"]
    self.assertEqual(len(row["source_files_sha256"]),21)
    self.assertEqual(row["reviewed_changed_paths"],sorted(CHANGED));self.assertEqual(row["source_files_sha256"],self.mapping["current_source_files_sha256"])
    self.assertTrue(row["source_files_checked"]);self.assertFalse(row["source_revision_bound"])
 def test_current_prior_V4_refuses_live_and_exact_old_historical_only(self):
    with self.assertRaises(previous.CurrentBudgetError):previous.inspect(self.root)
    prior=json.loads((self.root/previous.DEFAULT_MAP).read_bytes())
    for n in CHANGED:
        b=historical_if_exact(ROOT,n,prior["current_source_files_sha256"][n]);self.assertIsNotNone(b)
        (self.root/n).write_bytes(b);self.refuses()
    self.assertEqual(previous.inspect(self.root)["status"],"HOLD");self.refuses()
 def test_all_prior_and_current_maps_missing_or_changed_refuse(self):
    for n in (previous.predecessor.predecessor.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,previous.DEFAULT_MAP,current.DEFAULT_MAP):
        p=self.root/n;b=p.read_bytes();p.unlink();self.refuses();p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
 def test_current_map_old_replacement_refuses(self):
    p=self.root/current.DEFAULT_MAP;p.write_bytes((self.root/previous.DEFAULT_MAP).read_bytes());self.refuses()
 def test_unreviewed_source_change_and_symlink_refuse(self):
    n=next(n for n in self.mapping["current_source_files_sha256"] if n not in CHANGED);p=self.root/n;b=p.read_bytes()
    p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
    q=p.with_suffix(".copy");p.rename(q);p.symlink_to(q);self.refuses()
 def test_current_report_claim_cannot_be_promoted(self):
    report=current.inspect(self.root);current.verify_report(self.root,json.dumps(report).encode())
    report["whole_chain_pq_qualified"]=True
    with self.assertRaises(current.CurrentBudgetError):current.verify_report(self.root,json.dumps(report).encode())
 def test_current_cli_hold_and_changed_source_refusal(self):
    argv=[sys.executable,str(ROOT/"scripts/ci/pq_lifetime_current_v5.py"),"--root",str(self.root)]
    x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,0,x.stderr);self.assertEqual(json.loads(x.stdout)["status"],"HOLD")
    (self.root/next(iter(CHANGED))).unlink();x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertNotEqual(x.returncode,0)
if __name__=="__main__":unittest.main()
