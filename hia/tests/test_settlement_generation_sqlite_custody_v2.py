"""Bounded descriptor custody on genuine original SQLite journals."""
import ctypes
import os
from pathlib import Path
import shutil
import stat
import struct
import tempfile
import unittest

from hia.platform.generation_sqlite_custody_v2.build import build
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library
from hia.platform.task_kernel.build_provider import OPTIONS, SOURCE_ID
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import ROOT, original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_custody_v2/custody.hepta"


class GenerationSqliteCustodyTests(unittest.TestCase):
    def test_held_os_anchor_and_actual_sqlite_fd_reject_same_byte_replacement(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-custody-") as name:
            folder = Path(name).resolve()
            histories = original(folder)
            probe = cold_probe(folder)
            so = folder / "custody.so"
            digest = build(provider_dependencies(), so)
            ptr = ctypes.c_void_p
            words = ctypes.c_uint64 * 6
            rows = []
            with sealed_library(str(so), digest) as provider:
                sourceid = bind(provider, "trnm_custody_sourceid", ctypes.c_char_p)
                option = bind(provider, "trnm_custody_compileoption", ctypes.c_char_p, ctypes.c_int)
                self.assertEqual(sourceid().decode(), SOURCE_ID)
                options = tuple(option(i).decode() for i in range(len(OPTIONS)+1))
                self.assertIsNone(option(len(options)))
                self.assertEqual(tuple(x for x in options if not x.startswith("COMPILER=")), OPTIONS)
                create = bind(provider, "trnm_custody_new", ptr, ctypes.c_char_p)
                dbopen = bind(provider, "trnm_custody_db_open", ctypes.c_int, ptr)
                dbclose = bind(provider, "trnm_custody_db_close", ctypes.c_int, ptr)
                sample = bind(provider, "trnm_custody_sample", ctypes.c_int, ptr, ctypes.POINTER(ctypes.c_uint64))
                free = bind(provider, "trnm_custody_free", None, ptr)

                def pair(path):
                    st = path.stat(follow_symlinks=False)
                    self.assertTrue(stat.S_ISREG(st.st_mode))
                    return st.st_dev, st.st_ino

                def observation(owner, expected, code):
                    observed = words(*([0x4242]*6))
                    self.assertEqual(sample(owner, observed), 1)
                    self.assertEqual(tuple(observed), expected)
                    rows.append((struct.pack("<6Q", *observed), code))

                for i, (_, _, _, rust_point) in enumerate(histories, 1):
                    live = folder / f"events-{i}.sqlite"
                    original_id = pair(live)
                    contents = live.read_bytes()
                    clone = folder / f"identical-{i}.sqlite"
                    shutil.copyfile(live, clone)
                    replacement_id = pair(clone)
                    self.assertNotEqual(original_id, replacement_id)
                    self.assertEqual(contents, clone.read_bytes())
                    held = folder / f"held-{i}.sqlite"
                    owner = create(os.fsencode(live))
                    self.assertTrue(owner)
                    try:
                        # Anchor original, replace pathname before opening SQLite.
                        live.rename(held)
                        clone.rename(live)
                        self.assertEqual(dbopen(owner), 0)
                        observation(owner, original_id + replacement_id + replacement_id, 100)
                        self.assertEqual(dbclose(owner), 0)
                        live.rename(clone)
                        held.rename(live)

                        # Same OS anchor and real SQLite descriptor; replace or
                        # unlink the path after SQLite has physically opened it.
                        self.assertEqual(dbopen(owner), 0)
                        observation(owner, original_id * 3, 0)
                        live.rename(held)
                        clone.rename(live)
                        observation(owner, original_id + original_id + replacement_id, 100)
                        live.rename(clone)
                        live.symlink_to(held)
                        failed = words(*([0x4242]*6))
                        self.assertEqual(sample(owner, failed), 0)
                        self.assertEqual(tuple(failed), (0x4242,)*6)
                        self.assertFalse(create(os.fsencode(live)))
                        live.unlink()
                        self.assertEqual(sample(owner, failed), 0)
                        self.assertEqual(dbclose(owner), 0)

                        # Anchor spans a genuine close/reopen, so a correct
                        # current-path+new SQLite pair can still be stale.
                        clone.rename(live)
                        self.assertEqual(dbopen(owner), 0)
                        observation(owner, original_id + replacement_id + replacement_id, 100)
                        self.assertEqual(dbclose(owner), 0)
                        live.rename(clone)
                        held.rename(live)
                        self.assertEqual(dbopen(owner), 0)
                        observation(owner, original_id * 3, 0)
                        self.assertEqual(dbclose(owner), 0)
                        self.assertEqual(sample(owner, failed), 0)
                    finally:
                        free(owner)
                    self.assertEqual(live.read_bytes(), contents)
                    self.assertEqual(clone.read_bytes(), contents)
                    self.assertEqual(execute([probe, live]).stdout, rust_point)
                    self.assertEqual(execute([probe, clone]).stdout, rust_point)

            zero_inode = struct.pack("<6Q", 12, 0, 12, 0, 12, 0)
            device_only = struct.pack("<6Q", 12, 900, 14, 900, 12, 900)
            rows.extend(((b"", 100), (zero_inode, 100), (device_only, 100)))
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate:
                    calls = [("f0", [raw, b"retained", b"scratch"]) for raw, _ in rows]
                    for result, (_, args), (_, code) in zip(gate.call_many(calls), calls, rows, strict=True):
                        got = result.require_returned()
                        self.assertEqual((got.value, got.arguments), (code, args))
