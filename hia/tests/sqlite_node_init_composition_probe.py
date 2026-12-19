"""Read back one actual composed run without re-running separate stock builds."""
from pathlib import Path
import subprocess

from hia.tests import sqlite_node_init_dir_sync_probe as dirsync
from hia.tests import sqlite_node_init_marker_probe as marker
from hia.tests import sqlite_node_init_marker_write_probe as writer

DRIVER = Path(__file__).with_name("rust_sqlite_node_init_composition.rs")
SELECT = "store::native_ancestry_tests::private_composed_native_marker_lifecycle_preserves_original_context_and_commit"
LATE = "store::native_ancestry_tests::private_composed_native_marker_recovers_after_original_committed_return"


def plan(workspace, binary, marker_images, writer_images, dirsync_images, test):
    def run(stock, encoder_env):
        env = {**encoder_env,marker.KEY:str(marker_images[stock]),
               writer.KEY:str(writer_images[stock]),dirsync.KEY:str(dirsync_images[stock])}
        def replay(selector):
            result = subprocess.run([binary,"--exact",selector,"--nocapture","--test-threads=1"],
                                    cwd=workspace,env=env,capture_output=True,timeout=45)
            test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
            test.assertIn(b"1 passed; 0 failed",result.stdout)
            test.assertEqual(result.stderr,b"")
            prefix = f"test {selector} ... ".encode()
            rows = [x.removeprefix(prefix) for x in result.stdout.splitlines()]
            tags = []
            for x in rows:
                if x.startswith(b"HIA_INIT_ENCODE_SOURCE "):
                    test.assertRegex(x,rb"^HIA_INIT_ENCODE_SOURCE [0-9a-f]{64}$")
                    tags.append(b"ENCODE")
                elif x.startswith((b"HIA_INIT_WRITE_",b"HIA_INIT_DIR_",b"HIA_INIT_MARKER_",b"HIA_COMPOSE_")):
                    tags.append(x)
            return tags
        ordered = [b"ENCODE",b"HIA_INIT_WRITE_HELD_SYNCED",b"HIA_INIT_DIR_SYNC 1 1",b"HIA_COMPOSE_INTENT",
                   b"ENCODE",b"HIA_INIT_MARKER_PREFIX 234",b"HIA_COMPOSE_REFUSED_BEFORE_SQLITE",
                   b"ENCODE",b"HIA_INIT_MARKER_PREFIX 234",b"HIA_COMPOSE_COMMITTED_MARKER_STILL_PRESENT",
                   b"HIA_INIT_DIR_SYNC 2 0",b"HIA_COMPOSE_RECOVERED",b"ENCODE",b"HIA_COMPOSE_REOPENED"]
        test.assertEqual(replay(SELECT),ordered+[b"HIA_COMPOSE_PROFILE legacy"]+
                         ordered+[b"HIA_COMPOSE_PROFILE authenticated"])
        late = [b"ENCODE",b"HIA_INIT_WRITE_HELD_SYNCED",b"HIA_INIT_DIR_SYNC 1 1",
                b"HIA_INIT_MARKER_PREFIX 234",b"HIA_COMPOSE_LATE_RETURN",b"HIA_COMPOSE_LATE_SQLITE_COMMITTED",
                b"ENCODE",b"HIA_INIT_MARKER_PREFIX 234",b"HIA_COMPOSE_LATE_WRONG_CONTEXT",
                b"ENCODE",b"HIA_INIT_MARKER_PREFIX 234",b"HIA_INIT_DIR_SYNC 2 0",
                b"HIA_COMPOSE_LATE_RECOVERED",b"ENCODE",b"HIA_COMPOSE_LATE_REOPENED"]
        test.assertEqual(replay(LATE),late+[b"HIA_COMPOSE_LATE_PROFILE legacy"]+
                         late+[b"HIA_COMPOSE_LATE_PROFILE authenticated"])
        print(f"Original Node composed native marker {stock}: precommit context refusal and actual postcommit return/recovery",
              flush=True)
    return run
