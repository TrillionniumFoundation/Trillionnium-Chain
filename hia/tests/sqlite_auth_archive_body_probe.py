"""Existing native SCO1 body consumed by original Auth archive account writer."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import sqlite_canonical_object_probe as obj

DRIVER = Path(__file__).with_name("rust_sqlite_auth_archive_body.rs")
ARCHIVE = "trillionnium/crates/trnm-pon-node/src/account_archive_prototype/native_store.rs"
SELECT = "store::native_ancestry_tests::private_native_auth_archive_account_bodies_drive_original_transaction"
BAD = "TRNM_TEST_NODE_AUTH_ARCHIVE_BAD_PIN"

STORE = b"#[cfg(test)]\nmod native_ancestry_tests {\n"
STORE_OVERLAY = b"""#[cfg(test)]
pub(crate) fn test_native_auth_archive_body(
    key: &str, bytes: &[u8],
) -> Result<Option<serde_json::Value>> {
    native_ancestry_tests::native_auth_archive_body(key, bytes)
}

""" + STORE

APPLY = b"    let accounts = native_store::apply(db, &parent_record.accounts, &rows, progress)?;\n"
APPLY_OVERLAY = b"""    #[cfg(test)]
    let accounts = super::native_ancestry_tests::auth_archive_original_apply(|| {
        native_store::apply(db, &parent_record.accounts, &rows, progress)
    })?;
    #[cfg(not(test))]
""" + APPLY

SAVED = b"""    save(db, &mut record)?;
    // Begin the readback epoch after the last account/record write, while the
"""
SAVED_OVERLAY = b"""    save(db, &mut record)?;
    #[cfg(test)]
    super::native_ancestry_tests::auth_archive_record_saved();
    // Begin the readback epoch after the last account/record write, while the
"""

BODY = b"""    let value =
        serde_json::from_slice(bytes).map_err(|error| Error::from(error).local_integrity())?;
    // Preserve the old empty-prefix result for callers outside apply_bounded.
"""
BODY_OVERLAY = b"""    #[cfg(test)]
    let value = match crate::store::test_native_auth_archive_body(key, bytes)? {
        Some(value) => value,
        None => serde_json::from_slice(bytes).map_err(|error| Error::from(error).local_integrity())?,
    };
    #[cfg(not(test))]
""" + BODY
TAIL = b"""/// Merge sorted changed leaves into the compressed parent tree. Every persisted
"""
TAIL_OVERLAY = b"""#[cfg(test)]
pub(crate) fn test_auth_archive_account_row(key: &str, bytes: &[u8]) -> Result<()> {
    account(key, bytes).map(|_| ())
}

""" + TAIL


def overlay(raw, pairs):
    changed = raw
    for original, private in pairs:
        if changed.count(original) != 1:
            raise ValueError("Expected exact original Auth account-body seam once")
        changed = changed.replace(original, private)
    restored = changed
    for original, private in reversed(pairs):
        if restored.count(private) != 1:
            raise ValueError("Expected exact inverse Auth body overlay once")
        restored = restored.replace(private, original)
    if restored != raw:
        raise ValueError("Original write/canonical scope not byte-restored")
    return changed


def instrument_store(raw):
    return overlay(raw, [(STORE, STORE_OVERLAY)])


def instrument_auth(raw):
    return overlay(raw, [(APPLY, APPLY_OVERLAY), (SAVED, SAVED_OVERLAY)])


def instrument_archive(raw):
    return overlay(raw, [(BODY, BODY_OVERLAY), (TAIL, TAIL_OVERLAY)])


def verify(test, workspace, binary, clean_env):
    def readout(env):
        job = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                             cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(job.returncode, 0, (job.stdout + job.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", job.stdout)
        test.assertEqual(job.stderr, b"")
        key = b"HIA_AUTH_ARCHIVE_CASE "
        return [line.partition(key)[2] for line in job.stdout.splitlines() if key in line]

    expected = [b"post-archive-write-cancel-cold", b"exact-archive-growth-and-competing-fork-cold",
                b"original-nested-fallback"]
    clean = {k: v for k,v in clean_env.items() if k != BAD and not k.startswith(obj.PREFIX)}
    test.assertEqual(readout(clean), expected)
    for backend in ("direct", "selfhost"):
        with NativeModule(obj.SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            fields = {"PYTHON": sys.executable, "WORKER": str(obj.WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{obj.PREFIX + k: v for k,v in fields.items()}}
            test.assertEqual(readout(env), expected)
            test.assertEqual(readout({**env, obj.PREFIX+"SHA": "0"*64, BAD: "1"}),
                             [b"pin-refused-no-durable-node"])
            print(f"Original authenticated archive account body {backend}: acquired after/before exact, "
                  "original tree and cold fork, genuine post-write cancellation, typed fallback, "
                  f"wrong pin; image={native.artifact_sha256}", flush=True)
