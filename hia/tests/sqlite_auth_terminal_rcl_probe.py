"""Original Auth terminal reorganization publication consumes RCL1 verdict."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/reorg_lifecycle_selection.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_auth_terminal_rcl.rs")
WORKER = Path(__file__).with_name("sqlite_auth_terminal_rcl_worker.py")
ORIGINAL_RCL = "trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation.rs"
ORIGINAL_TESTS = "trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation/tests.rs"
SELECT = "store::reorg_cancellation::tests::private_native_auth_terminal_competing_fork_uses_original_transaction"
PREFIX = "TRNM_TEST_NODE_TERMINAL_RCL_"
ORIGINAL = b"""        let after = self.last_reorg_lifecycle()?;
        ensure(
            after.operation == row.operation
                && after.outcome == 1
                && after.old == old
                && after.target == target
                && after.generation == generation
                && after.old_slot == row.old_slot
                && after.old_root == row.old_root
                && after.owner_context == row.owner_context
                && after.cursor.is_none()
                && after.reason.is_empty(),
            "REORG_LIFECYCLE",
        )
        .map_err(Error::local_integrity)
"""
OVERLAY = ORIGINAL.replace(
    b"        ensure(\n",
    b"""        #[cfg(test)]
        if let Some(matched) = tests::native_terminal_readback(self, old, target, generation, &row, &after)? {
            return ensure(matched, "REORG_LIFECYCLE").map_err(Error::local_integrity);
        }
        ensure(
""",
    1,
)


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact original terminal Auth publication readback differs")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original terminal update/ownership inverse differs")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env):
        job = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                             cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(job.returncode, 0, (job.stdout + job.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", job.stdout)
        test.assertEqual(job.stderr, b"")
        marker = b"HIA_AUTH_TERMINAL_CASE "
        return [line.partition(marker)[2] for line in job.stdout.splitlines() if marker in line]

    clean = {k: v for k,v in clean_env.items() if not k.startswith(PREFIX)}
    expected = [b"authenticated-fork-terminal-native-cold"]
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX+k:v for k,v in fields.items()}}
            test.assertEqual(readout(env), expected)
            test.assertEqual(readout({**env, PREFIX+"BAD_PIN": "1", PREFIX+"SHA": "0"*64}),
                             [b"wrong-pin-terminal-rollback-original-recover"])
            print(f"Original Auth competing-fork terminal RCL1 {backend}: old full cold state, true posted "
                  "outcome=1 selection, wrong-pin final rollback with real staged prefix and original recovery; "
                  f"image={native.artifact_sha256}", flush=True)
