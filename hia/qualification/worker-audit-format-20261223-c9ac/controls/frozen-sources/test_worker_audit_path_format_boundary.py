"""Exercise the real Rust path boundary against a mock packed-status entry.

This deliberately substitutes a controlled native symbol to test refusal paths.
It does not compile or execute HIA and does not qualify ordinary Worker behavior.
"""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "hia/tests/rust_worker_audit_path_format_boundary.rs"
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs"
TEST = "packed_status_and_mutable_guard_contract"


class WorkerAuditPathFormatBoundaryTests(unittest.TestCase):
    def test_packed_abi_errors_and_mutable_guard_changes_are_refused(self):
        requested = os.environ.get("TRNM_HIA_RUSTC", "rustc")
        rustc = shutil.which(requested)
        self.assertIsNotNone(rustc, "The pinned Rust compiler is required")
        expected = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        version = subprocess.run([rustc, "--version"], cwd=ROOT, capture_output=True,
                                 text=True, timeout=30, check=False)
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertTrue(version.stdout.startswith("rustc " + expected + " "), version.stdout)
        sources = (HARNESS, BOUNDARY)
        before = {str(path): sha256(path.read_bytes()).hexdigest() for path in sources}
        with tempfile.TemporaryDirectory(prefix="trnm-path-format-boundary-") as temporary:
            executable = Path(temporary) / "boundary-test"
            compiled = subprocess.run(
                [rustc, "--edition=2021", "--test", "-D", "warnings", str(HARNESS),
                 "-o", str(executable)], cwd=ROOT, capture_output=True, text=True,
                timeout=60, check=False)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            executed = subprocess.run(
                [str(executable), "--exact", TEST, "--nocapture", "--test-threads=1"],
                cwd=ROOT, capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
            self.assertIn("test " + TEST + " ... ok", executed.stdout)
            self.assertIn("1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out",
                          executed.stdout)
        self.assertEqual(before, {str(path): sha256(path.read_bytes()).hexdigest()
                                  for path in sources}, "Boundary fixture source changed during execution")


if __name__ == "__main__":
    unittest.main()
