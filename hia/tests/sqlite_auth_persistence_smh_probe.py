"""Exactly one live held owner drives the original Auth admission cursor."""
from pathlib import Path
import subprocess
import sys
from hia.tests.native_support import NativeModule
from hia.tests import sqlite_admission_delta_encode_probe as delta
from hia.tests import sqlite_admission_snapshot_encode_probe as snapshot
from hia.tests import sqlite_canonical_object_probe as archive

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/node/persistent_state_merge_head.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_auth_persistence_smh.rs")
WORKER = Path(__file__).with_name("sqlite_auth_persistence_smh_worker.py")
PREFIX = "TRNM_TEST_NODE_ADMISSION_SMH_"
SELECT = "store::native_ancestry_tests::private_native_auth_persistence_merge_heads_drive_original_sql"
ORIGINAL = b"""                for (index, entry) in state_merge::entries(&prior, &output.state).enumerate() {
                    progress(ExecutionProgress::PersistenceDelta { index })?;
"""
OVERLAY = b"""                #[cfg(test)]
                let held_entries = native_ancestry_tests::persistence_entries(
                    self.state_backend == StateBackend::AuthenticatedV1, &prior, &output.state, &progress,
                );
                #[cfg(not(test))]
                let held_entries = state_merge::entries(&prior, &output.state).enumerate();
                for held_entry in held_entries {
                    #[cfg(test)]
                    let entry = held_entry?;
                    #[cfg(not(test))]
                    let (index, entry) = held_entry;
                    #[cfg(not(test))]
                    progress(ExecutionProgress::PersistenceDelta { index })?;
"""


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact Auth owner persistence cursor boundary differs")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Exact original persistence scan and post-write owner did not restore")
    return changed


def verify(test, workspace, binary, env):
    def run(options):
        job = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                             cwd=workspace, env=options, capture_output=True, timeout=70)
        test.assertEqual(job.returncode, 0, (job.stdout + job.stderr).decode())
        test.assertIn(b"1 passed; 0 failed",job.stdout)
        test.assertEqual(job.stderr,b"")
        marker = b"HIA_AUTH_SMH_CASE "
        return [l.partition(marker)[2] for l in job.stdout.splitlines() if marker in l]

    clean = {k:v for k,v in env.items() if not k.startswith((PREFIX,delta.PREFIX,snapshot.PREFIX,archive.PREFIX))}
    expected = [b"actual-ordered-row-composition-staged-cancel-cold"]
    test.assertEqual(run(clean),expected)
    for backend in ("direct","selfhost"):
        with (
            NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as smh,
            NativeModule(delta.SOURCE, backend=backend, byte_exports=("f0",)) as jvt,
            NativeModule(archive.SOURCE, backend=backend, byte_exports=("f0",)) as sco,
        ):
            test.assertEqual(delta.SOURCE,snapshot.SOURCE)
            armed={**clean}
            for prefix,module,worker in [(PREFIX,smh,WORKER),(delta.PREFIX,jvt,delta.WORKER),
                (snapshot.PREFIX,jvt,snapshot.WORKER),(archive.PREFIX,sco,archive.WORKER)]:
                armed.update({prefix+"PYTHON":sys.executable,prefix+"WORKER":str(worker),
                              prefix+"IMAGE":str(module.library),prefix+"SHA":module.artifact_sha256})
            test.assertEqual(run(armed),expected)
            test.assertEqual(run({**armed,PREFIX+"BAD_PIN":"1",PREFIX+"SHA":"0"*64}),
                             [b"cancellation-before-pin-and-pin-rollback"])
            print(f"Original Auth full persistence cursor {backend}: actual SMH/row/snapshot/archive "
                  "composition, callback before carrier, later staged cancellation, cold parity; "
                  f"SMH={smh.artifact_sha256} JVT={jvt.artifact_sha256} SCO={sco.artifact_sha256}",flush=True)
