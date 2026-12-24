"""Pure dependency admission controls, not evidence of a native build."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.ci import current_rust_policy_dependency_v2 as gate

class CurrentRustPolicyDependencyTests(unittest.TestCase):
    def fixture(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name);(root/"trillionnium").mkdir()
        data=b"synthetic registry archive, not production"
        sha=hashlib.sha256(data).hexdigest()
        version="1.0.157"
        lock=("""
version = 4
[[package]]
name = "serde_json"
version = "1.0.157"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "%s"
"""%sha).encode()
        (root/"trillionnium/Cargo.lock").write_bytes(lock)
        archive=root/"cargo/registry/cache/index/serde_json-1.0.157.crate"
        archive.parent.mkdir(parents=True);archive.write_bytes(data)
        locks={hashlib.sha256(lock).hexdigest():(version,sha)}
        return root,archive,locks
    def test_exact_lock_and_registry_archive_refuse_tampering_or_ambiguous(self):
        root,archive,locks=self.fixture()
        with patch.dict(os.environ,{"CARGO_HOME":str(root/"cargo")}),patch.object(gate,"LOCKS",locks):
            self.assertEqual(gate.selected_serde(root),"1.0.157")
            raw=archive.read_bytes();archive.write_bytes(raw+b"x")
            with self.assertRaisesRegex(ValueError,"archive differs"):gate.selected_serde(root)
            archive.write_bytes(raw)
            other=archive.parent.parent/"other"/archive.name;other.parent.mkdir();other.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"archive differs"):gate.selected_serde(root)
            other.unlink()
            lock=root/"trillionnium/Cargo.lock";lock.write_bytes(lock.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"unreviewed"):gate.selected_serde(root)
    def test_artifact_identity_default_only_and_actual_depinfo_checks(self):
        root,_,_=self.fixture()
        dep=root/"libserde_json-fixture.rlib";dep.write_bytes(b"fixture")
        info=root/"serde_json-fixture.d";info.write_text("/registry/serde_json-1.0.157/src/lib.rs\n")
        row={"package_id":gate.SOURCE+"#serde_json@1.0.157","features":["default","std"],"filenames":[str(dep)]}
        ty=root/"libtrnm_types-fixture.rlib";ty.write_bytes(b"fixture")
        types={"manifest_path":str(root/"trillionnium/crates/trnm-types/Cargo.toml"),"features":["default"],"filenames":[str(ty)]}
        with patch.object(gate,"selected_serde",return_value="1.0.157"):
            self.assertEqual(gate.admit_serde_artifact(root,[row]),str(dep))
            self.assertEqual(gate.admit_default_types(root,[types]),str(ty))
            for changed in (row|{"features":["default","std","arbitrary_precision"]},row|{"features":["default","default","std"]},
                            row|{"package_id":gate.SOURCE+"#serde_json@1.0.149"},row|{"filenames":[]}):
                with self.assertRaises(ValueError):gate.admit_serde_artifact(root,[changed])
            with self.assertRaises(ValueError):gate.admit_serde_artifact(root,[row,row])
            for changed in(types|{"features":[]},types|{"features":["default","hia-request-status-native"]},
                            types|{"manifest_path":"/different/Cargo.toml"},types|{"filenames":[]}):
                with self.assertRaises(ValueError):gate.admit_default_types(root,[changed])
            info.write_text("/registry/serde_json-1.0.149/src/lib.rs\n")
            with self.assertRaisesRegex(ValueError,"dep-info"):gate.admit_serde_artifact(root,[row])
