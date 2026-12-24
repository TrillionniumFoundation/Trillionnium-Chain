"""Actual current root correspondence and immutable predecessor refusal controls."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import pq_root_dependency_register as frozen
import pq_root_dependency_register_current_v4 as current

ROOT = Path(__file__).resolve().parents[2]


class CurrentRootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="pq-root-current-v4-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        mapping = json.loads((ROOT / current.DEFAULT_MAP).read_bytes())
        self.mapping = mapping
        for path in [*mapping["current_source_files_sha256"], current.DEFAULT_MAP, frozen.DEFAULT_MANIFEST]:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if path in ("trillionnium/crates/trnm-pon-node/Cargo.toml", "trillionnium/crates/trnm-pon-node/src/lib.rs"):
                fixture = ROOT / "tests/fixtures/pq-root-register-current-v4-37a69c7" / Path(path).name
                raw = fixture.read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), mapping["current_source_files_sha256"][path])
                target.write_bytes(raw)
            elif path == "trillionnium/Cargo.lock":
                fixture = ROOT / "tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock"
                raw = fixture.read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), mapping["current_source_files_sha256"][path])
                target.write_bytes(raw)
            elif path in {'trillionnium/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/workspace-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-lib.rs'}:
                fixture = ROOT / {'trillionnium/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/workspace-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs': 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-lib.rs'}[path]
                raw = fixture.read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), mapping["current_source_files_sha256"][path])
                target.write_bytes(raw)
            else:
                shutil.copyfile(ROOT / path, target)

    def test_current_46_sources_and_historical_snapshot_are_separate(self):
        result = current.inspect(self.root)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["schema"], current.SCHEMA)
        self.assertEqual(result["source_files_sha256"], self.mapping["current_source_files_sha256"])
        self.assertEqual(len(result["source_files_sha256"]), 46)
        self.assertEqual(result["declared_source_snapshot_sha256"], frozen.REVIEWED_SOURCE_SNAPSHOT_SHA256)
        self.assertEqual(result["current_source_correspondence"]["source_snapshot_sha256"],
                         current.EXPECTED_CURRENT_FILES_SHA256)
        self.assertEqual(result["current_source_correspondence"]["reviewed_changed_paths"], sorted(current.CHANGED))
        self.assertTrue(result["source_files_checked"])
        self.assertFalse(result["source_revision_bound"])
        for key, value in current.QUALIFICATION.items():
            self.assertIs(result[key], value)

    def test_old_reader_refuses_actual_current_sources(self):
        with self.assertRaises(frozen.RegisterError):
            frozen.inspect(self.root)

    def test_old_manifest_bytes_cannot_replace_current_map(self):
        (self.root / current.DEFAULT_MAP).write_bytes((self.root / frozen.DEFAULT_MANIFEST).read_bytes())
        with self.assertRaises(frozen.RegisterError):
            current.inspect(self.root)

    def test_metadata_missing_changed_and_symlink_refused(self):
        for path in (current.DEFAULT_MAP, frozen.DEFAULT_MANIFEST):
            with self.subTest(path=path):
                target = self.root / path
                raw = target.read_bytes()
                target.unlink()
                with self.assertRaises(frozen.RegisterError):
                    current.inspect(self.root)
                target.write_bytes(raw + b"\n")
                with self.assertRaises(frozen.RegisterError):
                    current.inspect(self.root)
                alternate = target.with_suffix(".original")
                alternate.write_bytes(raw)
                target.unlink()
                target.symlink_to(alternate)
                with self.assertRaises(frozen.RegisterError):
                    current.inspect(self.root)
                target.unlink()
                target.write_bytes(raw)

    def test_each_historical_source_is_refused_even_when_exact(self):
        fixtures = {
            "trillionnium/Cargo.lock": "tests/fixtures/w1-lifetime-current-v2-lock-4e6de45/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml": "tests/fixtures/pq-root-register-v3-822b9734/Cargo.toml",
        }
        for path, fixture in fixtures.items():
            with self.subTest(path=path):
                target = self.root / path
                raw = target.read_bytes()
                previous = (ROOT / fixture).read_bytes()
                self.assertEqual(hashlib.sha256(previous).hexdigest(), self.mapping["reviewed_transition"]["changed_paths"][path]["previous"]["sha256"])
                target.write_bytes(previous)
                with self.assertRaises(frozen.RegisterError):
                    current.inspect(self.root)
                target.write_bytes(raw)

    def test_changed_unreviewed_owner_refused(self):
        path = next(p for p in self.mapping["current_source_files_sha256"] if p not in current.CHANGED)
        target = self.root / path
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaises(frozen.RegisterError):
            current.inspect(self.root)

    def test_cli_exit_zero_is_hold_and_mutation_refuses(self):
        argv = [sys.executable, str(ROOT / "scripts/ci/pq_root_dependency_register_current_v4.py"), "--root", str(self.root)]
        result = subprocess.run(argv, capture_output=True, check=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "HOLD")
        (self.root / current.DEFAULT_MAP).unlink()
        refused = subprocess.run(argv, capture_output=True, check=False, timeout=20)
        self.assertEqual(refused.returncode, 2)
        self.assertEqual(json.loads(refused.stderr)["status"], "REFUSE")


if __name__ == "__main__":
    unittest.main()
