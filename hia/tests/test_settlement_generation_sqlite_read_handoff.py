"""Held native read and cold handoff around an original, real SQLite commit."""
from contextlib import closing
import ctypes
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import unittest

from hia.platform.generation_sqlite_custody_v2.build import build
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library
from hia.platform.task_kernel.build_provider import SOURCE_ID
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import (
    ROOT, SOURCE as EVENT_ROOT, WORK as ROOT_WORK, original, raw_event,
)
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tests.test_settlement_generation_sqlite_sidecar_custody import identity, read_ready
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_custody_v2/handoff.hepta"


class GenerationSqliteReadHandoffTests(unittest.TestCase):
    def test_held_read_stays_pinned_while_original_cancel_commits_then_fresh_head_advances(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-read-handoff-") as name:
            directory = Path(name).resolve()
            histories = original(directory)
            probe = cold_probe(directory)
            artifact = directory / "physical.so"
            sha = build(provider_dependencies(), artifact)
            ptr = ctypes.c_void_p
            byte_array = ctypes.c_uint8 * 40
            words = ctypes.c_uint64 * 18
            fixtures = []
            with sealed_library(str(artifact), sha) as provider:
                sourceid = bind(provider, "trnm_custody_sourceid", ctypes.c_char_p)
                self.assertEqual(sourceid().decode(), SOURCE_ID)
                create = bind(provider, "trnm_custody_new", ptr, ctypes.c_char_p)
                db_open = bind(provider, "trnm_custody_db_open", ctypes.c_int, ptr)
                db_close = bind(provider, "trnm_custody_db_close", ctypes.c_int, ptr)
                hold = bind(provider, "trnm_custody_hold_sidecars", ctypes.c_int, ptr,
                            ctypes.POINTER(ctypes.c_uint8))
                read = bind(provider, "trnm_custody_read_head", ctypes.c_int, ptr,
                            ctypes.POINTER(ctypes.c_uint8))
                finish = bind(provider, "trnm_custody_end_read", ctypes.c_int, ptr)
                sample = bind(provider, "trnm_custody_sample_sidecars", ctypes.c_int, ptr,
                              ctypes.POINTER(ctypes.c_uint64))
                free = bind(provider, "trnm_custody_free", None, ptr)

                for i, (journal, rows, _, checkpoint) in enumerate(histories, 1):
                    db = directory / f"events-{i}.sqlite"
                    paths = [db, *(db.with_name(db.name+suffix) for suffix in ("-wal", "-shm"))]
                    sequence, bind_job, old_root = rows[-1]
                    self.assertEqual(bind_job[0], 2)  # Original Borsh BindJob, one existing task.
                    task = bind_job[1:33]
                    self.assertEqual(len(task), 32)
                    initial = struct.pack(">Q", sequence) + old_root
                    guard = b"\xA3" * 40
                    guard_words = (0xABCD,) * 18
                    owner = create(os.fsencode(db))
                    self.assertTrue(owner)
                    child = subprocess.Popen([probe, db, "--cancel-once"], stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    try:
                        self.assertEqual(read_ready(child.stdout, len(checkpoint), 15), checkpoint)
                        identities = [identity(path) for path in paths]
                        self.assertEqual(len(set(identities)), 3)
                        expected_ids = tuple(value for pair in identities for value in pair * 3)
                        metadata = byte_array.from_buffer_copy(guard)
                        snapshot = words(*guard_words)

                        def assert_no_sample():
                            metadata[:] = guard
                            snapshot[:] = guard_words
                            self.assertEqual(read(owner, metadata), 0)
                            self.assertEqual(bytes(metadata), guard)
                            self.assertEqual(sample(owner, snapshot), 0)
                            self.assertEqual(tuple(snapshot), guard_words)
                            self.assertEqual(finish(owner), 0)

                        def read_sample(expected_head):
                            metadata[:] = guard
                            snapshot[:] = guard_words
                            self.assertEqual(read(owner, metadata), 1)
                            self.assertEqual(bytes(metadata), expected_head)
                            self.assertEqual(sample(owner, snapshot), 1)
                            self.assertEqual(tuple(snapshot), expected_ids)
                            return struct.pack("<18Q", *snapshot) + bytes(metadata)

                        self.assertEqual(db_open(owner), 0)
                        assert_no_sample()
                        self.assertEqual(hold(owner, metadata), 1)
                        self.assertEqual(bytes(metadata), initial)
                        before = read_sample(initial)

                        # Native read stays open. The unchanged original Rust
                        # owner really appends, COMMITs and validates its own
                        # fresh complete checkpoint before sending these bytes.
                        child.stdin.write(task)
                        child.stdin.flush()
                        after_commit = read_ready(child.stdout, len(checkpoint), 15)
                        self.assertNotEqual(after_commit, checkpoint)
                        self.assertEqual(int.from_bytes(after_commit[:8], "big"),
                                         int.from_bytes(checkpoint[:8], "big") + 1)
                        self.assertIsNone(child.poll())
                        during = read_sample(initial)
                        self.assertEqual(during, before)

                        # An independent ordinary SQL reader observes the new
                        # row while the older native transaction is still live.
                        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as sql:
                            head = sql.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
                            appended = sql.execute(
                                "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence"
                            ).fetchall()
                        self.assertEqual(appended[:-1], rows)
                        n, payload, expected_root = appended[-1]
                        self.assertEqual((n, payload, expected_root),
                                         (sequence + 1, b"\5" + task + b"\x38" * 32, head[1]))
                        self.assertEqual(head[0], n)
                        new_head = struct.pack(">Q", n) + expected_root
                        self.assertEqual(read_sample(initial), before)

                        self.assertEqual(finish(owner), 1)
                        assert_no_sample()
                        self.assertEqual(db_close(owner), 0)
                        assert_no_sample()
                        self.assertEqual(db_open(owner), 0)
                        assert_no_sample()
                        self.assertEqual(hold(owner, metadata), 1)
                        self.assertEqual(bytes(metadata), new_head)
                        fresh = read_sample(new_head)
                        self.assertEqual(finish(owner), 1)
                        self.assertEqual(db_close(owner), 0)
                        self.assertEqual([identity(path) for path in paths], identities)
                        output, diagnostics = child.communicate(b"\1", timeout=15)
                        self.assertEqual((child.returncode, output, diagnostics), (0, b"", b""))
                        self.assertEqual(execute([probe, db]).stdout, after_commit)
                        self.assertFalse(any(path.exists() for path in paths[1:]))
                        fixtures.append((before, during, fresh, raw_event(journal, old_root, n, payload),
                                         expected_root))
                    finally:
                        if child.poll() is None:
                            child.kill()
                        child.communicate(timeout=15)
                        free(owner)

            self.assertEqual(len(fixtures), 2)
            for backend in ("direct", "selfhost"):
                with (NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate,
                      NativeModule(EVENT_ROOT, byte_exports=("f0",), backend=backend) as hasher):
                    for before, during, fresh, event, expected_root in fixtures:
                        h = hasher.call("f0", [event, bytes(32), bytes(ROOT_WORK)]).require_returned()
                        self.assertEqual((h.value, h.arguments[1]), (0, expected_root))
                        raw = before + during + fresh
                        cases = [(raw, 0), (raw[:-1], 100), (raw+b"\0", 100), (before*3, 100),
                                 (before + fresh + fresh, 100), (fresh + before + during, 100)]
                        for byte in (0, 48, 96, 184, 328, 337, 368, 416, 464, 519):
                            malformed = raw[:byte] + bytes([raw[byte] ^ 1]) + raw[byte+1:]
                            cases.append((malformed, 100))
                        same_root = raw[:520] + raw[152:184]
                        cases.append((same_root, 100))
                        for old in ((1 << 63) - 1, (1 << 64) - 1):
                            b = before[:144] + struct.pack(">Q", old) + before[152:]
                            f = fresh[:144] + struct.pack(">Q", (old+1) & ((1 << 64) - 1)) + fresh[152:]
                            cases.append((b + b + f, 100))
                        calls = [("f0", [payload, b"out" * 8, b"work" * 7]) for payload, _ in cases]
                        for result, (_, args), (_, expected) in zip(gate.call_many(calls), calls,
                                                                    cases, strict=True):
                            got = result.require_returned()
                            self.assertEqual((got.value, got.arguments), (expected, args))
