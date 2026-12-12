"""Prove native two-event SQLite atomicity against the locked original cold owner."""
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
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_reconcile_append_v2 import SOURCE as RECONCILE
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_batch_reopen_v2/append.hepta"


class GenerationSqliteBatchReopenTests(unittest.TestCase):
    def test_two_physical_appends_with_fresh_observer_before_result(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-batch-reopen-") as d:
            fixture = Path(d).resolve()
            (journal, rows, _, final_point), _ = original(fixture)
            out = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), out).run()
            provenance = Reader()
            check_provider(provenance.read, out, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)

            def candidate(old, next_row):
                seq, payload, root = next_row
                return (journal + CONFIG + struct.pack("<Q", seq-1) + old + struct.pack("<Q", seq)
                        + root + struct.pack("<Q", len(payload)) + payload)

            old = rows[0][2]
            first = candidate(old, rows[1])
            last = candidate(rows[1][2], rows[2])

            def rewind(db, count=1):
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as writer:
                    writer.execute("DELETE FROM native_generation_events_v2 WHERE sequence>?", (count,))
                    writer.execute("UPDATE native_generation_meta_v2 SET sequence=?,root=?",
                                   (count, rows[count-1][2] if count else bytes(32)))
                writer.close()

            def invoke(native, db, frames=(first, last), cut=None, perturb=None, invalid_reply_after=None):
                request = {"image": [str(native.library), native.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "cut_after": cut, "perturb": perturb,
                           "invalid_reply_after": invalid_reply_after,
                           "frames": [frame.hex() for frame in frames]}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_batch_reopen_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=40)
                self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                return json.loads(result.stdout)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader, NativeModule(
                        RECONCILE, byte_exports=("f0",), backend=backend) as reconciler:
                    def reconcile(db, seq, root, expected):
                        before = hashlib.sha256(db.read_bytes()).digest()
                        pins = journal + CONFIG + struct.pack("<Q", seq) + root
                        request = {"reader": [str(reconciler.library), reconciler.artifact_sha256],
                                   "provider": [str(provider), digest], "directory": str(fixture),
                                   "database": str(db), "pins": pins.hex()}
                        result = subprocess.run(
                            [sys.executable, "-B", "-m",
                             "hia.platform.generation_sqlite_reconcile_append_v2.fixture_host"],
                            cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=40)
                        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                        status, trace = json.loads(result.stdout)
                        self.assertEqual(status, expected, trace)
                        self.assertEqual((trace[0], trace[-1]), ([1, 2, 0], [23, 3, 0]))
                        self.assertNotIn(10, {op for _, op, _ in trace})
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    for cut in (20, 70, 28, 32, 34, 101, 123, None):
                        db = fixture / f"{backend}-cut-{cut}.sqlite"
                        rewind(db)
                        old_point = execute([probe, db]).stdout
                        status, body, trace, steps, observed = invoke(reader, db, cut=cut)
                        self.assertEqual(status, 0 if cut is None else 199, trace)
                        self.assertEqual(body, (struct.pack("<Q", 3) + rows[2][2]).hex() if cut is None else None)
                        held_phases = [20] if cut == 20 else [20, 70] if cut == 70 else [20, 70, 28]
                        self.assertEqual(observed, [[phase, 1, old.hex(), 1] for phase in held_phases])
                        opens = [(p, op) for p, op, _ in trace if op == 2]
                        self.assertEqual(opens, [(1, 2), (101, 2)] if cut in (101, 123, None) else [(1, 2)])
                        if len(opens) > 1:
                            ops = [(p, op) for p, op, _ in trace]
                            self.assertEqual(ops[ops.index((34, 3)) + 1], (101, 2))
                        self.assertEqual(len({connection for phase, connection, _ in steps if phase < 100}), 1)
                        inserts = [phase for phase, _, stmt in steps if stmt.startswith("INSERT ")]
                        self.assertEqual(inserts, [16] if cut == 20 else [16, 66])
                        self.assertEqual(sum(stmt == "BEGIN IMMEDIATE" for _, _, stmt in steps), 1)
                        self.assertEqual(sum(stmt == "COMMIT" for phase, _, stmt in steps if phase < 100),
                                         1 if cut in (32, 34, 101, 123, None) else 0)
                        self.assertEqual(sum(stmt.startswith("UPDATE ") for _, _, stmt in steps),
                                         0 if cut in (20, 70) else 1)
                        self.assertEqual(trace[-1][0], cut if cut is not None else 123)
                        went_durable = cut in (32, 34, 101, 123, None)
                        current_point = execute([probe, db]).stdout
                        self.assertEqual(current_point, final_point if went_durable else old_point)
                        with sqlite3.connect(db) as check:
                            held = check.execute(
                                "SELECT sequence,payload,root FROM native_generation_events_v2 "
                                "ORDER BY sequence").fetchall()
                        check.close()
                        self.assertEqual(held, rows if went_durable else rows[:1])

                    for damaged in (28, 31, 32, 33, 34, 101, 123):
                        with self.subTest(malformed_reply_phase=damaged):
                            db = fixture / f"{backend}-damaged-{damaged}.sqlite"
                            rewind(db)
                            before = execute([probe, db]).stdout
                            status, body, trace, _, _ = invoke(reader, db, invalid_reply_after=damaged)
                            crossed = damaged >= 32
                            self.assertEqual((status, body), (106 if crossed else 100, None), trace)
                            self.assertEqual(trace[-1][0], damaged)
                            self.assertEqual(execute([probe, db]).stdout, final_point if crossed else before)
                            if damaged in (31, 32, 123):
                                for _ in range(2):
                                    reconcile(db, 3, rows[2][2], 0 if crossed else 1)
                                self.assertEqual(execute([probe, db]).stdout, final_point if crossed else before)

                    corrupt = fixture / f"{backend}-changed-root.sqlite"
                    rewind(corrupt)
                    status, body, trace, _, _ = invoke(reader, corrupt, perturb="root")
                    self.assertEqual((status, body, trace[-1]), (106, None, [123, 3, 0]))
                    with sqlite3.connect(corrupt) as con:
                        state = con.execute(
                            "SELECT sequence,root FROM native_generation_meta_v2 WHERE singleton=1").fetchone()
                    con.close()
                    self.assertEqual(state, (3, bytes(32)))

                    evolved = fixture / f"{backend}-evolved.sqlite"
                    rewind(evolved, count=0)
                    first_two = candidate(bytes(32), rows[0]), candidate(rows[0][2], rows[1])
                    status, body, trace, _, _ = invoke(
                        reader, evolved, frames=first_two,
                        perturb=[rows[2][1].hex(), rows[2][2].hex()])
                    self.assertEqual((status, body, trace[-1]), (106, None, [123, 3, 0]))
                    self.assertEqual(execute([probe, evolved]).stdout, final_point)
                    reconcile(evolved, 2, rows[1][2], 1)
                    reconcile(evolved, 3, rows[2][2], 0)
                    self.assertEqual(execute([probe, evolved]).stdout, final_point)
