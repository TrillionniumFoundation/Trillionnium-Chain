"""Explicit process-controller fixtures; not selected by test_*.py discovery."""
import os
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time
import unittest


class OverlapNative(unittest.TestCase):
    def test_barrier_and_actual_native_call(self):
        root = Path(os.environ["HIA_WORKER_SUITE_FIXTURE"])
        (root / "a.pid").write_text(str(os.getpid()))
        deadline = time.monotonic() + 20
        while not (root / "b.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue((root / "b.pid").exists(), "Two module processes did not overlap")
        self.assertNotEqual(int((root / "b.pid").read_text()), os.getpid())
        from hia.tests.native_support import NativeModule
        source = Path(__file__).resolve().parents[1] / "src/worker_agent/journal_lines_plan.hepta"
        with NativeModule(source, byte_exports=("f0",), backend="selfhost") as module:
            observed = module.call("f0", [b"x\n", bytes(88), bytes(64)]).require_returned()
            self.assertEqual(observed.value, 0)
            self.assertEqual(observed.arguments[1][:8], b"WJLINES1")
            self.assertEqual(struct.unpack_from("<Q", observed.arguments[1], 8)[0], 1)
            native = root / "native"
            native.mkdir()
            shutil.copy2(module.library, native / "executed.so")
            self.assertEqual(hashlib.sha256((native / "executed.so").read_bytes()).hexdigest(),
                             module.artifact_sha256)
            (native / "build-receipt.json").write_text(json.dumps(module.receipt, sort_keys=True, indent=2) + "\n")
            for row in module.receipt["chain_migration"]["inputs"]:
                destination = native / "source" / row["path"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(module.source_root / row["path"], destination)
                self.assertEqual(hashlib.sha256(destination.read_bytes()).hexdigest(), row["sha256"])
            for index, raw in enumerate(observed.arguments):
                (native / ("argument-" + str(index) + ".raw")).write_bytes(raw)
            (native / "call.json").write_text(json.dumps({"status": observed.status, "value": observed.value,
                "returncode": observed.returncode, "abi_status": observed.abi_status,
                "executed_artifact_sha256": module.artifact_sha256}, sort_keys=True, indent=2) + "\n")


class Failure(unittest.TestCase):
    def test_failure(self):
        self.fail("retained deliberate controller fixture failure")


class SetupFailure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise RuntimeError("retained deliberate controller setup failure")

    def test_not_started(self):
        raise AssertionError("setup failure must prevent this case")


class Skip(unittest.TestCase):
    @unittest.skip("retained deliberate controller skip")
    def test_skip(self):
        pass


class ExpectedFailure(unittest.TestCase):
    @unittest.expectedFailure
    def test_expected_failure(self):
        self.fail("retained expected fixture failure")


class UnexpectedSuccess(unittest.TestCase):
    @unittest.expectedFailure
    def test_unexpected_success(self):
        pass


class Pass(unittest.TestCase):
    def test_pass(self):
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        self.assertTrue(callable(inspect_owned_shared_elf))
        self.assertEqual(1 + 1, 2)


class NoReceipt(unittest.TestCase):
    def test_exit_without_receipt(self):
        os._exit(23)
