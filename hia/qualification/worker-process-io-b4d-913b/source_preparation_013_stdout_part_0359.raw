"""Actual current root V5 two-owner-source transition no new security authority."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
import pq_root_dependency_register_current_v5 as current
import pq_root_dependency_register_current_v4 as previous
import pq_root_dependency_register as frozen
ROOT=Path(__file__).resolve().parents[2]
NODE="trillionnium/crates/trnm-pon-node/Cargo.toml"
LIB="trillionnium/crates/trnm-pon-node/src/lib.rs"
FIXTURE="tests/fixtures/pq-root-register-current-v4-37a69c7"
class CurrentRootV5Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="pq-root-current-v5-")
        self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.mapping=json.loads((ROOT/current.DEFAULT_MAP).read_bytes())
        paths=set(self.mapping["current_source_files_sha256"])|{current.DEFAULT_MAP,previous.DEFAULT_MAP,frozen.DEFAULT_MANIFEST}
        for n in paths:
            p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True)
            old_fixtures={
              "trillionnium/Cargo.lock":"tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock",
              "trillionnium/crates/trnm-pon-node/Cargo.toml":"tests/fixtures/pq-root-register-current-v5-a85ac/Cargo.toml",**{'trillionnium/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/workspace-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-lib.rs'}}
            source=ROOT/old_fixtures[n] if n in old_fixtures else ROOT/n
            if n in old_fixtures:
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),self.mapping["current_source_files_sha256"][n])
            shutil.copyfile(source,p)
    def refuses(self):
        with self.assertRaises(frozen.RegisterError):current.inspect(self.root)
    def test_current_46_exact_two_owner_transition(self):
        result=current.inspect(self.root)
        self.assertEqual(result["schema"],current.SCHEMA);self.assertEqual(result["status"],"HOLD")
        self.assertEqual(result["source_files_sha256"],self.mapping["current_source_files_sha256"])
        self.assertEqual(len(result["source_files_sha256"]),46)
        self.assertEqual(result["current_source_correspondence"]["reviewed_changed_paths"],[NODE,LIB])
        self.assertEqual(result["declared_source_snapshot_sha256"],frozen.REVIEWED_SOURCE_SNAPSHOT_SHA256)
        self.assertIsNone(result["actual_lifetime_failure_bound"]);self.assertFalse(result["source_revision_bound"])
        self.assertTrue(all(result[k] is False for k in current.QUALIFICATION if k!="actual_lifetime_failure_bound"))
    def test_prior_current_exact_manifest_is_historical_only(self):
        with self.assertRaises(frozen.RegisterError):previous.inspect(self.root)
        old=json.loads((self.root/previous.DEFAULT_MAP).read_bytes())
        for n in (NODE,LIB):
            raw=(ROOT/FIXTURE/Path(n).name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),old["current_source_files_sha256"][n])
            (self.root/n).write_bytes(raw);self.refuses()
        self.assertEqual(previous.inspect(self.root)["status"],"HOLD");self.refuses()
    def test_prior_and_frozen_and_current_metadata_missing_changed(self):
        for n in (previous.DEFAULT_MAP,current.DEFAULT_MAP,frozen.DEFAULT_MANIFEST):
            p=self.root/n;b=p.read_bytes();p.unlink();self.refuses();p.write_bytes(b+b"\n");self.refuses();p.write_bytes(b)
    def test_historical_map_cannot_replace_current(self):
        (self.root/current.DEFAULT_MAP).write_bytes((self.root/previous.DEFAULT_MAP).read_bytes());self.refuses()
    def test_unreviewed_owner_mutation_refuses(self):
        path=next(n for n in self.mapping["current_source_files_sha256"] if n not in (NODE,LIB))
        p=self.root/path;p.write_bytes(p.read_bytes()+b"\n");self.refuses()
    def test_current_actual_cli_hold_and_refusal(self):
        argv=[sys.executable,str(ROOT/"scripts/ci/pq_root_dependency_register_current_v5.py"),"--root",str(self.root)]
        x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,0,x.stderr)
        self.assertEqual(json.loads(x.stdout)["status"],"HOLD")
        (self.root/NODE).unlink();x=subprocess.run(argv,capture_output=True,check=False,timeout=30);self.assertEqual(x.returncode,2)
if __name__=="__main__":unittest.main()
