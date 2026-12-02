"""Full Node handoff of native canonical bytes into unchanged holder SQL."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/state/json_value.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_admission_delta_encode.rs")
WORKER = Path(__file__).with_name("sqlite_admission_delta_encode_worker.py")
PREFIX = "TRNM_TEST_NODE_DELTA_ENCODE_"
SELECT = "store::native_ancestry_tests::private_native_node_admission_delta_encode_matches_original_transaction"
ORIGINAL = b"""                    let before = before_value.map(canonical).transpose()?;
                    let after = after_value.map(canonical).transpose()?;
"""
OVERLAY = b"""                    #[cfg(test)]
                    let before = before_value.map(|value| native_ancestry_tests::native_admission_canonical(value, key, false)).transpose()?;
                    #[cfg(test)]
                    let after = after_value.map(|value| native_ancestry_tests::native_admission_canonical(value, key, true)).transpose()?;
""" + b"                    #[cfg(not(test))]\n" + ORIGINAL.splitlines(keepends=True)[0] + b"                    #[cfg(not(test))]\n" + ORIGINAL.splitlines(keepends=True)[1]


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact original post-equality delta encoder pair changed")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original transaction/statement/fingerprint restoration changed")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        prefix = b"HIA_NODE_DELTA_ENCODE_CASE "
        return [line.partition(prefix)[2] for line in result.stdout.splitlines() if prefix in line]

    profiles = (b"legacy", b"authenticated")
    expected = [profile + b" " + case for profile in profiles
                for case in (b"exact-before-after-cold", b"original-staged-cancel-cold")]
    expected += [f"typed-{i}".encode() for i in range(7)]
    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            exports = {"f0", "json_short_escape", "value_integer_size"} if backend == "direct" else {"f0"}
            test.assertEqual(native.exports, frozenset(exports))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX + k: v for k, v in fields.items()}}
            test.assertEqual(readout(env), expected)
            wrong = {**env, PREFIX + "BAD_PIN": "1", PREFIX + "SHA": "0"*64}
            test.assertEqual(readout(wrong), [profile+b" pin-refused-rollback" for profile in profiles])
            print(f"Original Node admission delta JVT1 {backend}: two exact durable/cold, "
                  "two original staged rollback/cold, seven typed cases, two pin failures; "
                  f"image={native.artifact_sha256}", flush=True)
