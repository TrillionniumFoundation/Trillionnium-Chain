"""Physically compare the HIA qualification CAS with the original SQLite owner."""
from functools import partial
import hashlib
from pathlib import Path
import shutil
import sqlite3
import struct
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.tests.generation_sqlite_append_transport import run_isolated
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_event_root_v2 import expected, raw_event
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_journal_append_v2 import frame
from hia.tests.test_settlement_generation_sqlite_observation_v2 import (
    CONFIG, ROOT, provider_dependencies,
)
from hia.tests.test_task_operation_binding_v2 import execute

run_native = partial(run_isolated, "reopen")

SOURCE = ROOT / "hia/platform/generation_sqlite_reopen_append_v2/append.hepta"
APPEND = ROOT / "hia/src/service_settlement/generation_journal_append_v2.hepta"
class GenerationSqliteReopenAppendV2Tests(unittest.TestCase):
    def test_fresh_physical_cold_reopen_before_success(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-reopen-append-") as path:
            fixture = Path(path).resolve()
            original_rows = original(fixture)
            provider_folder = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), provider_folder).run()
            provenance = Reader()
            check_provider(provenance.read, provider_folder, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            self.assertEqual(hashlib.sha256(provider.read_bytes()).hexdigest(), digest)
            probe = cold_probe(fixture)
            jid, rows, _, point = original_rows[0]
            old = rows[1][2]
            _, payload, proposed = rows[2]

            def rewind(name):
                db = fixture / name
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as sql:
                    sql.execute("DELETE FROM native_generation_events_v2 WHERE sequence=3")
                    sql.execute("UPDATE native_generation_meta_v2 SET sequence=2,root=?", (old,))
                sql.close()
                return db

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as module, NativeModule(
                        APPEND, byte_exports=("f0",), backend=backend) as producer:
                    candidate = producer.call("f0", [
                        frame(jid, old, 2, 16, payload), bytes(80), bytes(1328),
                    ]).require_returned()
                    self.assertEqual(candidate.value, 0)
                    fields = candidate.arguments[1]
                    self.assertEqual(fields[48:80], proposed)
                    raw = jid + CONFIG + fields + struct.pack("<Q", len(payload)) + payload
                    invalid_path = module.call("f0", [
                        raw + b"before\0after", bytes(65536), bytes(65536),
                    ]).require_returned()
                    self.assertEqual((invalid_path.value, invalid_path.arguments[1]),
                                     (100, bytes(65536)))
                    for cut in (None, 20, 28, 32, 34, 101, 123):
                        db = rewind(f"{backend}-{cut}.sqlite")
                        before = execute([probe, db]).stdout
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, db, raw, cut_after=cut)
                        self.assertEqual(status, 0 if cut is None else 199, transcript)
                        self.assertEqual([row[:2] for row in transcript[:5]],
                                         [(40, 15), (41, 15), (42, 15), (43, 15), (1, 2)])
                        self.assertEqual(output, fields[40:] if cut is None else None)
                        if cut in (None, 101, 123):
                            ops = [row[:2] for row in transcript]
                            self.assertEqual(ops[ops.index((34, 3)) + 1], (101, 2))
                        if cut in (None, 123):
                            self.assertEqual(transcript[-1], (123, 3, 0))
                        expected_point = point if cut in (None, 32, 34, 101, 123) else before
                        self.assertEqual(execute([probe, db]).stdout, expected_point)
                    rewind_db = rewind(f"{backend}-rewound-after-close.sqlite")
                    earlier = execute([probe, rewind_db]).stdout
                    status, output, transcript = run_native(
                        module, provider, digest, fixture, rewind_db, raw, perturb_after_close="rewind")
                    self.assertEqual((status, output), (100, None))
                    ops = [row[:2] for row in transcript]
                    self.assertEqual(ops[ops.index((34, 3)) + 1], (101, 2))
                    self.assertEqual(transcript[-1], (123, 3, 0))
                    self.assertEqual(execute([probe, rewind_db]).stdout, earlier)
                    for changed in ("root", "configuration", "identity"):
                        changed_db = rewind(f"{backend}-{changed}-after-close.sqlite")
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, changed_db, raw,
                            perturb_after_close=changed)
                        self.assertEqual((status, output), (100, None))
                        self.assertIn((101, 2, 0), transcript)
                        self.assertEqual(transcript[-1][:2],
                                         (111, 8) if changed == "identity" else (123, 3))


                    for i, suffix in enumerate(("", "-journal", "-wal", "-shm")):
                        blocked = fixture / f"{backend}-blocked-{i}.sqlite"
                        if suffix:
                            rewind(blocked.name)
                            before_bytes = blocked.read_bytes()
                        link = Path(str(blocked) + suffix)
                        link.symlink_to(fixture / "no-target")
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, blocked, raw)
                        self.assertEqual((status, output), (100, None))
                        self.assertEqual([row[:2] for row in transcript],
                                         [(40 + k, 15) for k in range(i+1)])
                        self.assertTrue(link.is_symlink())
                        if suffix:
                            self.assertEqual(blocked.read_bytes(), before_bytes)

                    db = rewind(f"{backend}-wrong.sqlite")
                    before = execute([probe, db]).stdout
                    for bad_at in (0, 32, 140):
                        bad = raw[:bad_at] + bytes([raw[bad_at] ^ 1]) + raw[bad_at+1:]
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, db, bad)
                        self.assertEqual((status, output), (100, None), transcript)
                        self.assertEqual(transcript[-1][0] if transcript else None, 13 if bad_at == 32 else None)
                        self.assertEqual(execute([probe, db]).stdout, before)

                    for bad in (
                            raw[:180] + bytes([raw[180] ^ 1]) + raw[181:],
                            raw[:220] + bytes([payload[0] ^ 1]) + payload[1:],
                            raw[:180] + expected(raw_event(jid, old, 3, b"\xff" + payload[1:]))
                            + raw[212:220] + b"\xff" + payload[1:]):
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, db, bad)
                        self.assertEqual((status, output, transcript), (100, None, []))
                        self.assertEqual(execute([probe, db]).stdout, before)

                    # A syntactically valid, internally consistent candidate
                    # with the wrong prior root must still reach and fail the
                    # physical metadata check, never INSERT.
                    wrong_prior = bytes([old[0] ^ 1]) + old[1:]
                    wrong_next = expected(raw_event(jid, wrong_prior, 3, payload))
                    wrong = raw[:140] + wrong_prior + raw[172:180] + wrong_next + raw[212:]
                    status, output, transcript = run_native(
                        module, provider, digest, fixture, db, wrong)
                    self.assertEqual((status, output), (100, None))
                    self.assertEqual(transcript[-1][0], 13)
                    self.assertEqual(execute([probe, db]).stdout, before)
