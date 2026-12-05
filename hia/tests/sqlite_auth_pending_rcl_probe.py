"""Original Auth initial intent held readback sole RCL1 predicate."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import sqlite_auth_terminal_rcl_probe as terminal

DRIVER = Path(__file__).with_name("rust_sqlite_auth_pending_rcl.rs")
SELECT = "store::reorg_cancellation::tests::private_native_auth_pending_initial_readback_owns_ordinary_fork_decision"
PREFIX = "TRNM_TEST_NODE_PENDING_RCL_"
ORIGINAL = b"""        reservation.operation = Some(self.db.last_insert_rowid());
        self.check_reserved_reorg_lifecycle(reservation, 0, None, "")
"""
OVERLAY = b"""        reservation.operation = Some(self.db.last_insert_rowid());
        #[cfg(test)]
        if let Some(matched) = tests::native_pending_initial_reorg(self, reservation)? {
            return ensure(matched, "REORG_LIFECYCLE").map_err(Error::local_integrity);
        }
        self.check_reserved_reorg_lifecycle(reservation, 0, None, "")
"""


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Unique live Auth initial intent/outcome0 point changed")
    patched = raw.replace(ORIGINAL, OVERLAY)
    if patched.count(OVERLAY) != 1 or patched.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Exact original Auth intent INSERT and readback not restored")
    return patched


def verify(test, workspace, binary, env):
    def run(config):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=config, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        marker = b"HIA_AUTH_PENDING_CASE "
        return [line.partition(marker)[2] for line in result.stdout.splitlines() if marker in line]

    clean = {k: v for k, v in env.items() if not k.startswith(PREFIX)}
    expected = [b"native-pending-first-intent-auth-fork-cold"]
    test.assertEqual(run(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(terminal.SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            fields = {"PYTHON": sys.executable, "WORKER": str(terminal.WORKER),
                      "IMAGE": str(native.library), "SHA": native.artifact_sha256}
            armed = {**clean, **{PREFIX+k:v for k,v in fields.items()}}
            test.assertEqual(run(armed), expected)
            test.assertEqual(run({**armed, PREFIX+"BAD_PIN": "1", PREFIX+"SHA": "0"*64}),
                             [b"wrong-pin-first-intent-rollback-cold-retry"])
            print(f"Original Auth initial intent outcome0 RCL1 {backend}: actual pending INSERT readback "
                  "controls intent, wrong pin rolls back copy/steps/intent, original cold retry; "
                  f"image={native.artifact_sha256}", flush=True)
