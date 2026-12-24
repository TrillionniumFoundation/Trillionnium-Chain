#!/usr/bin/env python3
"""Exercise the actual native carrier and its independent source/readback checks."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("source_carrier_v3", ROOT / "scripts/distributed_source_carrier_v3.py")
CARRIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CARRIER)


def record(domain, path, raw, mode="100644"):
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    return {"domain": domain, "path": path, "mode": mode, "git_blob": blob, **CARRIER.identity(raw)}


def legacy_text(paths):
    rows = ["// Embedded exact bytes. Regenerate inventory when adding native source files.",
            "pub const FILES: &[(&str, &[u8])] = &["]
    for path in paths:
        rows.extend(("    (", f'        "{path}",', "        include_bytes!(concat!(",
                     '            env!("CARGO_MANIFEST_DIR"),', f'            "/../../../{path}"',
                     "        )),", "    ),"))
    return "\n".join(rows + ["];", ""]).encode()


class NativeCarrierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured = os.environ.get("TRNM_CARRIER_RUSTC") or shutil.which("rustc")
        if not configured:
            raise RuntimeError("actual carrier tests require pinned Rust 1.95.0; set TRNM_CARRIER_RUSTC")
        cls.rustc = Path(configured).resolve(strict=True)
        version = subprocess.check_output([cls.rustc, "-Vv"])
        if (b"release: 1.95.0\n" not in version
                or b"commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860\n" not in version):
            raise RuntimeError("actual carrier tests require the repository's pinned Rust compiler")
        cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-carrier-native-")
        cls.base = Path(cls.temporary.name).resolve()
        cls.roots = {domain: cls.base / domain for domain in CARRIER.DOMAINS}
        payloads = {
            "current": {"config/same.json": b'{"current":true}\n', "src/zero.rs": b"",
                        "scripts/run.sh": b"#!/bin/sh\nexit 0\n", "src/non_utf8.der": b"\xff\x00\x80\xfe"},
            "frozen_hia_donor": {"config/same.json": b'{"original":true}\n',
                                 "src/zero.rs": b"// historical nonempty source\n"},
        }
        snapshots = {}
        for domain, files in payloads.items():
            rows = []
            for name, raw in files.items():
                path = cls.roots[domain] / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                mode = "100755" if name.endswith(".sh") else "100644"
                path.chmod(0o755 if mode == "100755" else 0o644)
                rows.append(record(domain, name, raw, mode))
            snapshots[domain] = {"context": {"commit": "1" * 40, "tree": "2" * 40,
                                              "repository": "native test fixture"}, "records": rows}
        cls.manifest = CARRIER.make_manifest(snapshots, {"fixture": True})
        cls.manifest_path = cls.base / "manifest.json"
        cls.manifest_path.write_bytes(CARRIER.encode(cls.manifest))
        cls.inventory = CARRIER.inventory_source(cls.manifest, cls.roots, cls.manifest_path)
        cls.binary = cls.compile(cls.inventory, "normal")
        cls.manifest_sha = CARRIER.identity(CARRIER.encode(cls.manifest))["sha256"]

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    @classmethod
    def compile(cls, source, label):
        inventory = cls.base / (label + ".rs")
        inventory.write_bytes(source)
        binary = cls.base / (label + ".bin")
        environment = dict(os.environ, TRNM_SOURCE_CARRIER_V3_INVENTORY=str(inventory))
        process = subprocess.run([cls.rustc, "--edition=2024", "--crate-name", "carrier_test",
                                  "-D", "warnings", "-C", "opt-level=1", ROOT / CARRIER.RUNTIME,
                                  "-o", binary], env=environment, capture_output=True, timeout=120)
        if process.returncode:
            raise AssertionError(process.stderr.decode(errors="replace"))
        return binary

    def setUp(self):
        self.output = self.base / self.id().rsplit(".", 1)[1]

    def unpack(self, destination=None, identity=None, binary=None):
        return subprocess.run([binary or self.binary, "unpack", destination or self.output,
                               identity or self.manifest_sha], capture_output=True, timeout=30)

    def assert_success(self, process):
        self.assertEqual(process.returncode, 0, process.stderr.decode(errors="replace"))

    def test_actual_native_manifest_and_every_payload_byte_and_mode(self):
        manifest = subprocess.check_output([self.binary, "manifest"])
        self.assertEqual(manifest, CARRIER.encode(self.manifest))
        result = self.unpack()
        self.assert_success(result)
        verified = CARRIER.verify_export(self.output, self.manifest)
        self.assertEqual(verified["files"], 6)
        self.assertTrue(verified["all_bytes_and_modes_checked"])
        self.assertEqual(json.loads(result.stdout), {
            "schema": "trnm.source-carrier-unpack.v3", "files": 6,
            "bytes": self.manifest["payload_bytes"], "manifest_sha256": self.manifest_sha,
            "application_qualified": False})
        self.assertNotEqual((self.output / "current/config/same.json").read_bytes(),
                            (self.output / "frozen_hia_donor/config/same.json").read_bytes())
        self.assertEqual((self.output / "current/src/zero.rs").stat().st_size, 0)
        self.assertEqual((self.output / "current/src/non_utf8.der").read_bytes(), b"\xff\x00\x80\xfe")
        self.assertEqual((self.output / "current/scripts/run.sh").stat().st_mode & 0o777, 0o755)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)

    def test_binary_embeds_original_bytes_after_input_changes(self):
        path = self.roots["current"] / "config/same.json"
        original = path.read_bytes()
        try:
            path.write_bytes(b"source changed after native compilation\n")
            self.assert_success(self.unpack())
            CARRIER.verify_export(self.output, self.manifest)
            self.assertEqual((self.output / "current/config/same.json").read_bytes(), original)
        finally:
            path.write_bytes(original)

    def test_wrong_manifest_fails_before_creating_output(self):
        self.assertNotEqual(self.unpack(identity="0" * 64).returncode, 0)
        self.assertFalse(self.output.exists())

    def test_existing_destination_is_never_overwritten(self):
        self.output.mkdir()
        sentinel = self.output / "existing"
        sentinel.write_bytes(b"keep existing output")
        self.assertNotEqual(self.unpack().returncode, 0)
        self.assertEqual(sentinel.read_bytes(), b"keep existing output")
        self.assertEqual(list(self.output.iterdir()), [sentinel])

    def test_symlink_parent_and_relative_destination_are_refused(self):
        parent = self.base / "symlink-parent"
        parent.symlink_to(self.base, target_is_directory=True)
        self.assertNotEqual(self.unpack(destination=parent / self.output.name).returncode, 0)
        self.assertFalse(self.output.exists())
        self.assertNotEqual(self.unpack(destination=Path("relative-output")).returncode, 0)

    def test_independent_readback_rejects_changed_payload(self):
        self.assert_success(self.unpack())
        (self.output / "current/config/same.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "delivered source differs"):
            CARRIER.verify_export(self.output, self.manifest)

    def test_independent_readback_rejects_noncanonical_output_mode(self):
        self.assert_success(self.unpack())
        (self.output / "current/scripts/run.sh").chmod(0o700)
        with self.assertRaisesRegex(ValueError, "delivered source differs"):
            CARRIER.verify_export(self.output, self.manifest)

    def test_independent_readback_rejects_extra_file(self):
        self.assert_success(self.unpack())
        (self.output / "extra").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "path roster differs"):
            CARRIER.verify_export(self.output, self.manifest)

    def test_independent_readback_rejects_hard_link(self):
        self.assert_success(self.unpack())
        os.link(self.output / "current/config/same.json", self.base / "linked-output")
        with self.assertRaisesRegex(ValueError, "single-link"):
            CARRIER.verify_export(self.output, self.manifest)

    def test_independent_readback_rejects_symlink(self):
        self.assert_success(self.unpack())
        path = self.output / "current/config/same.json"
        path.unlink()
        path.symlink_to(self.roots["current"] / "config/same.json")
        with self.assertRaises(OSError):
            CARRIER.verify_export(self.output, self.manifest)

    def test_independent_readback_rejects_false_manifest(self):
        self.assert_success(self.unpack())
        false = copy.deepcopy(self.manifest)
        false["claims"]["current_worker_or_node_qualified"] = True
        (self.output / "manifest.json").write_bytes(CARRIER.encode(false))
        with self.assertRaisesRegex(ValueError, "delivered manifest differs"):
            CARRIER.verify_export(self.output, self.manifest)

    def test_native_invalid_inventory_is_refused_before_output_creation(self):
        first = b'path: "current/config/same.json"'
        cases = {
            "traversal": self.inventory.replace(first, b'path: "current/../same.json"'),
            "foreign": self.inventory.replace(first, b'path: "other/config/same.json"'),
            "missing_domain": self.inventory.replace(b"frozen_hia_donor/", b"current/"),
            "unsorted": self.inventory.replace(first, b'path: "current/zzz.json"'),
            "bad_mode": self.inventory.replace(b"mode: 0o644", b"mode: 0o777", 1),
            "bad_size": self.inventory.replace(
                b"PAYLOAD_BYTES: u64 = " + str(self.manifest["payload_bytes"]).encode(), b"PAYLOAD_BYTES: u64 = 0"),
            "bad_identity": self.inventory.replace(self.manifest_sha.encode(), b"z" * 64),
        }
        for label, inventory in cases.items():
            with self.subTest(label=label):
                binary = self.compile(inventory, label)
                destination = self.base / ("rejected-" + label)
                self.assertNotEqual(self.unpack(destination=destination, binary=binary).returncode, 0)
                self.assertFalse(destination.exists())


class SourceBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-carrier-git-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.git("init", "--quiet")
        self.git("remote", "add", "origin", "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git")
        files = {"AGENTS.md": b"fixture\n", "PROJECT_BOUNDARY.json": b"{}\n", "PROJECT_ID": b"fixture\n",
                 "rust-toolchain.toml": b'channel = "1.95.0"\n', "trillionnium/Cargo.toml": b"# workspace\n",
                 "trillionnium/Cargo.lock": b"# lock\n", CARRIER.LEGACY: b"# fixture\n",
                 CARRIER.LEGACY_INVENTORY: legacy_text(["config/base.json"]),
                 "config/base.json": b"{}\n", "scripts/distributed_source_carrier_v3.py": b"# fixture\n",
                 CARRIER.RUNTIME: b"// fixture\n", "hia/new_owner/dispatch.hepta": b"// actual new source\n",
                 "hia/qualification/old/report.json": b"{}\n",
                 "trillionnium/crates/new-owner/Cargo.toml": b'[package]\nname = "new-owner"\n',
                 "trillionnium/crates/new-owner/src/lib.rs": b"pub fn new_owner() {}\n"}
        for archive in CARRIER.CURRENT_WORKER_ARCHIVES:
            files[archive] = b"00\n"
        files["trillionnium/crates/new-owner/unrelated.hex"] = b"00\n"
        for manifest in CARRIER.MANIFESTS:
            files[manifest] = CARRIER.encode({"sources": {"config/base.json": "historical source identity"}})
        for name, raw in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o644)
        self.git("add", ".")
        self.git("-c", "user.name=Carrier test", "-c", "user.email=carrier-test@example.invalid",
                 "-c", "core.hooksPath=/dev/null", "commit", "--quiet", "-m", "source fixture")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def test_source_capture_binds_real_committed_bytes(self):
        capture = CARRIER.capture(self.root, self.commit, "current", ["config/base.json"])
        self.assertEqual(capture["context"]["commit"], self.commit)
        self.assertEqual(capture["records"], [record("current", "config/base.json", b"{}\n")])

    def test_current_roster_follows_new_git_sources_without_old_manifest_rebinding(self):
        paths = CARRIER.selected_paths(self.root, self.commit, "current")
        self.assertIn("hia/new_owner/dispatch.hepta", paths)
        self.assertIn("trillionnium/crates/new-owner/Cargo.toml", paths)
        self.assertIn("trillionnium/crates/new-owner/src/lib.rs", paths)
        self.assertNotIn("hia/qualification/old/report.json", paths)
        self.assertEqual(json.loads((self.root / CARRIER.MANIFESTS[0]).read_bytes())["sources"],
                         {"config/base.json": "historical source identity"})
        donor_paths = CARRIER.selected_paths(self.root, self.commit, "frozen_hia_donor")
        self.assertNotIn("hia/new_owner/dispatch.hepta", donor_paths)

    def test_current_worker_archive_pair_is_explicit_and_domain_scoped(self):
        native = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
        expected = {native + owner + "_selfhost.hex" for owner in ("worker_clock", "worker_decisions")}
        current = CARRIER.selected_paths(self.root, self.commit, "current")
        donor = CARRIER.selected_paths(self.root, self.commit, "frozen_hia_donor")
        self.assertEqual({name for name in current if name.endswith(".hex")}, expected)
        self.assertTrue(expected.isdisjoint(donor))

    def test_current_worker_archive_missing_from_tree_is_refused(self):
        for archive in CARRIER.CURRENT_WORKER_ARCHIVES:
            with self.subTest(archive=archive):
                self.git("rm", "--cached", "--", archive)
                tree = self.git("write-tree").decode().strip()
                self.git("read-tree", self.commit)
                with self.assertRaisesRegex(ValueError, "absent or nonregular Git input"):
                    CARRIER.selected_paths(self.root, tree, "current")

    def test_dirty_source_and_wrong_commit_are_refused(self):
        with self.assertRaisesRegex(ValueError, "source commit differs"):
            CARRIER.capture(self.root, "0" * 40, "current", ["config/base.json"])
        (self.root / "config/base.json").write_bytes(b'{"changed":true}\n')
        with self.assertRaisesRegex(ValueError, "checkout is not clean"):
            CARRIER.capture(self.root, self.commit, "current", ["config/base.json"])

    def test_untracked_file_is_refused(self):
        (self.root / "untracked").write_bytes(b"unexpected source")
        with self.assertRaisesRegex(ValueError, "checkout is not clean"):
            CARRIER.repository_context(self.root, self.commit)

    def test_assume_unchanged_does_not_hide_different_actual_bytes(self):
        self.git("update-index", "--assume-unchanged", "config/base.json")
        (self.root / "config/base.json").write_bytes(b"different actual bytes\n")
        with self.assertRaisesRegex(ValueError, "genuine Git tree"):
            CARRIER.capture(self.root, self.commit, "current", ["config/base.json"])

    def test_foreign_repository_is_refused(self):
        self.git("remote", "set-url", "origin", "https://example.invalid/other.git")
        with self.assertRaisesRegex(ValueError, "foreign source repository"):
            CARRIER.repository_context(self.root, self.commit)

    def test_noncanonical_legacy_path_cannot_enter_a_new_carrier(self):
        for path in ("/absolute", "../outside", "a//b", "a/./b", "a/../b", "a\\b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                CARRIER.legacy_paths(legacy_text([path]))

    def test_duplicate_json_and_nonfinite_json_are_refused(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                CARRIER.decode(raw)

    def test_real_legacy_script_keeps_its_original_frozen_identity(self):
        self.assertEqual(CARRIER.identity((ROOT / CARRIER.LEGACY).read_bytes())["sha256"],
                         CARRIER.LEGACY_SHA256)

    def test_failed_command_retains_original_exit_status_and_both_streams(self):
        command = [sys.executable, "-I", "-S", "-c",
                   "import sys; print('original stdout'); print('original stderr',file=sys.stderr); sys.exit(7)"]
        with self.assertRaisesRegex(ValueError, "original output is retained"):
            CARRIER.run_command(command, self.root, self.root, "failed")
        result = CARRIER.decode((self.root / "failed.json").read_bytes())
        self.assertEqual(result["returncode"], 7)
        self.assertEqual((self.root / "failed.stdout").read_bytes(), b"original stdout\n")
        self.assertEqual((self.root / "failed.stderr").read_bytes(), b"original stderr\n")

    def test_timed_out_command_retains_partial_raw_output_as_failure(self):
        command = [sys.executable, "-I", "-S", "-u", "-c",
                   "import time; print('before timeout',flush=True); time.sleep(2)"]
        with self.assertRaisesRegex(ValueError, "original output is retained"):
            CARRIER.run_command(command, self.root, self.root, "timed-out", timeout=0.2)
        result = CARRIER.decode((self.root / "timed-out.json").read_bytes())
        self.assertIsNone(result["returncode"])
        self.assertTrue(result["timed_out"])
        self.assertEqual((self.root / "timed-out.stdout").read_bytes(), b"before timeout\n")

    def test_ci_admission_refuses_the_wrong_head_before_tool_install_or_checkout(self):
        environment = dict(os.environ, TRNM_EXPECTED_SOURCE_SHA="0" * 40,
                           RUNNER_TEMP=str(self.root), TRNM_CI_RECEIPT_DIR=str(self.root))
        result = subprocess.run(["bash", ROOT / "scripts/ci/check_distributed_source_carrier_v3.sh"],
                                env=environment, capture_output=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "source-carrier-v3").exists())


if __name__ == "__main__":
    unittest.main()
