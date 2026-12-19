"""Actual SQLite RESTART refusal and later generation change, not recovery authority."""
import ctypes
import json
import os
from pathlib import Path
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

SOURCE = ROOT / "hia/platform/generation_sqlite_custody_v2/wal_restart.hepta"


class GenerationSqliteWalRestartTests(unittest.TestCase):
    def test_restart_busy_then_success_does_not_reuse_header_before_original_write(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-wal-restart-") as name:
            directory = Path(name).resolve()
            histories = original(directory)
            probe = cold_probe(directory)
            so = directory / "physical.so"
            sha = build(provider_dependencies(), so)
            ptr = ctypes.c_void_p
            header = ctypes.c_uint8 * 32
            metadata = ctypes.c_uint8 * 40
            pairs = ctypes.c_uint64 * 18
            frames = []
            with sealed_library(str(so), sha) as provider:
                self.assertEqual(bind(provider, "trnm_custody_sourceid", ctypes.c_char_p)().decode(),
                                 SOURCE_ID)
                create = bind(provider, "trnm_custody_new", ptr, ctypes.c_char_p)
                db_open = bind(provider, "trnm_custody_db_open", ctypes.c_int, ptr)
                db_close = bind(provider, "trnm_custody_db_close", ctypes.c_int, ptr)
                hold = bind(provider, "trnm_custody_hold_sidecars", ctypes.c_int, ptr,
                            ctypes.POINTER(ctypes.c_uint8))
                finish = bind(provider, "trnm_custody_end_read", ctypes.c_int, ptr)
                sample = bind(provider, "trnm_custody_sample_sidecars", ctypes.c_int, ptr,
                              ctypes.POINTER(ctypes.c_uint64))
                observe = bind(provider, "trnm_custody_read_wal_header", ctypes.c_int, ptr,
                               ctypes.POINTER(ctypes.c_uint8))
                free = bind(provider, "trnm_custody_free", None, ptr)

                for i, (_, events, _, initial) in enumerate(histories, 1):
                    db = directory / f"events-{i}.sqlite"
                    wal, shm = (db.with_name(db.name+suffix) for suffix in ("-wal", "-shm"))
                    seq, bound, old_root = events[-1]
                    self.assertEqual(bound[0], 2)
                    checkpoint_advance = len(initial)
                    outputs = metadata()

                    def restart():
                        case = execute([probe, db, "--restart-checkpoint"], timeout=15)
                        self.assertEqual(case.stderr, b"")
                        return struct.unpack("<3i", case.stdout)

                    def disk_header():
                        with wal.open("rb") as handle:
                            value = handle.read(32)
                        self.assertEqual(len(value), 32)
                        return value

                    def begin_and_sample(own, seq_expected):
                        self.assertEqual(db_open(own), 0)
                        self.assertEqual(hold(own, outputs), 1)
                        self.assertEqual(int.from_bytes(bytes(outputs[:8]), "big"), seq_expected)
                        triads = pairs()
                        self.assertEqual(sample(own, triads), 1)
                        self.assertEqual(tuple(triads), ids)
                        found = header()
                        self.assertEqual(observe(own, found), 1)
                        self.assertEqual(bytes(found), disk_header())
                        self.assertEqual(finish(own), 1)
                        self.assertEqual(db_close(own), 0)
                        return struct.pack("<18Q", *triads) + bytes(found)

                    old_owner = create(os.fsencode(db))
                    witness = create(os.fsencode(db))
                    self.assertTrue(old_owner and witness)
                    child = subprocess.Popen([probe, db, "--cancel-then-fail"],
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.PIPE)
                    try:
                        self.assertEqual(read_ready(child.stdout, checkpoint_advance, 15), initial)
                        ids = tuple(x for path in (db, wal, shm) for x in identity(path) * 3)
                        self.assertEqual(db_open(old_owner), 0)
                        self.assertEqual(hold(old_owner, outputs), 1)
                        self.assertEqual(bytes(outputs), struct.pack(">Q", seq)+old_root)
                        guard = b"\xAD" * 32
                        guarded = header.from_buffer_copy(guard)
                        child.stdin.write(bound[1:33])
                        child.stdin.flush()
                        first = read_ready(child.stdout, checkpoint_advance, 15)
                        self.assertEqual(int.from_bytes(first[:8], "big"),
                                         int.from_bytes(initial[:8], "big")+1)
                        self.assertEqual(observe(old_owner, guarded), 0)
                        self.assertEqual(bytes(guarded), guard)
                        old_sample = begin_and_sample(witness, seq+1)
                        physical_header = old_sample[144:]

                        rejected = restart()
                        self.assertEqual(rejected[0], 1)
                        self.assertLessEqual(0, rejected[2])
                        self.assertLess(rejected[2], rejected[1])
                        self.assertEqual(disk_header(), physical_header)
                        self.assertEqual(finish(old_owner), 1)
                        self.assertEqual(db_close(old_owner), 0)

                        ready = restart()
                        self.assertEqual(ready, (0, rejected[1], rejected[1]))
                        still_old = disk_header()
                        self.assertEqual(still_old, physical_header)
                        self.assertEqual(observe(old_owner, guarded), 0)
                        self.assertEqual(bytes(guarded), guard)

                        # Only the new original writer (not prior RESTART
                        # success) actually rewrites this same WAL generation.
                        child.stdin.write(b"\2")
                        child.stdin.flush()
                        last = read_ready(child.stdout, checkpoint_advance, 15)
                        self.assertEqual(int.from_bytes(last[:8], "big"),
                                         int.from_bytes(first[:8], "big")+1)
                        self.assertNotEqual(last[8:], first[8:])
                        fresh_sample = begin_and_sample(witness, seq+2)
                        old_fields = struct.unpack(">8I", physical_header)
                        new_fields = struct.unpack(">8I", fresh_sample[144:])
                        self.assertEqual(old_fields[:3], new_fields[:3])
                        self.assertEqual(new_fields[3], (old_fields[3]+1) & 0xffffffff)
                        self.assertEqual(new_fields[4], (old_fields[4]+1) & 0xffffffff)
                        self.assertEqual(child.communicate(b"\1", timeout=15), (b"", b""))
                        self.assertEqual(child.returncode, 0)
                        self.assertEqual(execute([probe, db]).stdout, last)
                        self.assertFalse(wal.exists() or shm.exists())
                        print(json.dumps({"fixture": i, "restart_while_held": rejected,
                                          "restart_after_close": ready,
                                          "header_generation_before_write": old_fields[3],
                                          "header_generation_after_write": new_fields[3]}), flush=True)
                        frames.append(old_sample + fresh_sample + still_old +
                                      struct.pack("<6i", *rejected, *ready))
                    finally:
                        if child.poll() is None:
                            child.kill()
                        child.communicate(timeout=15)
                        free(old_owner)
                        free(witness)

            self.assertEqual(len(frames), 2)
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate:
                    for history, raw in enumerate(frames, 1):
                        cases = [(raw, 0), (raw[:-1], 100), (raw+b"\0", 100),
                                 (raw[:176]*2 + raw[352:], 100)]
                        for offset in (0, 48, 96, 176, 224, 272, 320, 328, 335, 339,
                                       352, 367, 384, 396, 400, 404):
                            wrong = raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset+1:]
                            cases.append((wrong, 100))
                        cases.append((raw[:392] + raw[388:392] + raw[396:], 100))
                        cases.append((raw[:392] + struct.pack("<i", -1) + raw[396:], 100))
                        calls = [("f0", [frame, b"output", b"scratch"]) for frame, _ in cases]
                        for position, (result, (_, args), (_, code)) in enumerate(
                                zip(gate.call_many(calls), calls, cases, strict=True)):
                            with self.subTest(backend=backend, history=history, control=position):
                                got = result.require_returned()
                                self.assertEqual(got.value, code)
                                self.assertEqual(got.arguments, args)
