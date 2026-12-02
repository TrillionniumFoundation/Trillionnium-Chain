"""Old Auth snapshot with actual native bytes at its unchanged INSERT arg."""
from pathlib import Path
import re
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/state/json_value.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_admission_snapshot_encode.rs")
WORKER = Path(__file__).with_name("sqlite_admission_snapshot_encode_worker.py")
PREFIX = "TRNM_TEST_NODE_SNAPSHOT_ENCODE_"
SELECT = "store::native_ancestry_tests::private_native_node_admission_snapshot_encode_preserves_retention_and_cold_state"
ORIGINAL = b"""                ensure(
                    tx.execute(
                        "INSERT INTO snapshots VALUES(?,?)",
                        params![id.as_slice(), canonical(&output.state)?],
                    )? == 1,
                    "STORAGE_WRITE",
                )
"""
OVERLAY = b"""                #[cfg(test)]
                let snapshot = || native_ancestry_tests::native_admission_snapshot(
                    &output.state, self.state_backend == StateBackend::AuthenticatedV1,
                );
                #[cfg(not(test))]
                let snapshot = || canonical(&output.state);
""" + ORIGINAL.replace(b"canonical(&output.state)?", b"snapshot()?")


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact original admission snapshot SQL argument changed")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original snapshot insert/retention/authority inverse differs")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env, *, traces=False):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        tape_marker = b"HIA_NODE_SNAPSHOT_TAPE "
        # libtest may prefix the first case line with its test name.
        tape = [line.partition(tape_marker)[2].split() for line in result.stdout.splitlines()
                if tape_marker in line]
        if traces:
            test.assertEqual([label for label, _, _ in tape], [b"first", b"height65"])
            test.assertTrue(all(13 <= int(n) <= 8192 and re.fullmatch(rb"[0-9a-f]{64}", digest) for _, n, digest in tape))
            print("Actual original Auth State JVT1 tape:", [(label.decode(), int(n), digest.decode()) for label, n, digest in tape], flush=True)
        else:
            test.assertEqual(tape, [])
        prefix = b"HIA_NODE_SNAPSHOT_ENCODE_CASE "
        return [line.partition(prefix)[2] for line in result.stdout.splitlines() if prefix in line]

    expected = [b"actual-inactive-transfer", b"staged-eviction-rollback-cold",
                b"natural-64-genesis-retained-and-cold"]
    expected += [f"typed-{i}".encode() for i in range(5)]
    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            exports = {"f0", "json_short_escape", "value_integer_size"} if backend == "direct" else {"f0"}
            test.assertEqual(native.exports, frozenset(exports))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX+k: v for k,v in fields.items()}}
            test.assertEqual(readout(env, traces=True), expected)
            test.assertEqual(readout({**env, PREFIX+"BAD_PIN": "1", PREFIX+"SHA": "0"*64}),
                             [b"pin-refused-rollback"])
            print(f"Original Auth snapshot JVT1 {backend}: actual inactive transfer and natural retention "
                  "with cold read/replay, rollback after staged insert/eviction, five private profile controls "
                  f"and one wrong-image refusal; image={native.artifact_sha256}", flush=True)
