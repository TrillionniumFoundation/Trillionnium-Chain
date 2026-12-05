"""Cold original Auth snapshot decoder/materializer a pinned pair of stock kernels."""
from pathlib import Path
import re
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

PARSER = fixed.ROOT / "hia/platform/node_owner/json_value.hepta"
ENCODER = fixed.ROOT / "hia/src/state/json_value.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_cold_snapshot_decode.rs")
WORKER = Path(__file__).with_name("sqlite_cold_snapshot_decode_worker.py")
PREFIX = "TRNM_TEST_NODE_COLD_SNAPSHOT_"
SELECT = "store::native_ancestry_tests::private_native_node_cold_snapshot_state_matches_original"
ORIGINAL = b"""                let state: State = serde_json::from_slice(&bytes)
                    .map_err(|error| Error::from(error).local_integrity())?;
                ensure(canonical(&state)? == bytes, "STATE_BYTES")
                    .map_err(Error::local_integrity)?;
                continuity_v1::check_state(&state, row.height, &self.settings.app)
"""
OVERLAY = b"""                #[cfg(test)]
                let state = native_ancestry_tests::native_cold_snapshot_state(
                    &bytes, self.state_backend == StateBackend::AuthenticatedV1,
                )?;
                #[cfg(not(test))]
                let state = (|| -> Result<State> {
""" + b"".join(b"    " + line for line in ORIGINAL.splitlines(keepends=True)[:-1]) + b"""                    Ok(state)
                })()?;
""" + ORIGINAL.splitlines(keepends=True)[-1]


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact original cold snapshot canonical State anchor differs")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original cold State/full canonical/root path inverse differs")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env, *, typed=False):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        trace = re.findall(rb"(?m)HIA_COLD_SNAPSHOT_BYTES retained ([0-9]+) ([0-9a-f]{64})$", result.stdout)
        test.assertEqual(len(trace), int(typed))
        if trace:
            size, digest = trace[0]
            test.assertTrue(2 <= int(size) <= 8192)
            print(f"Original cold inactive snapshot BLOB: {int(size)} bytes, identity={digest.decode()}", flush=True)
        prefix = b"HIA_COLD_SNAPSHOT_CASE "
        return [line.partition(prefix)[2] for line in result.stdout.splitlines() if prefix in line]

    expected = [b"inactive-retained-full-state", b"active-no-snapshot-hook", b"expired-first-original-replay"]
    expected += [f"typed-{i}".encode() for i in range(9)]
    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with (
            NativeModule(PARSER, backend=backend, byte_exports=("f0",)) as parser,
            NativeModule(ENCODER, backend=backend, byte_exports=("f0",)) as encoder,
        ):
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "PARSER": str(parser.library),
                      "PARSER_SHA": parser.artifact_sha256, "ENCODER": str(encoder.library),
                      "ENCODER_SHA": encoder.artifact_sha256}
            env = {**clean, **{PREFIX+k: v for k,v in fields.items()}}
            test.assertEqual(readout(env, typed=True), expected)
            for image in ("PARSER_SHA", "ENCODER_SHA"):
                test.assertEqual(readout({**env, PREFIX+"BAD_PIN": "1", PREFIX+image: "0"*64}),
                                 [b"pin-failed-without-state"])
            print(f"Original Auth retained cold State {backend}: inactive retained, active bypass, expired replay, "
                  "nine original typed/fallback controls, both image pin failures; "
                  f"parser={parser.artifact_sha256} encoder={encoder.artifact_sha256}", flush=True)
