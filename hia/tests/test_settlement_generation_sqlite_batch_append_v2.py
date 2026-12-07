"""Prove native two-event SQLite atomicity against the locked original cold owner."""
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
from hia.tests.test_settlement_generation_event_root_v2 import expected, original, raw_event
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_batch_append_v2/append.hepta"


class GenerationSqliteBatchAppendTests(unittest.TestCase):
    def test_two_physical_inserts_one_transaction_and_exact_cold_cut_parity(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-batch-append-") as d:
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
                                   (count, rows[count-1][2]))
                writer.close()

            def invoke(native, db, frames=(first, last), cut=None):
                request = {"image": [str(native.library), native.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "cut_after": cut,
                           "frames": [frame.hex() for frame in frames]}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_batch_append_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=40)
                self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                return json.loads(result.stdout)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for cut in (20, 70, 28, 32, None):
                        db = fixture / f"{backend}-cut-{cut}.sqlite"
                        rewind(db)
                        old_point = execute([probe, db]).stdout
                        status, body, trace, steps, observed = invoke(reader, db, cut=cut)
                        self.assertEqual(status, 0 if cut is None else 199, trace)
                        self.assertEqual(body, (struct.pack("<Q", 3) + rows[2][2]).hex() if cut is None else None)
                        held_phases = [20] if cut == 20 else [20, 70] if cut == 70 else [20, 70, 28]
                        self.assertEqual(observed, [[phase, 1, old.hex(), 1] for phase in held_phases])
                        self.assertEqual([(p, op) for p, op, _ in trace if op == 2], [(1, 2)])
                        self.assertEqual(len({connection for _, connection, _ in steps}), 1)
                        inserts = [phase for phase, _, stmt in steps if stmt.startswith("INSERT ")]
                        self.assertEqual(inserts, [16] if cut == 20 else [16, 66])
                        self.assertEqual(sum(stmt == "BEGIN IMMEDIATE" for _, _, stmt in steps), 1)
                        self.assertEqual(sum(stmt == "COMMIT" for _, _, stmt in steps),
                                         1 if cut in (32, None) else 0)
                        self.assertEqual(sum(stmt.startswith("UPDATE ") for _, _, stmt in steps),
                                         1 if cut in (28, 32, None) else 0)
                        self.assertEqual(trace[-1][0], cut if cut is not None else 34)
                        went_durable = cut in (32, None)
                        current_point = execute([probe, db]).stdout
                        self.assertEqual(current_point, final_point if went_durable else old_point)
                        with sqlite3.connect(db) as check:
                            held = check.execute(
                                "SELECT sequence,payload,root FROM native_generation_events_v2 "
                                "ORDER BY sequence").fetchall()
                        check.close()
                        self.assertEqual(held, rows if went_durable else rows[:1])

                    db = fixture / f"{backend}-invalid.sqlite"
                    rewind(db)
                    baseline = execute([probe, db]).stdout
                    wrong_mid = bytes([rows[1][2][0] ^ 1]) + rows[1][2][1:]
                    seq, data, _ = rows[2]
                    wrong_last = candidate(wrong_mid, (seq, data, expected(raw_event(journal, wrong_mid, seq, data))))
                    for frames in ((first, wrong_last), (last, first),
                                   (first, last[:180] + bytes(32) + last[212:])):
                        self.assertEqual(invoke(reader, db, frames=frames), [100, None, [], [], []])
                        self.assertEqual(execute([probe, db]).stdout, baseline)
                    # Pin mismatch against a valid independently observed newer old head.
                    rewind(db, count=2)
                    baseline = execute([probe, db]).stdout
                    result = invoke(reader, db)
                    self.assertEqual(result[:2], [100, None])
                    self.assertFalse(any(sql.startswith("INSERT ") for _, _, sql in result[3]))
                    self.assertEqual(execute([probe, db]).stdout, baseline)
