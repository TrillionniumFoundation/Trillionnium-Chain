"""Functional qualification for the explicitly pinned direct AArch64 object API."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia" / "tools"))
import toolchain
import direct_target

CASES = {
    "nds1": ("node_directory_sync_v1", 32832,
             "9c7a8b39be98451ba9bcfbd2e8a2c49c1b1063dab8f58adf54b14a25a547e0f2"),
    "m04": ("tcp_frame_io_v1", 19992,
            "efc1c18ea4eadd8f1178a05153b600412a1cff0f2986425a23147c3d30f51584"),
    "waitid": ("worker_waitid_v1", 13016,
               "b09fe3584effcd1acbcf874dba481f3c3bb448e17fdc7acafbcc181d42da6cb2"),
    "pidfd": ("worker_pidfd_v1", 10400,
              "691c4f01eedca65172370d28cac4af6fbc8218c1d457047325c1f5dc7173c1f0"),
    "group_signal": ("worker_group_signal_v1", 10960,
                     "637bcdc16b3128d7aaf7ed1931627f55c70bf5208ea629112c9a6bb34f5dd0db"),
    "borrowed_pipe": ("worker_pipe_borrowed_v1", 22200,
                      "f148668dbf5c0146fb1f385da3cfca1f439bcc7b44a88ef066d033e4146606b4"),
}


class DirectTargetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        value = os.environ.get("HIA_DIRECT_TARGET_TOOLCHAIN_ROOT")
        if not value:
            raise RuntimeError("Actual qualification requires HIA_DIRECT_TARGET_TOOLCHAIN_ROOT")
        cls.compiler = Path(value).resolve(strict=True)
        cls.stock_lock = toolchain.LOCK.read_bytes()
        retained = os.environ.get("HIA_DIRECT_TARGET_TEST_OUTPUT")
        cls.temporary = None
        if retained:
            cls.products = Path(retained).absolute()
            cls.products.mkdir(mode=0o700)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="hia-direct-target-tests-")
            cls.products = Path(cls.temporary.name)

    @classmethod
    def tearDownClass(cls):
        if toolchain.LOCK.read_bytes() != cls.stock_lock:
            raise AssertionError("Original stock toolchain lock changed")
        if cls.temporary is not None:
            cls.temporary.cleanup()

    def source(self, name="m04"):
        return ROOT / "hia" / "platform" / CASES[name][0] / "step.hepta"

    def build(self, source, output, **options):
        return direct_target.build_direct_target_object(
            source, output, byte_exports=("f0",), toolchain_root=self.compiler, **options)

    def test_actual_six_component_objects_match_native_inputs(self):
        for role, (_, size, digest) in CASES.items():
            with self.subTest(component=role):
                folder = self.products / role
                folder.mkdir()
                output = folder / "program.o"
                receipt, core = self.build(self.source(role), output)
                body = output.read_bytes()
                self.assertEqual((len(body), hashlib.sha256(body).hexdigest()), (size, digest))
                self.assertEqual(receipt["artifact_sha256"], digest)
                self.assertEqual(core["schema"], "hepta.hia.program.v8")
                self.assertEqual(receipt["chain_migration"]["backend"], "aarch64-direct")
                self.assertEqual(receipt["chain_migration"]["external_execution_attempts"], [])
                self.assertFalse(receipt["claims"]["native_execution_qualified"])
                self.assertFalse(receipt["claims"]["self_hosted"])
                self.assertIn("f0", receipt["chain_migration"]["object_symbols"]["defined"])
                (folder / "receipt.json").write_text(
                    json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
                (folder / "core.json").write_text(
                    json.dumps(core, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    def test_cli_preserves_the_actual_object_and_receipt(self):
        folder = self.products / "cli-m04"
        folder.mkdir()
        output, saved = folder / "program.o", folder / "receipt.json"
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(ROOT / "hia/tools/build_direct_target.py"),
             str(self.source()), str(output), "--byte-export", "f0",
             "--toolchain-root", str(self.compiler), "--receipt", str(saved)],
            capture_output=True, timeout=120, check=False)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        receipt = json.loads(result.stdout)
        self.assertEqual(json.loads(saved.read_bytes()), receipt)
        self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), CASES["m04"][2])
        self.assertEqual(receipt["target"], "aarch64-unknown-linux-gnu")
        self.assertFalse(receipt["chain_migration"]["native_execution_qualified"])

    def test_unlocked_targets_are_rejected_before_output(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-refusal-") as name:
            for target in ("x86_64-linux-gnu", "aarch64-apple-darwin", ""):
                output = Path(name) / "program.o"
                with self.assertRaises(ValueError):
                    self.build(self.source(), output, target=target)
                self.assertFalse(output.exists())

    def test_borrowed_export_contract_is_explicit(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-exports-") as name:
            for exports in ((), ("f0", "f0"), ("unknown",), "f0"):
                output = Path(name) / "program.o"
                with self.assertRaises(ValueError):
                    direct_target.build_direct_target_object(
                        self.source(), output, byte_exports=exports,
                        toolchain_root=self.compiler)
                self.assertFalse(output.exists())

    def test_existing_or_symlinked_output_is_preserved(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-output-") as name:
            root = Path(name)
            protected = root / "existing.o"
            protected.write_bytes(b"existing-artifact-must-survive")
            linked = root / "linked.o"
            linked.symlink_to(protected)
            for output in (protected, linked):
                with self.assertRaises(FileExistsError):
                    self.build(self.source(), output)
                self.assertEqual(protected.read_bytes(), b"existing-artifact-must-survive")
            self.assertTrue(linked.is_symlink())

    def test_wrong_real_git_revision_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-revision-") as name:
            output = Path(name) / "program.o"
            with self.assertRaisesRegex(RuntimeError, "revision or tree differs"):
                direct_target.build_direct_target_object(
                    self.source(), output, byte_exports=("f0",), toolchain_root=ROOT)
            self.assertFalse(output.exists())

    def test_source_outside_the_component_root_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-source-") as name:
            source, output = Path(name) / "source.hepta", Path(name) / "program.o"
            source.write_bytes(self.source().read_bytes())
            with self.assertRaises(ValueError):
                self.build(source, output)
            self.assertFalse(output.exists())

    def test_emission_guard_blocks_real_process_launch_and_releases_context(self):
        attempts = []
        context = direct_target._direct_target_audit_context()
        token = context.set(attempts)
        try:
            with self.assertRaisesRegex(RuntimeError, "External execution"):
                subprocess.run(["/usr/bin/true"], check=True, capture_output=True)
        finally:
            context.reset(token)
        self.assertEqual(attempts, ["subprocess.Popen"])
        result = subprocess.run(["/usr/bin/true"], check=False, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0)

    def test_ambiguous_target_lock_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="hia-target-lock-") as name:
            lock = Path(name) / "duplicate.json"
            lock.write_text('{"schema":"trnm.hia.direct-target-lock.v1",'
                            '"targets":{},"targets":{}}\n', encoding="utf-8")
            original = direct_target.DIRECT_TARGET_LOCK
            try:
                direct_target.DIRECT_TARGET_LOCK = lock
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    direct_target._direct_target_contract("aarch64-unknown-linux-gnu")
            finally:
                direct_target.DIRECT_TARGET_LOCK = original


if __name__ == "__main__":
    unittest.main()
