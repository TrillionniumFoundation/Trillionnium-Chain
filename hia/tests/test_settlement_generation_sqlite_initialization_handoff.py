"""Three actual native owner stages on one original-format SQLite pathname."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_owner_v4.build import LinkedOwner
from hia.platform.generation_sqlite_owner_v4.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_batch_reopen_v2 import SOURCE as BATCH
from hia.tests.test_settlement_generation_sqlite_initialize_v2 import SOURCE as INIT, empty_point
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY
from hia.tests.test_task_operation_binding_v2 import execute


def physical(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        meta = conn.execute(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchone()
        rows = conn.execute(
            "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall()
    return mode, meta, rows


class GenerationSqliteInitializationHandoffTests(unittest.TestCase):
    def test_native_empty_to_owner_first_event_and_atomic_batch_matches_original(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-batch-handoff-init-") as name:
            fixture = Path(name).resolve()
            provider = ProviderBuild(provider_dependencies(), fixture / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)

            def call(profile, image, path, **kwargs):
                request = {"image": [str(image.library), image.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(path), **kwargs}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform." + profile + ".fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=45)
                self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                return json.loads(result.stdout)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), LinkedOwner(backend, provider.parent) as owner, NativeModule(
                        INIT, byte_exports=("f0",), backend=backend) as prepare, NativeModule(
                        BATCH, byte_exports=("f0",), backend=backend) as batch:
                    oracle = fixture / f"{backend}-original"
                    oracle.mkdir(mode=0o700)
                    databases = []
                    for i in (1, 2):
                        db = fixture / f"{backend}-native-{i}.sqlite"
                        self.assertFalse(db.exists())
                        init = call("generation_sqlite_initialize_v2", prepare, db, config=CONFIG.hex())
                        self.assertEqual((init["status"], init["released"]), (0, 0), init)
                        self.assertEqual(init["trace"][-1], [10, 3, 24, 0])
                        jid = bytes.fromhex(init["output"])
                        self.assertFalse(any(db.with_name(db.name+suffix).exists()
                                             for suffix in ("-wal", "-shm", "-journal")))
                        # This is the only copy operation: clone the freshly native-
                        # initialized empty image for the unchanged independent Rust
                        # writer. The native side keeps advancing its original path.
                        shutil.copyfile(db, oracle / f"events-{i}.sqlite")
                        self.assertEqual(physical(db), ("wal", (jid, CONFIG, 0, bytes(32)), []))
                        self.assertEqual(execute([probe, db]).stdout, empty_point(jid))
                        databases.append((db, jid))
                    histories = original(oracle)

                    for (db, jid), (rust_jid, rows, _, rust_final) in zip(databases, histories, strict=True):
                        self.assertEqual(rust_jid, jid)
                        prefix = call("generation_sqlite_owner_v4", owner, db,
                                      input=frame(jid, CONFIG, rows[0][1], db).hex())
                        self.assertEqual(prefix, {"status": 0, "output":
                                                  (struct.pack("<Q", 1) + rows[0][2] + CANARY[40:]).hex()})
                        self.assertEqual(physical(db), ("wal", (jid, CONFIG, 1, rows[0][2]), rows[:1]))
                        frames = [(jid + CONFIG + struct.pack("<Q", sequence - 1) + rows[sequence - 2][2]
                                   + struct.pack("<Q", sequence) + root + struct.pack("<Q", len(payload))
                                   + payload).hex() for sequence, payload, root in rows[1:]]
                        args = {"frames": frames, "cut_after": None, "perturb": None}
                        status, body, trace, steps, observed = call(
                            "generation_sqlite_batch_reopen_v2", batch, db, **args)
                        self.assertEqual((status, body, trace[-1]),
                                         (0, (struct.pack("<Q", 3) + rows[-1][2]).hex(), [123, 3, 0]))
                        self.assertEqual([row for row in trace if row[1] == 2], [[1, 2, 0], [101, 2, 0]])
                        self.assertEqual([sql for phase, _, sql in steps if phase < 100].count("COMMIT"), 1)
                        self.assertEqual(observed, [[p, 1, rows[0][2].hex(), 1] for p in (20, 70, 28)])
                        live = physical(db)
                        self.assertEqual(live, ("wal", (jid, CONFIG, 3, rows[-1][2]), rows))
                        self.assertEqual(execute([probe, db]).stdout, rust_final)
                        self.assertEqual(physical(db), live)
                        self.assertEqual(call("generation_sqlite_batch_reopen_v2", batch, db, **args)[:2],
                                         [100, None])
                        refused = call("generation_sqlite_initialize_v2", prepare, db, config=CONFIG.hex())
                        self.assertEqual((refused["status"], refused["output"]), (100, None))
                        self.assertEqual(physical(db), live)
