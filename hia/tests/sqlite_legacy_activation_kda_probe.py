"""Original full Legacy activation consumes held bounded native KDA1 output."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/legacy_kv_delta_projection.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_legacy_activation_kda.rs")
WORKER = Path(__file__).with_name("sqlite_legacy_activation_kda_worker.py")
PREFIX = "TRNM_TEST_NODE_KDA_"
SELECT = "store::native_ancestry_tests::private_native_node_legacy_kda_actual_activation_matches_original"
ORIGINAL = b"""            let (expected, new) = if detach {
                (after, before)
            } else {
                (before, after)
            };
            let actual: Option<Vec<u8>> = read
                .query_row(params![slot, &key], |r| r.get(0))
                .optional()?;
            ensure(actual == expected, "UNDO_ROOT").map_err(Error::local_integrity)?;
"""
PARTS = ORIGINAL.splitlines(keepends=True)
OVERLAY = b"            #[cfg(not(test))]\n" + b"".join(PARTS[:5]) + b"".join(PARTS[5:8]) + b"""            #[cfg(test)]
            let new = native_ancestry_tests::native_legacy_activation_value(
                self.state_backend == StateBackend::Legacy, id, &key, detach, actual, before, after,
            )?;
            #[cfg(not(test))]
""" + PARTS[8]


POSTED = b"""            } else {
                ensure(delete.execute(params![slot, key])? == 1, "STORAGE_WRITE")
                    .map_err(Error::local_integrity)?;
            }
        }
        Ok(())
    }
    /// The read-only prefix of activation, also used by cold reconciliation.
"""
MARKER = b"""            #[cfg(test)]
            native_ancestry_tests::legacy_kda_actual_sql_posted();
"""
POSTED_OVERLAY = POSTED.replace(b"        }\n        Ok(())", MARKER + b"        }\n        Ok(())")

def instrument(raw):
    if raw.count(ORIGINAL) != 1 or raw.count(POSTED) != 1:
        raise ValueError("Exact original Legacy KV held input and UNDO_ROOT site differs")
    changed = raw.replace(ORIGINAL, OVERLAY).replace(POSTED, POSTED_OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL).replace(POSTED_OVERLAY, POSTED) != raw:
        raise ValueError("Original Legacy SQL/rollback/ownership source inverse differed")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env):
        job = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                             cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(job.returncode, 0, (job.stdout + job.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", job.stdout)
        test.assertEqual(job.stderr, b"")
        key = b"HIA_LEGACY_KDA_CASE "
        return [line.partition(key)[2] for line in job.stdout.splitlines() if key in line]

    expected = [b"fast-cancel-cold", b"competing-fork-original-posting"]
    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX + k: v for k, v in fields.items()}}
            test.assertEqual(readout(env), expected)
            test.assertEqual(readout({**env, PREFIX+"BAD_PIN": "1", PREFIX+"SHA": "0"*64}),
                             [b"incorrect-binding-no-publication"])
            print(f"Original Legacy real KDA1 {backend}: exact native write-posting then cooperative rollback, "
                  f"ordinary competing fork with both directions, cold parity, wrong-image refusal; "
                  f"image={native.artifact_sha256}", flush=True)
