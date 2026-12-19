"""Real locked SQLite append recovery and historical nonpublication checks."""
from contextlib import closing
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
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_batch_reopen_v2 import SOURCE as BATCH
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_reconcile_history_v2/reconcile.hepta"


class GenerationSqliteReconcileHistoryTests(unittest.TestCase):
    def test_exact_historical_roots_survive_lost_ack_not_corrupt_suffix(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-batch-reopen-history-") as name:
            fixture = Path(name).resolve()
            journals = original(fixture)
            provider = ProviderBuild(provider_dependencies(), fixture / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)

            def call(profile, request):
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform." + profile + ".fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=40)
                self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                return json.loads(result.stdout)

            common = {"provider": [str(provider), digest], "directory": str(fixture)}
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as read, NativeModule(
                        BATCH, byte_exports=("f0",), backend=backend) as write:
                    for index, (journal, rows, _, final_point) in enumerate(journals, 1):
                        with self.subTest(backend=backend, journal=index):
                            original_db = fixture / f"events-{index}.sqlite"

                            def pins(seq, root, cfg=CONFIG, jid=journal):
                                return jid + cfg + struct.pack("<Q", seq) + root

                            def check(db, pin, expected, *, short=False, rewind=False):
                                before = hashlib.sha256(db.read_bytes()).digest()
                                result = call("generation_sqlite_reconcile_history_v2", {
                                    **common, "reader": [str(read.library), read.artifact_sha256],
                                    "database": str(db), "pins": pin.hex(),
                                    "short_close_reply": short, "rewind_fixture": rewind,
                                })
                                trace = result["transcript"]
                                self.assertEqual(result["status"], expected, trace)
                                self.assertEqual(result["changed"], rewind)
                                self.assertNotIn(10, [item[1] for item in trace])
                                if trace:
                                    self.assertEqual(trace[0], [1, 2, 24, 0])
                                if expected in (0, 1, 2) or short:
                                    self.assertEqual(trace[-1], [23, 3, 24, 0])
                                    self.assertEqual(result["released"], 0)
                                if not rewind:
                                    self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)
                                return trace

                            def new_copy(directory, suffix):
                                db = directory / f"{backend}-{index}-{suffix}.sqlite"
                                shutil.copyfile(original_db, db)
                                return db

                            db = new_copy(fixture, "ambiguous")
                            with closing(sqlite3.connect(db)) as con, con:
                                con.execute("DELETE FROM native_generation_events_v2 WHERE sequence>1")
                                con.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?", (rows[0][2],))
                            before_write = execute([probe, db]).stdout
                            # A not-yet-present historical or future root doesn't authorize retry.
                            check(db, pins(2, rows[1][2]), 1)
                            self.assertEqual(execute([probe, db]).stdout, before_write)

                            frames = [(pins(seq-1, rows[seq-2][2]) + struct.pack("<Q", seq)
                                       + root + struct.pack("<Q", len(payload)) + payload).hex()
                                      for seq, payload, root in rows[1:]]
                            status, body, trace, _, _ = call("generation_sqlite_batch_reopen_v2", {
                                **common, "image": [str(write.library), write.artifact_sha256],
                                "database": str(db),
                                "cut_after": 123, "perturb": None, "frames": frames,
                            })
                            self.assertEqual((status, body, trace[-1]), (199, None, [123, 3, 0]))
                            # The original reader confirms the exact durable recovered
                            # state on the same path touched by the HIA writer.
                            self.assertEqual(execute([probe, db]).stdout, final_point)
                            for seq, payload, root in rows:
                                check(db, pins(seq, root), 0 if seq == 3 else 2)
                            check(db, pins(2, rows[0][2]), 1)
                            check(db, pins(4, rows[2][2]), 1)
                            check(db, pins(2, rows[1][2], cfg=b"\x02" + CONFIG[1:]), 100)
                            check(db, pins(2, rows[1][2], jid=bytes(32)), 100)
                            for invalid in (0, 1 << 63):
                                self.assertEqual(check(db, pins(invalid, rows[1][2]), 100), [])
                            check(db, pins(2, rows[1][2]), 100, short=True)
                            self.assertEqual(execute([probe, db]).stdout, final_point)

                            damaged = new_copy(fixture, "damaged")
                            with closing(sqlite3.connect(damaged)) as con, con:
                                payload = rows[2][1]
                                con.execute("UPDATE native_generation_events_v2 SET payload=? WHERE sequence=3",
                                            (payload[:-1] + bytes([payload[-1] ^ 1]),))
                            trace = check(damaged, pins(2, rows[1][2]), 100)
                            self.assertEqual(trace[-1][0], 17)
                            self.assertEqual(sum(row[0] == 17 for row in trace), 3)
                            self.assertNotEqual(subprocess.run([probe, damaged], capture_output=True).returncode, 0)

                            changing = new_copy(fixture, "cold-wal-cut")
                            with closing(sqlite3.connect(changing)) as con:
                                self.assertEqual(con.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                            check(changing, pins(2, rows[1][2]), 2, rewind=True)
                            check(changing, pins(2, rows[1][2]), 0)
                            check(changing, pins(3, rows[2][2]), 1)
                            self.assertNotEqual(execute([probe, changing]).stdout, final_point)
