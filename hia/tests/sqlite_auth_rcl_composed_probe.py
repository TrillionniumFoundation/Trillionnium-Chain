"""One original Auth owner composes all three separately sealed RCL1 checks."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import sqlite_auth_cancelled_rcl_probe as cancelled
from hia.tests import sqlite_auth_pending_rcl_probe as pending
from hia.tests import sqlite_auth_terminal_rcl_probe as terminal

DRIVER = Path(__file__).with_name("rust_sqlite_auth_rcl_composed.rs")
SELECT = "store::reorg_cancellation::tests::private_native_auth_all_rcl_cold_composition_matches_original"
ARM = "TRNM_TEST_NODE_RCL_COMPOSED"
PREFIXES = (pending.PREFIX, cancelled.PREFIX, terminal.PREFIX)
MARKER = b"HIA_AUTH_RCL_COMPOSED cancelled-post-detach-original-cold-later-terminal"


def verify(test, workspace, binary, env):
    def run(options):
        checked = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                 cwd=workspace, env=options, capture_output=True, timeout=70)
        test.assertEqual(checked.returncode, 0, (checked.stdout + checked.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", checked.stdout)
        test.assertEqual(checked.stderr, b"")
        # libtest shares the first stdout line with its exact test name.
        prefix = b"test " + SELECT.encode("ascii") + b" ... "
        test.assertEqual(sum(line in (MARKER, prefix + MARKER)
                             for line in checked.stdout.splitlines()), 1)

    clean = {k: v for k,v in env.items() if k != ARM and not k.startswith(PREFIXES)}
    run(clean)
    for backend in ("direct", "selfhost"):
        with NativeModule(terminal.SOURCE, backend=backend, byte_exports=("f0",)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            values = {"PYTHON": sys.executable, "WORKER": str(terminal.WORKER),
                      "IMAGE": str(native.library), "SHA": native.artifact_sha256}
            armed = {**clean, ARM: "1", **{prefix+k:v for prefix in PREFIXES for k,v in values.items()}}
            run(armed)
            print(f"Original Auth all three same-owner RCL1 {backend}: genuine cancelled post-detach, "
                  "original owner cold recovery, later ordinary competing fork and second cold reopen; "
                  f"image={native.artifact_sha256}", flush=True)
