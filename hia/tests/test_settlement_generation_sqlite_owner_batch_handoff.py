"""Two independent HIA owners advance one physical original-format journal."""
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
from hia.tests.test_settlement_generation_sqlite_batch_reopen_v2 import SOURCE
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY
from hia.tests.test_task_operation_binding_v2 import execute


def physical(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
        mode = con.execute("PRAGMA journal_mode").fetchone()
        meta = con.execute(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchone()
        rows = con.execute(
            "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall()
    return mode, meta, rows


class GenerationSqliteOwnerBatchHandoffTests(unittest.TestCase):
    def invoke(self, module, request):
        result = subprocess.run([sys.executable, "-B", "-m", module], cwd=ROOT,
                                input=json.dumps(request), text=True, capture_output=True, timeout=45)
        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
        return json.loads(result.stdout)

    def test_owner_v4_publishes_prefix_then_batch_cold_reopens_same_journal(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-batch-handoff-") as d:
            fixture = Path(d).resolve()
            journals = original(fixture)
            provider = ProviderBuild(provider_dependencies(), fixture / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)

            for backend in ("direct", "selfhost"):
                with LinkedOwner(backend, provider.parent) as owner, NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as batch:
                    for index, (journal, rows, _, final_point) in enumerate(journals, 1):
                        with self.subTest(backend=backend, journal=index):
                            db = fixture / f"handoff-{backend}-{index}.sqlite"
                            shutil.copyfile(fixture / f"events-{index}.sqlite", db)
                            with closing(sqlite3.connect(db)) as con:
                                self.assertEqual(con.execute("PRAGMA journal_mode=DELETE").fetchone(),
                                                 ("delete",))
                                with con:
                                    con.execute("DELETE FROM native_generation_events_v2")
                                    con.execute("UPDATE native_generation_meta_v2 SET sequence=0,root=zeroblob(32)")
                            self.assertEqual(physical(db), (("delete",), (journal, CONFIG, 0, bytes(32)), []))

                            def candidate(previous, row):
                                seq, payload, root = row
                                return (journal + CONFIG + struct.pack("<Q", seq - 1) + previous
                                        + struct.pack("<Q", seq) + root + struct.pack("<Q", len(payload))
                                        + payload).hex()

                            request = {"image": [str(batch.library), batch.artifact_sha256],
                                       "directory": str(fixture), "database": str(db),
                                       "provider": [str(provider), digest], "cut_after": None,
                                       "perturb": None, "frames": [candidate(rows[i-1][2], rows[i])
                                                                   for i in (1, 2)]}
                            before = physical(db)
                            rejected = self.invoke("hia.platform.generation_sqlite_batch_reopen_v2.fixture_host",
                                                   request)
                            self.assertEqual(rejected[:2], [100, None])
                            self.assertEqual(physical(db), before)

                            prefix = self.invoke("hia.platform.generation_sqlite_owner_v4.fixture_host",
                                                 {"image": [str(owner.library), owner.artifact_sha256],
                                                  "directory": str(fixture), "database": str(db),
                                                  "input": frame(journal, CONFIG, rows[0][1], db).hex()})
                            self.assertEqual(prefix, {"status": 0, "output": (
                                struct.pack("<Q", 1) + rows[0][2] + CANARY[40:]).hex()})
                            self.assertEqual(physical(db), (("wal",), (journal, CONFIG, 1, rows[0][2]), rows[:1]))

                            status, body, trace, steps, observed = self.invoke(
                                "hia.platform.generation_sqlite_batch_reopen_v2.fixture_host", request)
                            self.assertEqual((status, body), (0, (struct.pack("<Q", 3) + rows[2][2]).hex()))
                            self.assertEqual(observed, [[phase, 1, rows[0][2].hex(), 1]
                                                        for phase in (20, 70, 28)])
                            self.assertEqual([r for r in trace if r[1] == 2], [[1, 2, 0], [101, 2, 0]])
                            self.assertEqual(trace[-1], [123, 3, 0])
                            self.assertEqual([sql for phase, _, sql in steps if phase < 100].count("COMMIT"), 1)
                            settled = (("wal",), (journal, CONFIG, 3, rows[2][2]), rows)
                            self.assertEqual(physical(db), settled)
                            self.assertEqual(execute([probe, db]).stdout, final_point)

                            replay = self.invoke("hia.platform.generation_sqlite_batch_reopen_v2.fixture_host",
                                                 request)
                            self.assertEqual(replay[:2], [100, None])
                            self.assertEqual(physical(db), settled)
                            self.assertEqual(execute([probe, db]).stdout, final_point)
