"""At the exact later historical after-BLOB parse, not delta acquisition."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import sqlite_canonical_object_probe as obj
from hia.tests import sqlite_canonical_scalar_probe as scalar

DRIVER = Path(__file__).with_name("rust_sqlite_historical_after.rs")
SELECT = "store::native_ancestry_tests::private_native_node_historical_after_replay_matches_original"
KEY = "TRNM_TEST_NODE_REPLAY"
ORIGINAL = b"""                if let Some(bytes) = after {
                    state.insert(
                        key,
                        serde_json::from_slice(&bytes)
                            .map_err(|error| Error::from(error).local_integrity())?,
                    );
                } else {
                    state.remove(&key);
                }
"""
OVERLAY = b"""                if let Some(bytes) = after {
                    #[cfg(test)]
                    let value = native_ancestry_tests::replay_held_after(&bytes)?;
                    #[cfg(not(test))]
                    let value = serde_json::from_slice(&bytes)
                        .map_err(|error| Error::from(error).local_integrity())?;
                    state.insert(key, value);
                } else {
                    state.remove(&key);
                }
"""


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact historical post-undo typed insertion changed")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Historical owner/undo/commitment inverse differs")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env, *, carry=False):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        marker = b"HIA_NODE_AUTH_CARRY_CASE actual-consumed-before-late-and-five-controls"
        test.assertEqual(result.stdout.count(marker), int(carry))
        prefix = b"HIA_NODE_REPLAY_CASE "
        return [line.partition(prefix)[2] for line in result.stdout.splitlines() if prefix in line]

    clean = {k: v for k, v in clean_env.items() if k != KEY and not k.startswith((obj.PREFIX, scalar.PREFIX))}
    expected = [b"legacy inactive-transfer-exact", b"authenticated inactive-transfer-exact"]
    expected.extend(f"typed-after-case-{i}".encode() for i in range(9))
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with (
            NativeModule(obj.SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as o,
            NativeModule(scalar.SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as s,
        ):
            env = {**clean, KEY: "1"}
            for spec, module in ((obj, o), (scalar, s)):
                env.update({
                    spec.PREFIX + "PYTHON": sys.executable,
                    spec.PREFIX + "WORKER": str(spec.WORKER),
                    spec.PREFIX + "IMAGE": str(module.library),
                    spec.PREFIX + "SHA": module.artifact_sha256,
                })
            test.assertEqual(readout(env, carry=True), expected)
            print(f"Original Node authenticated historical carry {backend}: genuine same-row "
                  "early/late identity, no repeat typed construction, five original visitor controls", flush=True)
            print(f"Original Node held historical after {backend}: two real inactive replay State "
                  f"observations, nine typed/fallback controls; object={o.artifact_sha256}, "
                  f"scalar={s.artifact_sha256}", flush=True)
