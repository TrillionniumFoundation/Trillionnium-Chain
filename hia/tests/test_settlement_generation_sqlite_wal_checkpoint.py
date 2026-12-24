"""Physical passive checkpoint progress around a held original WAL snapshot."""
from contextlib import closing
import ctypes
import json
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
from hia.tests.test_settlement_generation_event_root_v2 import ROOT, original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tests.test_settlement_generation_sqlite_sidecar_custody import identity, read_ready
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_custody_v2/wal_checkpoint.hepta"


class GenerationSqliteWalCheckpointTests(unittest.TestCase):
    def test_actual_passive_checkpoint_is_partial_while_old_wal_mark_held_then_completes(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-wal-checkpoint-") as name:
            directory = Path(name).resolve()
            histories = original(directory)
            probe = cold_probe(directory)
            so = directory / "physical.so"
            sha = build(provider_dependencies(), so)
            ptr = ctypes.c_void_p
            header = ctypes.c_uint8 * 40
            pairs = ctypes.c_uint64 * 18
            mark = ctypes.c_uint64 * 2
            rows = []
            with sealed_library(str(so), sha) as provider:
                self.assertEqual(bind(provider, "trnm_custody_sourceid", ctypes.c_char_p)().decode(),
                                 SOURCE_ID)
                create = bind(provider, "trnm_custody_new", ptr, ctypes.c_char_p)
                db_open = bind(provider, "trnm_custody_db_open", ctypes.c_int, ptr)
                db_close = bind(provider, "trnm_custody_db_close", ctypes.c_int, ptr)
                hold = bind(provider, "trnm_custody_hold_sidecars", ctypes.c_int, ptr,
                            ctypes.POINTER(ctypes.c_uint8))
                read_head = bind(provider, "trnm_custody_read_head", ctypes.c_int, ptr,
                                 ctypes.POINTER(ctypes.c_uint8))
                finish = bind(provider, "trnm_custody_end_read", ctypes.c_int, ptr)
                sample = bind(provider, "trnm_custody_sample_sidecars", ctypes.c_int, ptr,
                              ctypes.POINTER(ctypes.c_uint64))
                read_mark = bind(provider, "trnm_custody_read_wal_mark", ctypes.c_int, ptr,
                                 ctypes.POINTER(ctypes.c_uint64))
                free = bind(provider, "trnm_custody_free", None, ptr)
                for i, (_, events, _, old_checkpoint) in enumerate(histories, 1):
                    db = directory / f"events-{i}.sqlite"
                    paths = [db, *(db.with_name(db.name+suffix) for suffix in ("-wal", "-shm"))]
                    seq, bound, old_root = events[-1]
                    self.assertEqual(bound[0], 2)
                    initial = header()
                    observed = pairs()
                    old_mark = mark()
                    held_mark = mark()
                    guard = (0xF01D,) * 2

                    def passive():
                        checkpoint = execute([probe, db, "--checkpoint"], timeout=15)
                        self.assertEqual(checkpoint.stderr, b"")
                        return struct.unpack("<3i", checkpoint.stdout)

                    def immutable_head():
                        # On this isolated fixture all checkpoint activity has
                        # returned. Ignore WAL only to inspect raw main pages;
                        # never use immutable access as a live owner or lease.
                        with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as sq:
                            return sq.execute(
                                "SELECT sequence,root FROM native_generation_meta_v2").fetchone()

                    owner = create(os.fsencode(db))
                    self.assertTrue(owner)
                    child = subprocess.Popen([probe, db, "--cancel-once"], stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    try:
                        self.assertEqual(read_ready(child.stdout, len(old_checkpoint), 15),
                                         old_checkpoint)
                        expected = tuple(x for path in paths for x in identity(path) * 3)
                        self.assertEqual(db_open(owner), 0)
                        held_mark[:] = guard
                        self.assertEqual(read_mark(owner, held_mark), 0)
                        self.assertEqual(tuple(held_mark), guard)
                        self.assertEqual(hold(owner, initial), 1)
                        self.assertEqual(bytes(initial), struct.pack(">Q", seq) + old_root)
                        self.assertEqual(read_mark(owner, old_mark), 1)
                        self.assertEqual(sample(owner, observed), 1)
                        before = tuple(observed)
                        self.assertEqual(before, expected)
                        child.stdin.write(bound[1:33])
                        child.stdin.flush()
                        new_checkpoint = read_ready(child.stdout, len(old_checkpoint), 15)
                        self.assertEqual(int.from_bytes(new_checkpoint[:8], "big"),
                                         int.from_bytes(old_checkpoint[:8], "big") + 1)
                        self.assertNotEqual(new_checkpoint[8:], old_checkpoint[8:])
                        first = passive()
                        self.assertEqual(first[0], 0)  # PASSIVE success is not completeness.
                        self.assertLessEqual(0, first[2])
                        self.assertLess(first[2], first[1])
                        self.assertEqual(immutable_head(), (seq, old_root))
                        self.assertEqual(read_head(owner, initial), 1)
                        self.assertEqual(bytes(initial), struct.pack(">Q", seq) + old_root)
                        self.assertEqual(read_mark(owner, held_mark), 1)
                        self.assertEqual(tuple(held_mark), tuple(old_mark))
                        self.assertLessEqual(first[2], old_mark[1])
                        self.assertLess(old_mark[1], first[1])
                        self.assertEqual(sample(owner, observed), 1)
                        after_partial = tuple(observed)
                        self.assertEqual(after_partial, before)

                        self.assertEqual(finish(owner), 1)
                        held_probe = mark(*guard)
                        self.assertEqual(read_mark(owner, held_probe), 0)
                        self.assertEqual(tuple(held_probe), guard)
                        self.assertEqual(db_close(owner), 0)
                        full = passive()
                        self.assertEqual(full, (0, first[1], first[1]))
                        new_seq, new_root = immutable_head()
                        self.assertEqual(new_seq, seq + 1)
                        self.assertNotEqual(new_root, old_root)
                        self.assertEqual(db_open(owner), 0)
                        self.assertEqual(hold(owner, initial), 1)
                        self.assertEqual(bytes(initial), struct.pack(">Q", new_seq) + new_root)
                        self.assertEqual(sample(owner, observed), 1)
                        reopened = tuple(observed)
                        self.assertEqual(reopened, before)
                        self.assertEqual(finish(owner), 1)
                        self.assertEqual(db_close(owner), 0)
                        self.assertIsNone(child.poll())
                        self.assertEqual(child.communicate(b"\1", timeout=15), (b"", b""))
                        self.assertEqual(child.returncode, 0)
                        self.assertEqual(execute([probe, db]).stdout, new_checkpoint)
                        self.assertFalse(any(p.exists() for p in paths[1:]))
                        print(json.dumps({"fixture": i, "held_read_slot": old_mark[0],
                                          "held_snapshot_frames": old_mark[1],
                                          "passive_while_held": first, "passive_after_close": full}),
                              flush=True)
                        rows.append(struct.pack("<58Q6i", *before, *after_partial, *reopened,
                                                *old_mark, *held_mark, *first, *full))
                    finally:
                        if child.poll() is None:
                            child.kill()
                        child.communicate(timeout=15)
                        free(owner)

            self.assertEqual(len(rows), 2)
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate:
                    for raw in rows:
                        cases = [(raw, 0), (raw[:-1], 100), (raw+b"0", 100)]
                        for offset in (0, 48, 96, 144, 288, 432, 440, 448, 456, 464, 476, 480, 484):
                            bad = raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset+1:]
                            cases.append((bad, 100))
                        unrecognized = raw[:432] + struct.pack("<Q", 5) + raw[440:448]
                        unrecognized = unrecognized + unrecognized[432:448] + raw[464:]
                        cases.append((unrecognized, 100))
                        for field in (468, 472, 480, 484):
                            cases.append((raw[:field]+struct.pack("<i", -1)+raw[field+4:], 100))
                        positive = [("f0", [packet, b"unchanged", b"guard"]) for packet, _ in cases]
                        for call, (_, args), (_, expected) in zip(gate.call_many(positive), positive,
                                                                  cases, strict=True):
                            got = call.require_returned()
                            self.assertEqual((got.value, got.arguments), (expected, args))
