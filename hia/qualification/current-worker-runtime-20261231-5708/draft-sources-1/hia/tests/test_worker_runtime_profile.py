"""Actual isolated processes, retained host libraries, and refusal controls."""
from copy import deepcopy
import ctypes
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.tools import worker_runtime_profile as runtime

ROOT = Path(__file__).resolve().parents[2]
CHILD = """
import json, os, sys
from pathlib import Path
from hia.tools.worker_runtime_profile import observe_child
request = json.loads(Path(sys.argv[1]).read_bytes())
before = observe_child(request)
result = {"runtime_profile": {"before": before, "after": observe_child(request)}}
Path(sys.argv[2]).write_text(json.dumps(result, sort_keys=True) + "\\n")
raise SystemExit(int(sys.argv[3]))
"""


class WorkerRuntimeProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get(runtime.PACKAGE_ENV):
            raise ValueError("Real isolated-runtime tests require " + runtime.PACKAGE_ENV)
        destination = os.environ.get("HIA_WORKER_RUNTIME_PROFILE_EVIDENCE")
        if destination:
            cls.directory = Path(destination)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-runtime-")
            cls.addClassCleanup(temporary.cleanup)
            cls.directory = Path(temporary.name)

    def execute(self, *, exit_code=0):
        directory = self.directory / self._testMethodName
        directory.mkdir()
        selected = runtime.prepare(runtime.MODULE, os.environ, directory)
        request = directory / "request.json"
        request.write_text(json.dumps(selected["child_request"], sort_keys=True) + "\n")
        receipt = directory / "receipt.json"
        with (directory / "stdout").open("xb") as out, (directory / "stderr").open("xb") as err:
            binding = runtime.launch(
                [sys.executable, "-B", "-c", CHILD, str(request), str(receipt), str(exit_code)],
                cwd=ROOT, environment=dict(os.environ), stdout=out, stderr=err, runtime=selected)
            self.addCleanup(binding.close)
            binding.process.wait(timeout=30)
        self.assertTrue(receipt.is_file(), (directory / "stderr").read_text())
        result = json.loads(receipt.read_bytes())
        (directory / "launch.json").write_text(json.dumps(binding.identity, sort_keys=True) + "\n")
        return binding, result, directory

    def test_real_child_identity_and_host_libraries_remain_bound(self):
        libc = ctypes.CDLL(None)
        libc.gnu_get_libc_version.restype = ctypes.c_char_p
        host_version = libc.gnu_get_libc_version().decode()
        before = runtime.provenance.capture((runtime.LIBDIR / "libc.so.6",
                                             runtime.LIBDIR / "ld-linux-x86-64.so.2"))
        binding, receipt, directory = self.execute()
        self.assertEqual(binding.process.returncode, 0)
        self.assertNotEqual(binding.pid, binding.process.pid)
        self.assertEqual(receipt["runtime_profile"]["before"]["pid"], binding.pid)
        observation = binding.validate(receipt)
        self.assertTrue(observation["physical_interval_unchanged"])
        self.assertEqual(before, runtime.provenance.capture(before))
        self.assertEqual(libc.gnu_get_libc_version().decode(), host_version)
        (directory / "validated.json").write_text(json.dumps({
            "host_libc_version_before": host_version, "host_libc_version_after": host_version,
            "host_libraries_unchanged": True, "observation": observation}, sort_keys=True) + "\n")

    def test_real_nonzero_exit_is_retained(self):
        binding, receipt, _ = self.execute(exit_code=23)
        self.assertEqual(binding.process.returncode, 23)
        self.assertIsNotNone(binding.validate(receipt))

    def test_wrong_process_namespace_and_runtime_receipts_refused(self):
        binding, receipt, directory = self.execute()
        self.assertIsNotNone(binding.validate(receipt))
        variants = []
        for key in ("pid", "ppid", "pgrp", "mount_namespace", "pid_namespace"):
            changed = deepcopy(receipt)
            for point in ("before", "after"):
                changed["runtime_profile"][point][key] += 1
            variants.append(changed)
        for key in ("before", "after"):
            changed = deepcopy(receipt)
            del changed["runtime_profile"][key]
            variants.append(changed)
        changed = deepcopy(receipt)
        for point in ("before", "after"):
            changed["runtime_profile"][point]["libc"]["libc_sha256"] = "0" * 64
        variants.append(changed)
        for changed in variants:
            with self.assertRaises(ValueError):
                binding.validate(changed)
        (directory / "refusals.json").write_text(json.dumps({"changed_receipts_refused": len(variants)}) + "\n")

    def test_modified_mounted_input_cannot_reuse_a_valid_receipt(self):
        binding, receipt, directory = self.execute()
        self.assertIsNotNone(binding.validate(receipt))
        source = Path(binding.runtime["mounts"][0][0])
        with source.open("r+b") as stream:
            value = stream.read(1)
            stream.seek(0)
            stream.write(bytes((value[0] ^ 1,)))
        with self.assertRaises(ValueError):
            binding.validate(receipt)
        (directory / "changed-input-refused.json").write_text(json.dumps({"path": str(source), "refused": True}) + "\n")

    def test_package_and_loader_override_refusals_precede_execution(self):
        directory = self.directory / self._testMethodName
        directory.mkdir()
        wrong = directory / "wrong.deb"
        wrong.write_bytes(b"not the fixed package")
        for updates in ({runtime.PACKAGE_ENV: str(wrong)}, {"LD_PRELOAD": "/missing.so"},
                        {"LD_LIBRARY_PATH": "/unexpected"}, {"LD_AUDIT": "/missing.so"},
                        {runtime.PACKAGE_ENV: ""}):
            with self.assertRaises(ValueError):
                runtime.prepare(runtime.MODULE, {**os.environ, **updates}, directory)
        self.assertFalse((directory / "runtime-profile").exists())

    def test_other_worker_modules_keep_their_actual_direct_process(self):
        self.assertIsNone(runtime.prepare("hia.tests.worker_suite_fixture_a", os.environ, self.directory))
        directory = self.directory / self._testMethodName
        directory.mkdir()
        with (directory / "stdout").open("xb") as out, (directory / "stderr").open("xb") as err:
            binding = runtime.launch([sys.executable, "-B", "-c", "import os; print(os.getpid())"],
                                      cwd=ROOT, environment=dict(os.environ), stdout=out, stderr=err)
            self.addCleanup(binding.close)
            binding.process.wait(timeout=10)
        self.assertEqual(binding.process.returncode, 0)
        self.assertEqual(int((directory / "stdout").read_text()), binding.process.pid)
        self.assertEqual(binding.pid, binding.process.pid)
        self.assertIsNone(binding.validate({}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
