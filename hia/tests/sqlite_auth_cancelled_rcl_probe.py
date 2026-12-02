"""Exact already-cancelled authenticated owner cold readback."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import sqlite_auth_terminal_rcl_probe as terminal

DRIVER = Path(__file__).with_name("rust_sqlite_auth_cancelled_rcl.rs")
SELECT = "store::reorg_cancellation::tests::private_native_auth_cancelled_cold_integrity_uses_held_row"
PREFIX = "TRNM_TEST_NODE_CANCELLED_RCL_"
ORIGINAL = b"""        let row = self.last_reorg_lifecycle()?;
        ensure(
            done == 2
                && row.old == bytes32(old)?
                && row.target == bytes32(target)?
                && row.generation == generation
                && row.outcome == 2
                && row.cursor == Some(cursor)
                && !row.reason.is_empty()
                && row.owner_context == self.reorg_owner_context()
                && row.old_root == self.record(row.old)?.root,
            "REORG_LIFECYCLE",
        )
        .map_err(Error::local_integrity)
"""
OVERLAY = ORIGINAL.replace(b"        ensure(\n", b"""        #[cfg(test)]
        if tests::cancelled_cold_armed(self) && done == 2 && !row.reason.is_empty()
            && row.reason.len() <= 96 && old.len() == 32 && target.len() == 32
        {
            if let Some(matched) = tests::native_cancelled_cold_reorg(
                self, bytes32(old.clone())?, bytes32(target.clone())?, generation, cursor, &row,
            )? {
                return ensure(matched && row.old_root == self.record(row.old)?.root,
                              "REORG_LIFECYCLE").map_err(Error::local_integrity);
            }
        }
        ensure(
""", 1)


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Unique cancelled Auth integrity predicate changed")
    patched = raw.replace(ORIGINAL, OVERLAY)
    if patched.count(OVERLAY) != 1 or patched.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Exact original typed SQL root/owner inverse differs")
    return patched


def verify(test, workspace, binary, env):
    def run(config):
        job = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                             cwd=workspace, env=config, capture_output=True, timeout=70)
        test.assertEqual(job.returncode, 0, (job.stdout + job.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", job.stdout)
        test.assertEqual(job.stderr, b"")
        marker = b"HIA_AUTH_CANCELLED_CASE "
        return [line.partition(marker)[2] for line in job.stdout.splitlines() if marker in line]

    clean = {k: v for k, v in env.items() if not k.startswith(PREFIX)}
    expected = [b"actual-cancel-ready-cold-state"]
    test.assertEqual(run(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(terminal.SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            opts = {"PYTHON": sys.executable, "WORKER": str(terminal.WORKER),
                    "IMAGE": str(native.library), "SHA": native.artifact_sha256}
            armed = {**clean, **{PREFIX+k:v for k,v in opts.items()}}
            test.assertEqual(run(armed), expected)
            test.assertEqual(run({**armed, PREFIX+"BAD_PIN": "1", PREFIX+"SHA": "0"*64}),
                             [b"wrong-pin-cold-refusal-no-publication"])
            print(f"Original Auth cancelled RCL1 {backend}: genuine post-detach owner outcome2, live "
                  "ready and exact cold reopen, wrong-binding cold refusal and same original retry; "
                  f"image={native.artifact_sha256}", flush=True)
