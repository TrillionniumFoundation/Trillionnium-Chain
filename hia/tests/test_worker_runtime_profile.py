"""Actual isolated processes, retained host libraries, and refusal controls."""
from copy import deepcopy
import ctypes
import errno
import json
import os
import signal
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        before = runtime.observe_host_libraries((runtime.LIBDIR / "libc.so.6",
                                             runtime.LIBDIR / "ld-linux-x86-64.so.2"))
        binding, receipt, directory = self.execute()
        self.assertEqual(binding.process.returncode, 0)
        self.assertNotEqual(binding.pid, binding.process.pid)
        self.assertEqual(receipt["runtime_profile"]["before"]["pid"], binding.pid)
        observation = binding.validate(receipt)
        self.assertTrue(observation["physical_interval_unchanged"])
        self.assertEqual(before, runtime.observe_host_libraries(before))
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


    def test_second_pipe_failure_closes_the_first_real_descriptors(self):
        directory = self.directory / self._testMethodName
        directory.mkdir()
        selected = runtime.prepare(runtime.MODULE, os.environ, directory)
        real_pipe, opened = os.pipe, []
        injected = OSError(errno.EMFILE, "injected second pipe allocation failure")

        def fail_second_pipe():
            if opened:
                raise injected
            pair = real_pipe()
            opened.extend(pair)
            return pair

        try:
            with patch.object(runtime.os, "pipe", side_effect=fail_second_pipe):
                with self.assertRaises(OSError) as observed:
                    runtime.launch([sys.executable, "-B", "-c", "raise SystemExit(99)"],
                                   cwd=ROOT, environment=dict(os.environ),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   runtime=selected)
            self.assertIs(observed.exception, injected)
            self.assertEqual(len(opened), 2)
            for descriptor in opened:
                with self.assertRaises(OSError) as closed:
                    os.fstat(descriptor)
                self.assertEqual(closed.exception.errno, errno.EBADF)
            (directory / "pipe-failure.json").write_text(json.dumps({
                "real_descriptors": opened, "all_closed_before_test_cleanup": True,
                "original_exception_preserved": True}, sort_keys=True) + "\n")
        finally:
            for descriptor in opened:
                try:
                    os.close(descriptor)
                except OSError as failure:
                    if failure.errno != errno.EBADF:
                        raise

    def test_launcher_exit_race_closes_pidfd_and_preserves_launch_failure(self):
        directory = self.directory / self._testMethodName
        directory.mkdir()
        selected = runtime.prepare(runtime.MODULE, os.environ, directory)
        real_popen, real_bind = subprocess.Popen, runtime.bind_child
        real_verify, real_killpg = runtime.verify_inputs, os.killpg
        observed, waits = {}, []
        injected = RuntimeError("injected launch failure after live pidfd binding")

        def trace_popen(*args, **kwargs):
            process = real_popen(*args, **kwargs)
            observed["process"], observed["real_wait"] = process, process.wait

            def wait_with_cleanup_error(*wait_args, **wait_kwargs):
                waits.append({"args": list(wait_args), "kwargs": dict(wait_kwargs)})
                observed["real_wait"](*wait_args, **wait_kwargs)
                raise OSError(errno.EIO, "injected cleanup wait failure")

            process.wait = wait_with_cleanup_error
            return process

        def trace_bind(process, info):
            descriptor, identity = real_bind(process, info)
            observed["pidfd"], observed["identity"] = descriptor, identity
            return descriptor, identity

        def fail_after_binding(value):
            real_verify(value)
            if "pidfd" in observed:
                raise injected

        def exit_between_poll_and_kill(pid, sig):
            self.assertEqual(pid, observed["process"].pid)
            self.assertEqual(sig, signal.SIGKILL)
            real_killpg(pid, sig)
            observed["real_wait"](timeout=5)
            raise ProcessLookupError(errno.ESRCH, "injected launcher exit race")

        try:
            with patch.object(runtime.subprocess, "Popen", side_effect=trace_popen), \
                    patch.object(runtime, "bind_child", side_effect=trace_bind), \
                    patch.object(runtime, "verify_inputs", side_effect=fail_after_binding), \
                    patch.object(runtime.os, "killpg", side_effect=exit_between_poll_and_kill):
                with self.assertRaises(RuntimeError) as failure:
                    runtime.launch([sys.executable, "-B", "-c", "raise SystemExit(99)"],
                                   cwd=ROOT, environment=dict(os.environ),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   runtime=selected)
            self.assertIs(failure.exception, injected)
            self.assertEqual(observed["process"].returncode, -signal.SIGKILL)
            self.assertEqual(len(waits), 1)
            self.assertEqual(waits[0]["args"], [])
            timeout = waits[0]["kwargs"]["timeout"]
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, 10)
            with self.assertRaises(OSError) as closed:
                os.fstat(observed["pidfd"])
            self.assertEqual(closed.exception.errno, errno.EBADF)
            notes = getattr(injected, "__notes__", [])
            self.assertTrue(any("injected cleanup wait failure" in note for note in notes))
            (directory / "launch-race.json").write_text(json.dumps({
                "identity": observed["identity"], "real_pidfd": observed["pidfd"],
                "pidfd_closed_before_test_cleanup": True, "wait_calls": waits,
                "returncode": observed["process"].returncode,
                "original_exception_preserved": True, "cleanup_notes": notes},
                sort_keys=True) + "\n")
        finally:
            process = observed.get("process")
            if process is not None:
                if process.poll() is None:
                    try:
                        real_killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                observed["real_wait"](timeout=5)
            if "pidfd" in observed:
                try:
                    os.close(observed["pidfd"])
                except OSError as failure:
                    if failure.errno != errno.EBADF:
                        raise


if __name__ == "__main__":
    unittest.main(verbosity=2)
