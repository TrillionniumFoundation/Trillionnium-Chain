"""Actual current root V6 lock+Node manifest transition, no new authority."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
import pq_root_dependency_register_current_v6 as current
import pq_root_dependency_register_current_v7 as successor
import pq_root_dependency_register_current_v5 as previous
import pq_root_dependency_register as frozen
ROOT=Path(__file__).resolve().parents[2]
LOCK="trillionnium/Cargo.lock"
NODE="trillionnium/crates/trnm-pon-node/Cargo.toml"
OLD_FIX={'trillionnium/Cargo.lock': 'tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/Cargo.toml', 'trillionnium/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/workspace-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-lib.rs'}
class CurrentRootV6Tests(unittest.TestCase):
 def setUp(self):
    tmp=tempfile.TemporaryDirectory(prefix="pq-root-current-v6-")
    self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
    historical=successor.historical_v6_root(ROOT);historical_root=historical.__enter__();self.addCleanup(historical.__exit__,None,None,None)
    self.mapping=json.loads((historical_root/current.DEFAULT_MAP).read_bytes())
    paths=set(self.mapping["current_source_files_sha256"])|{current.DEFAULT_MAP,previous.DEFAULT_MAP,previous.predecessor.DEFAULT_MAP,frozen.DEFAULT_MANIFEST}
    for n in paths:
        p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(historical_root/n,p)
 def refuses(self):
    with self.assertRaises(frozen.RegisterError):current.inspect(self.root)
 def test_current_46_exact_five_reviewed_owner_graph_transition(self):
    result=current.inspect(self.root)
    self.assertEqual(result["schema"],current.SCHEMA);self.assertEqual(result["status"],"HOLD")
    self.assertEqual(result["source_files_sha256"],self.mapping["current_source_files_sha256"])
    self.assertEqual(len(result["source_files_sha256"]),46)
    self.assertEqual(result["current_source_correspondence"]["reviewed_changed_paths"],sorted(OLD_FIX))
    self.assertEqual(result["declared_source_snapshot_sha256"],frozen.REVIEWED_SOURCE_SNAPSHOT_SHA256)
    self.assertIsNone(result["actual_lifetime_failure_bound"]);self.assertFalse(result["source_revision_bound"])
    self.assertTrue(all(result[k] is False for k in current.QUALIFICATION if k!="actual_lifetime_failure_bound"))
 def test_prior_exact_lock_and_manifest_are_historical_only(self):
    with self.assertRaises(frozen.RegisterError):previous.inspect(self.root)
    old=json.loads((self.root/previous.DEFAULT_MAP).read_bytes())
    for n in OLD_FIX:
        raw=(ROOT/OLD_FIX[n]).read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),old["current_source_files_sha256"][n])
        (self.root/n).write_bytes(raw);self.refuses()
    self.assertEqual(previous.inspect(self.root)["status"],"HOLD");self.refuses()
 def test_all_prior_frozen_and_current_metadata_missing_or_changed_refuse(self):
    for n in (previous.predecessor.DEFAULT_MAP,previous.DEFAULT_MAP,current.DEFAULT_MAP,frozen.DEFAULT_MANIFEST):
        p=self.root/n;b=p.read_bytes();p.unlink();self.refuses();p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
 def test_historical_map_cannot_replace_current(self):
    (self.root/current.DEFAULT_MAP).write_bytes((self.root/previous.DEFAULT_MAP).read_bytes());self.refuses()
 def test_unreviewed_owner_mutation_refuses(self):
    path=next(n for n in self.mapping["current_source_files_sha256"] if n not in OLD_FIX)
    p=self.root/path;p.write_bytes(p.read_bytes()+b"\n");self.refuses()
 def test_current_actual_cli_hold_and_refusal(self):
    argv=[sys.executable,str(ROOT/"scripts/ci/pq_root_dependency_register_current_v6.py"),"--root",str(self.root)]
    x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,0,x.stderr)
    self.assertEqual(json.loads(x.stdout)["status"],"HOLD")
    (self.root/NODE).unlink();x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,2)
if __name__=="__main__":unittest.main()
