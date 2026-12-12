"""Defensive business admission on the actual newly bootstrapped SQLite owner."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.generation_sqlite_owner_v4.build import LinkedOwner
from hia.platform.generation_sqlite_owner_v4.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import expected
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_initialize_v2 import SOURCE as INIT, empty_point
from hia.tests.test_settlement_generation_sqlite_initialization_handoff import physical
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY
from hia.tests.test_settlement_generation_sqlite_owner_v4 import connection_reference
from hia.tests.test_task_operation_binding_v2 import execute

READ_END = (1, 19, 9, 24, 0)
TRACE_ROW = struct.Struct("<5Q")


class GenerationSqliteInitBusinessRefusalTests(unittest.TestCase):
    def observe_held_refusal(self, message, db, old):
        with tempfile.TemporaryFile() as trace:
            gate_read, gate_write = os.pipe()
            env = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_GHO_")}
            env.update(TRNM_GHO_TRACE_FD=str(trace.fileno()), TRNM_GHO_GATE_FD=str(gate_read),
                       TRNM_GHO_GATE_ACTION="1", TRNM_GHO_GATE_PHASE="19")
            proc = None
            try:
                proc = subprocess.Popen(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v4.fixture_host"],
                    cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    pass_fds=(trace.fileno(), gate_read))
                os.close(gate_read)
                gate_read = None
                proc.stdin.write(json.dumps(message).encode())
                proc.stdin.close()
                proc.stdin = None
                boundary = time.monotonic() + 15
                while True:
                    raw = os.pread(trace.fileno(), 65536, 0)
                    rows = list(TRACE_ROW.iter_unpack(raw[:len(raw)//TRACE_ROW.size*TRACE_ROW.size]))
                    if READ_END in rows:
                        break
                    self.assertIsNone(proc.poll(), "Native owner ended before its actual held scan")
                    self.assertLess(time.monotonic(), boundary, "Native held scan did not reach its gate")
                    time.sleep(0.01)
                # The inherited observer merely waits after the actual provider
                # response. Competitor has a separate physical SQLite connection.
                with closing(sqlite3.connect(db, timeout=0)) as other:
                    with self.assertRaises(sqlite3.OperationalError) as busy:
                        other.execute("BEGIN IMMEDIATE")
                    self.assertEqual(busy.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                self.assertEqual(physical(db), old)
                os.write(gate_write, b"G")
                os.close(gate_write)
                gate_write = None
                out, err = proc.communicate(timeout=30)
                self.assertEqual((proc.returncode, err), (0, b""), err)
                final = os.pread(trace.fileno(), 65536, 0)
                self.assertLess(len(final), 65536)
                rows = list(TRACE_ROW.iter_unpack(final))
                self.assertEqual(json.loads(out), {"status": 101, "output": CANARY.hex()})
                self.assertIn((1, 6, 7, 24, 101), rows)  # Actual BEGIN IMMEDIATE completed.
                self.assertEqual(rows[-1], READ_END)  # Complete held SELECT physically finalized.
                self.assertTrue(all(row[0] == 1 for row in rows), rows)
                self.assertTrue(all(row[2] not in (6, 10) for row in rows), rows)
                # The refusal cleanup released the held write lock. This
                # fresh acquisition does not mutate the SQLite journal.
                with closing(sqlite3.connect(db, timeout=0)) as other:
                    other.execute("BEGIN IMMEDIATE")
                    other.rollback()
                self.assertEqual(physical(db), old)
            finally:
                if gate_read is not None:
                    os.close(gate_read)
                if gate_write is not None:
                    os.close(gate_write)
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=5)

    def test_genuine_bind_is_refused_before_append_at_empty_and_prepared_heads(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-batch-handoff-init-") as name:
            fixture = Path(name).resolve()
            provider = ProviderBuild(provider_dependencies(), fixture / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(fixture)
            rust_owner = connection_reference(fixture)

            def call(profile, message):
                p = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform." + profile + ".fixture_host"],
                    cwd=ROOT, input=json.dumps(message), text=True, capture_output=True, timeout=40)
                self.assertEqual((p.returncode, p.stderr), (0, ""), p.stderr)
                return json.loads(p.stdout)

            def rust_refuses(path, bind_row, error, want):
                before = physical(path)
                event = path.with_suffix(".event")
                event.write_bytes(bind_row)
                actual = execute([rust_owner, path, event], timeout=25)
                self.assertEqual(actual.stderr, b"")
                self.assertEqual(actual.stdout, b'\1Invalid("' + error + b'")')
                self.assertEqual(physical(path), before)
                self.assertEqual(execute([probe, path]).stdout, want)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), LinkedOwner(backend, provider.parent,
                                                                observed=True) as owner, NativeModule(
                        INIT, byte_exports=("f0",), backend=backend) as initializer:
                    oracle = fixture / f"{backend}-original"
                    oracle.mkdir(mode=0o700)
                    ids = []
                    for i in (1, 2):
                        db = fixture / f"{backend}-native-{i}.sqlite"
                        init = call("generation_sqlite_initialize_v2", {
                            "provider": [str(provider), digest], "directory": str(fixture),
                            "image": [str(initializer.library), initializer.artifact_sha256],
                            "database": str(db), "config": CONFIG.hex(),
                        })
                        self.assertEqual((init["status"], init["released"]), (0, 0), init)
                        jid = bytes.fromhex(init["output"])
                        self.assertFalse(any(db.with_name(db.name+suffix).exists()
                                             for suffix in ("-wal", "-shm", "-journal")))
                        rust_empty = fixture / f"{backend}-empty-refusal-{i}.sqlite"
                        shutil.copyfile(db, rust_empty)
                        shutil.copyfile(db, oracle / f"events-{i}.sqlite")
                        ids.append((i, db, jid, rust_empty))
                    for (i, db, jid, rust_empty), (rust_jid, rows, context, _) in zip(
                            ids, original(oracle), strict=True):
                        self.assertEqual(jid, rust_jid)
                        event = rows[2][1]  # unchanged original Borsh BindJob
                        message = {"directory": str(fixture), "database": str(db),
                                   "image": [str(owner.library), owner.artifact_sha256],
                                   "input": frame(jid, CONFIG, event, db).hex()}
                        empty = ("wal", (jid, CONFIG, 0, bytes(32)), [])
                        rust_refuses(rust_empty, event, b"GENERATION_UNKNOWN", empty_point(jid))
                        self.observe_held_refusal(message, db, empty)
                        self.assertEqual(execute([probe, db]).stdout, empty_point(jid))

                        # Enter only the valid Prepare in both histories. The
                        # unchanged Rust controls produced the original prefix.
                        prepared = call("generation_sqlite_owner_v4", {
                            **message, "input": frame(jid, CONFIG, rows[0][1], db).hex()})
                        self.assertEqual((prepared["status"], prepared["output"]),
                                         (0, (struct.pack("<Q", 1) + rows[0][2] + CANARY[40:]).hex()))
                        rust_prefix = fixture / f"{backend}-prepared-refusal-{i}.sqlite"
                        shutil.copyfile(oracle / f"events-{i}.sqlite", rust_prefix)
                        with closing(sqlite3.connect(rust_prefix)) as writer, writer:
                            writer.execute("DELETE FROM native_generation_events_v2 WHERE sequence>1")
                            writer.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?",
                                           (rows[0][2],))
                        frozen = ("wal", (jid, CONFIG, 1, rows[0][2]), rows[:1])
                        point = expected(context, 1, rows[0][2])
                        rust_refuses(rust_prefix, event, b"GENERATION_JOB_REPLAY", point)
                        self.observe_held_refusal(message, db, frozen)
                        self.assertEqual(execute([probe, db]).stdout, point)
