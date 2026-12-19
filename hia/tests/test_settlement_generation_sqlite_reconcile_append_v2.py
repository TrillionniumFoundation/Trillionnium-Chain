"""Reconcile an ambiguous durable write with read-only physical SQLite evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.generation_sqlite_append_transport import run_isolated
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_reopen_append_v2 import SOURCE as WRITE
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_reconcile_append_v2/reconcile.hepta"


class ReconcileGenerationAppendTests(unittest.TestCase):
    def test_physical_post_commit_ambiguity_absence_and_evolved_head(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-reopen-append-") as path:
            fixture = Path(path).resolve()
            (journal, rows, _, original_point), _ = original(fixture)
            bundle = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), bundle).run()
            provenance = Reader()
            check_provider(provenance.read, bundle, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)
            _, _, old = rows[1]
            _, payload, root = rows[2]

            def pins(seq, state, j=journal, cfg=CONFIG):
                return j + cfg + struct.pack("<Q", seq) + state

            append = pins(2, old) + struct.pack("<Q", 3) + root + struct.pack("<Q", len(payload)) + payload
            key = pins(3, root)

            def rewind(db):
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as sql:
                    sql.execute("DELETE FROM native_generation_events_v2 WHERE sequence=3")
                    sql.execute("UPDATE native_generation_meta_v2 SET sequence=2,root=?", (old,))
                sql.close()

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader, NativeModule(
                        WRITE, byte_exports=("f0",), backend=backend) as writer:

                    def invoke(module, db, pin):
                        request = {"reader": [str(module.library), module.artifact_sha256],
                                   "provider": [str(provider), digest], "directory": str(fixture),
                                   "database": str(db), "pins": pin.hex()}
                        execution = subprocess.run(
                            [sys.executable, "-B", "-m",
                             "hia.platform.generation_sqlite_reconcile_append_v2.fixture_host"],
                            cwd=ROOT, input=json.dumps(request), text=True, capture_output=True,
                            timeout=30, check=True)
                        self.assertEqual(execution.stderr, "")
                        return json.loads(execution.stdout)

                    def check(db, pin, expected, close=True):
                        before = hashlib.sha256(db.read_bytes()).digest()
                        result, trace = invoke(reader, db, pin)
                        trace = [tuple(row) for row in trace]
                        self.assertEqual(result, expected, trace)
                        self.assertEqual(trace[0], (1, 2, 0))
                        self.assertNotIn(10, {op for _, op, _ in trace})
                        if close:
                            self.assertEqual(trace[-1], (23, 3, 0))
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    for cut, expected in ((28, 1), (32, 0), (123, 0)):
                        db = fixture / f"{backend}-cut-{cut}.sqlite"
                        rewind(db)
                        prior = execute([probe, db]).stdout
                        status, output, events = run_isolated(
                            "reopen", writer, provider, digest, fixture, db, append, cut_after=cut)
                        self.assertEqual((status, output), (199, None), events)
                        self.assertEqual(events[-1][0], cut)
                        actual = prior if cut == 28 else original_point
                        self.assertEqual(execute([probe, db]).stdout, actual)
                        check(db, key, expected)
                        check(db, key, expected)  # read-only retries cannot duplicate the write
                        self.assertEqual(execute([probe, db]).stdout, actual)
                        if expected == 0:
                            check(db, pins(2, old), 1)  # a real later head, not absence/rollback
                            check(db, pins(3, bytes(32)), 1)
                            check(db, pins(3, root, cfg=b"\x02" + CONFIG[1:]), 100)
                            check(db, pins(3, root, j=bytes(32)), 100, close=False)
