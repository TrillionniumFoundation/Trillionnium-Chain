"""Original Auth same-transaction read-only broker, no runtime carrier claim."""
from pathlib import Path
import subprocess

TEST = Path(__file__).with_name("rust_sqlite_auth_borrowed_rows_test.rs")
OVERLAY = Path(__file__).with_name("rust_sqlite_auth_borrowed_rows_overlay.rs")
SELECT = "store::native_ancestry_tests::private_borrowed_auth_delta_scan_keeps_original_transaction"
ORIGINAL = b"    let rows = deltas_with_progress(db, block, progress)?;\n"
HELD = b"""    #[cfg(test)]
    let rows = borrowed_auth_rows::publish_scan(db, block, progress)?;
    #[cfg(not(test))]
    let rows = deltas_with_progress(db, block, progress)?;
"""


def instrument_auth(raw):
    if raw.count(ORIGINAL) != 1 or HELD in raw:
        raise ValueError("Original Auth fixed scan call-site differs")
    suffix = b"\n" + OVERLAY.read_bytes()
    changed = raw.replace(ORIGINAL, HELD) + suffix
    if changed.count(HELD) != 1 or changed.removesuffix(suffix).replace(HELD, ORIGINAL) != raw:
        raise ValueError("Original Auth borrowed scan overlay inverse differs")
    return changed


def verify(test, workspace, binary, env):
    result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                            cwd=workspace, env=env, capture_output=True, timeout=70)
    test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
    test.assertEqual(result.stderr,b"")
    test.assertIn(b"1 passed; 0 failed",result.stdout)
    marker = b"HIA_AUTH_BORROWED_ROWS "
    test.assertEqual([line.partition(marker)[2] for line in result.stdout.splitlines()
                      if marker in line],[b"staged-visible-passive-hidden-cancel-cold"])
