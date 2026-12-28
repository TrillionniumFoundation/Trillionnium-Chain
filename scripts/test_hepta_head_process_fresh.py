"""Actual disposable native CPU-bound worker controls on newly generated Q24 inputs."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import tempfile
import unittest


WORKER = Path(sys.argv.pop(1)).resolve(strict=True)
BUNDLE = Path(sys.argv.pop(1)).resolve(strict=True)
CASES = json.loads(BUNDLE.read_bytes())["cases"]


class ProcessWorkerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="fresh-head-worker-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.parent_cpu_limits = resource.getrlimit(resource.RLIMIT_CPU)

    def fixture(self, name):
        case = CASES[name]
        paths = {}
        for role in ("worker", "contract", "parent", "candidate"):
            path = self.root / (role + ".json")
            path.write_bytes(bytes.fromhex(case[role]))
            paths[role] = path
        self.assertEqual(hashlib.sha256(paths["worker"].read_bytes()).hexdigest(),
                         case["worker_sha256"])
        args = ["1", str(paths["worker"]), case["worker_sha256"],
                str(paths["contract"]), str(paths["parent"]), str(paths["candidate"])]
        return case, paths, args

    def run_child(self, args):
        child = subprocess.Popen([str(WORKER), *args], cwd=self.root,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            self.fail("disposable worker did not terminate")
        self.assertEqual(resource.getrlimit(resource.RLIMIT_CPU), self.parent_cpu_limits)
        return child.pid, child.returncode, stdout, stderr

    def accept(self, name):
        case, paths, args = self.fixture(name)
        pid, code, stdout, stderr = self.run_child(args)
        self.assertEqual(code, 0, stderr.decode(errors="replace"))
        response = json.loads(stdout)
        self.assertEqual(set(response), {"profile", "process_id", "kernel_process_cpu_seconds",
                                         "process_cpu_before_input_ns", "prediction"})
        self.assertEqual(response["profile"], "trnm-hepta-head-process-output-v1")
        self.assertEqual(response["process_id"], pid)
        self.assertNotEqual(pid, os.getpid())
        self.assertEqual(response["kernel_process_cpu_seconds"], 1)
        self.assertIs(type(response["process_cpu_before_input_ns"]), int)
        self.assertLess(response["process_cpu_before_input_ns"], 1_000_000_000)
        self.assertGreaterEqual(response["process_cpu_before_input_ns"], 0)
        prediction = response["prediction"]
        self.assertEqual(prediction["rows"], case["expected"]["prediction_rows"])
        self.assertEqual(prediction["action_rule"], case["expected"]["action_rule"])
        expected_profile = ("trnm-hepta-head-unique-maximum-panel-prediction-v1"
                            if case["expected"]["unique"] else "trnm-hepta-head-panel-prediction-v1")
        self.assertEqual(prediction["profile"], expected_profile)
        self.assertFalse((self.root / "plan.json").exists())
        self.assertFalse((self.root / "exposure.json").exists())

    def reject(self, name):
        case, paths, args = self.fixture(name)
        _, code, stdout, stderr = self.run_child(args)
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        self.assertIn(case["error"], stderr.decode(errors="replace"))

    def test_unsigned_gain(self): self.accept("unsigned-gain")
    def test_signed_gain(self): self.accept("signed-gain")
    def test_unique_gain(self): self.accept("unique-gain")
    def test_signed_tie(self): self.accept("signed-tie")
    def test_unique_tie(self): self.accept("unique-tie")
    def test_uncertainty_abstain(self): self.accept("uncertainty-abstain")
    def test_omitted_panel(self): self.reject("omitted-panel")
    def test_unknown_worker_profile(self): self.reject("unknown-worker-profile")
    def test_wrong_namespace(self): self.reject("wrong-namespace")
    def test_worker_row_order(self): self.reject("worker-row-order")
    def test_repeated_effective_input(self): self.reject("repeated-effective-input")
    def test_worker_label_field(self): self.reject("unknown-worker-label-field")

    def test_invalid_budget_before_missing_files(self):
        for budget in ("0", "31", "01", "+1", "-1", "1.0", "true"):
            with self.subTest(budget=budget):
                args = [budget, "missing-worker", "a" * 64, "missing-pair",
                        "missing-parent", "missing-candidate"]
                _, code, stdout, stderr = self.run_child(args)
                self.assertNotEqual(code, 0)
                self.assertEqual(stdout, b"")
                self.assertIn("HEAD_PROCESS_CPU_BUDGET", stderr.decode(errors="replace"))

    def test_invalid_worker_pin(self):
        case, paths, args = self.fixture("unsigned-gain")
        args[2] = "f" * 64
        _, code, stdout, stderr = self.run_child(args)
        self.assertNotEqual(code, 0)
        self.assertIn(b"DENSE_EVAL_RETAINED_BYTES", stderr)
        self.assertEqual(stdout, b"")

    def test_refuse_symlink_hardlink_fifo_and_bad_sizes(self):
        _, paths, args = self.fixture("unsigned-gain")
        original = paths["worker"]
        alias = self.root / "alias.json"
        alias.symlink_to(original)
        args[1] = str(alias)
        _, code, stdout, _ = self.run_child(args)
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        alias.unlink()
        os.link(original, alias)
        args[1] = str(original)
        _, code, stdout, _ = self.run_child(args)
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        alias.unlink()
        os.mkfifo(alias)
        args[1] = str(alias)
        _, code, stdout, _ = self.run_child(args)
        self.assertNotEqual(code, 0)
        self.assertEqual(stdout, b"")
        alias.unlink()
        for body in (b"", b"x" * 1_048_577):
            alias.write_bytes(body)
            _, code, stdout, _ = self.run_child(args)
            self.assertNotEqual(code, 0)
            self.assertEqual(stdout, b"")


if __name__ == "__main__":
    unittest.main()
