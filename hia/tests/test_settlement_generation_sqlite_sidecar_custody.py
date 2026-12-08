"""Paired actual main, WAL and SHM descriptors on unchanged Rust journals."""
import ctypes
import os
from pathlib import Path
import select
import stat
import struct
import subprocess
import tempfile
import time
import unittest

from hia.platform.generation_sqlite_custody_v2.build import build
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library
from hia.platform.task_kernel.build_provider import OPTIONS, SOURCE_ID
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import ROOT, original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_custody_v2/sidecars.hepta"


def identity(path):
    row = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(row.st_mode) or not row.st_ino:
        raise ValueError("Expected a real named SQLite file")
    return row.st_dev, row.st_ino


def read_ready(stream, length, timeout):
    deadline = time.monotonic() + timeout
    result = bytearray()
    while len(result) < length:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([stream], [], [], left)[0]:
            raise TimeoutError("Original SQLite holder did not publish its checkpoint")
        data = os.read(stream.fileno(), length - len(result))
        if not data:
            raise EOFError("Original SQLite holder exited before its full checkpoint")
        result.extend(data)
    return bytes(result)


class GenerationSqliteSidecarCustodyTests(unittest.TestCase):
    def test_real_original_hold_both_actual_sidecars_and_close_releases_sampling(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-sidecar-custody-") as name:
            directory = Path(name).resolve()
            histories = original(directory)
            probe = cold_probe(directory)
            artifact = directory / "physical.so"
            sha = build(provider_dependencies(), artifact)
            ptr = ctypes.c_void_p
            bytearray40 = ctypes.c_uint8 * 40
            words18 = ctypes.c_uint64 * 18
            samples = []
            with sealed_library(str(artifact), sha) as provider:
                sourceid = bind(provider, "trnm_custody_sourceid", ctypes.c_char_p)
                option = bind(provider, "trnm_custody_compileoption", ctypes.c_char_p, ctypes.c_int)
                self.assertEqual(sourceid().decode(), SOURCE_ID)
                received = tuple(option(i).decode() for i in range(len(OPTIONS)+1))
                self.assertIsNone(option(len(received)))
                self.assertEqual(tuple(x for x in received if not x.startswith("COMPILER=")), OPTIONS)
                create = bind(provider, "trnm_custody_new", ptr, ctypes.c_char_p)
                db_open = bind(provider, "trnm_custody_db_open", ctypes.c_int, ptr)
                db_close = bind(provider, "trnm_custody_db_close", ctypes.c_int, ptr)
                hold = bind(provider, "trnm_custody_hold_sidecars", ctypes.c_int, ptr,
                            ctypes.POINTER(ctypes.c_uint8))
                sample = bind(provider, "trnm_custody_sample_sidecars", ctypes.c_int, ptr,
                              ctypes.POINTER(ctypes.c_uint64))
                free = bind(provider, "trnm_custody_free", None, ptr)
                for i, (_, rows, _, expected) in enumerate(histories, 1):
                    seq, _, root = rows[-1]
                    metadata_expected = struct.pack(">Q", seq) + root
                    db = directory / f"events-{i}.sqlite"
                    paths = [db, *(db.with_name(db.name+suffix) for suffix in ("-wal", "-shm"))]
                    before = db.read_bytes()
                    self.assertFalse(any(p.exists() for p in paths[1:]))
                    owner = create(os.fsencode(db))
                    self.assertTrue(owner)
                    guard = (0xFADE,) * 18
                    byte_guard = bytes([0xA7]) * 40
                    try:
                        data = words18(*guard)
                        metadata = bytearray40.from_buffer_copy(byte_guard)
                        self.assertEqual(sample(owner, data), 0)
                        # No WAL or SHM live yet: an empty path-only receipt
                        # cannot turn into an active sample or alter the output.
                        self.assertEqual(db_open(owner), 0)
                        self.assertEqual(hold(owner, metadata), 0)
                        self.assertEqual(bytes(metadata), byte_guard)
                        self.assertEqual(tuple(data), guard)
                        self.assertEqual(db_close(owner), 0)

                        child = subprocess.Popen([probe, db, "--hold"], stdin=subprocess.PIPE,
                                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        try:
                            self.assertEqual(read_ready(child.stdout, len(expected), 15), expected)
                            self.assertIsNone(child.poll())
                            identities = [identity(path) for path in paths]
                            self.assertEqual(len(set(identities)), 3)
                            # While blocked on its pipe, the unchanged Rust
                            # owner must itself hold all three physical objects.
                            open_files = set()
                            for descriptor in Path(f"/proc/{child.pid}/fd").iterdir():
                                status = descriptor.stat()
                                if stat.S_ISREG(status.st_mode):
                                    open_files.add((status.st_dev, status.st_ino))
                            self.assertTrue(set(identities) <= open_files)
                            self.assertEqual(db_open(owner), 0)
                            self.assertEqual(sample(owner, data), 0)
                            self.assertEqual(tuple(data), guard)
                            self.assertEqual(hold(owner, metadata), 1)
                            self.assertEqual(bytes(metadata), metadata_expected)
                            metadata[:] = byte_guard
                            self.assertEqual(hold(owner, metadata), 0)
                            self.assertEqual(bytes(metadata), byte_guard)
                            wanted = tuple(x for item in identities for x in item * 3)
                            self.assertEqual(sample(owner, data), 1)
                            self.assertEqual(tuple(data), wanted)
                            samples.append(tuple(data))
                            self.assertEqual(db_close(owner), 0)
                            data[:] = guard
                            self.assertEqual(sample(owner, data), 0)
                            self.assertEqual(tuple(data), guard)
                            self.assertEqual([identity(path) for path in paths], identities)
                            output, diagnostics = child.communicate(b"\1", timeout=15)
                            self.assertEqual((child.returncode, output, diagnostics), (0, b"", b""))
                        finally:
                            if child.poll() is None:
                                child.kill()
                            child.communicate(timeout=15)
                    finally:
                        free(owner)
                    self.assertFalse(any(p.exists() for p in paths[1:]))
                    self.assertEqual(db.read_bytes(), before)
                    self.assertEqual(execute([probe, db]).stdout, expected)
            self.assertEqual(len(samples), 2)
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate:
                    for genuine in samples:
                        raw = struct.pack("<18Q", *genuine)
                        cases = [(raw, 0), (raw[:-1], 100), (raw+b"\0", 100)]
                        # Finite ABI controls of equality and typed inode
                        # roles. The positive evidence comes only from C.
                        for field in range(18):
                            wrong = list(genuine)
                            wrong[field] ^= 1
                            cases.append((struct.pack("<18Q", *wrong), 100))
                        cases.append((raw[:48] + raw[:48] + raw[96:], 100))
                        cases.append((raw[:96] + raw[48:96], 100))
                        zero_ino = list(genuine)
                        zero_ino[13] = zero_ino[15] = zero_ino[17] = 0
                        cases.append((struct.pack("<18Q", *zero_ino), 100))
                        calls = [("f0", [payload, b"output", b"scratch"]) for payload, _ in cases]
                        for result, (_, args), (_, code) in zip(gate.call_many(calls), calls,
                                                               cases, strict=True):
                            got = result.require_returned()
                            self.assertEqual((got.value, got.arguments), (code, args))
