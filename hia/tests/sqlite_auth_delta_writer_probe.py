"""Held test-only Record delta_root producer on original authenticated SQLite."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests.sqlite_auth_delta_root_probe import SOURCE

TEST = Path(__file__).with_name("rust_sqlite_auth_delta_writer_test.rs")
OVERLAY = Path(__file__).with_name("rust_sqlite_auth_delta_writer_overlay.rs")
WORKER = Path(__file__).with_name("sqlite_auth_delta_writer_worker.py")
PREFIX = "TRNM_TEST_NODE_ADR_WRITER_"
SELECT = "store::native_ancestry_tests::private_native_auth_record_delta_root_drives_original_writer"
FALLBACK = "store::native_authenticated::private_auth_writer_root_whole_original_fallback"
FIELD = b"        delta_root: delta_root_with_progress(&rows, progress)?,\n"
HELD_FIELD = b"""        #[cfg(test)]
        delta_root: adra_writer::root(&rows, progress)?,
        #[cfg(not(test))]
        delta_root: delta_root_with_progress(&rows, progress)?,
"""
LEAF = b"""    fn leaf(&self, row: &Delta) -> Result<Hash> {
        let encoded = canonical(row)?;
        Ok(hash(
            b"native-authenticated-deltas-v1-leaf",
            &[&(self.count as u64).to_le_bytes(), &encoded],
        ))
    }
"""
HELD_LEAF = b"""    fn leaf(&self, row: &Delta) -> Result<Hash> {
        let encoded = canonical(row)?;
        Ok(self.leaf_encoded(&encoded))
    }
    fn leaf_encoded(&self, encoded: &[u8]) -> Hash {
        hash(
            b"native-authenticated-deltas-v1-leaf",
            &[&(self.count as u64).to_le_bytes(), encoded],
        )
    }
"""


def instrument_auth(raw):
    swaps = [(FIELD, HELD_FIELD), (LEAF, HELD_LEAF)]
    changed = raw
    for before, after in swaps:
        if changed.count(before) != 1 or after in changed:
            raise ValueError("Original Auth write-only delta root overlay anchor differs")
        changed = changed.replace(before, after)
    suffix = b"\n" + OVERLAY.read_bytes()
    changed += suffix
    check = changed.removesuffix(suffix)
    for before,after in reversed(swaps):
        if check.count(after) != 1:
            raise ValueError("Auth write-only delta root overlay not unique")
        check = check.replace(after, before)
    if check != raw:
        raise ValueError("Original Auth delta root overlay inverse differs")
    return changed


def verify(test, workspace, binary, env):
    def run(name, options):
        p = subprocess.run([binary, "--exact", name, "--nocapture", "--test-threads=1"],
                           cwd=workspace, env=options, capture_output=True, timeout=70)
        test.assertEqual(p.returncode, 0, (p.stdout + p.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", p.stdout)
        test.assertEqual(p.stderr, b"")
        marker = b"HIA_AUTH_ADR_WRITER "
        return [line.partition(marker)[2] for line in p.stdout.splitlines() if marker in line]

    clean = {k:v for k,v in env.items() if not k.startswith(PREFIX)}
    expected = [b"exact-durable-record-early-late-cancel-cold"]
    test.assertEqual(run(FALLBACK,clean), [])
    test.assertEqual(run(SELECT,clean),expected)
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
            expected_exports = {"f0", "tr_sha_rotr"} if backend == "direct" else {"f0"}
            test.assertEqual(native.exports, frozenset(expected_exports))
            armed = {**clean, PREFIX+"PYTHON":sys.executable, PREFIX+"WORKER":str(WORKER),
                     PREFIX+"IMAGE":str(native.library), PREFIX+"SHA":native.artifact_sha256}
            test.assertEqual(run(SELECT,armed),expected)
            wrong = {**armed, PREFIX+"SHA":"0"*64, PREFIX+"BAD_PIN":"1"}
            test.assertEqual(run(SELECT,wrong),[b"bad-pin-rollback-cold-original-retry"])
            print(f"Original Auth Record root writer {backend}: actual admission, first/final original "
                  f"cancellation, cold independent verification and pin rollback; image={native.artifact_sha256}",
                  flush=True)
