"""Exact full-cap mutable index parity with Rust BTreeMap and real journal IDs."""
import ctypes
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import ROOT, original
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_identity_index_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_replay_identity_index_v2_reference.rs")
STATE = 589840


def mock_key(namespace, i):
    # Keep same-u64-prefix keys in the corpus too; comparing 8/16/24 bytes
    # instead of the 32-byte identity is not sufficient.
    return struct.pack("<Q", i // 2) + bytes(16) + struct.pack("<II", namespace, i % 2)


def corpus(rows):
    def call(tag, first, second=b""):
        return bytes([tag]) + first + second

    full_r, full_t, full_o = [], [], []
    out = []
    for _, events, _, _ in rows:
        prepare, intent = events[0][1], events[1][1]
        # Exact bytes from actual journal payloads after original cold reopen.
        rid, tid, oid = intent[1:33], prepare[218:250], prepare[690:722]
        for tag, key in enumerate((rid, tid, oid)):
            out.append(call(tag, key))
        out += [call(3, rid, tid), call(4, oid, rid),
                call(0, rid), call(1, tid), call(2, oid)]
        full_r.append(rid)
        full_t.append(tid)
        if oid not in full_o:
            full_o.append(oid)
    for i in range(4094):
        rid, tid = mock_key(1, i), mock_key(2, i)
        out.append(call(3, rid, tid))
        full_r.append(rid)
        full_t.append(tid)
    for i in range(8192 - len(full_o)):
        oid = mock_key(3, i)
        out.append(call(4, oid, full_r[i % 4096]))
        full_o.append(oid)
    for i in (0, 1, 2, 3, 1024, 2048, 4094, 4095):
        out += [call(0, full_r[i]), call(1, full_t[i]), call(2, full_o[i]),
                call(2, full_o[i+4096])]
    out += [call(3, mock_key(4, 1), full_t[-1]), call(3, full_r[0], mock_key(4, 1)),
            call(3, mock_key(4, 2), mock_key(4, 3)),
            call(4, full_o[-1], full_r[0]), call(4, mock_key(4, 4), full_r[0]),
            call(4, mock_key(4, 5), mock_key(4, 6)), call(0, mock_key(4, 2)),
            call(2, mock_key(4, 4))]
    return out


class GenerationReplayIdentityIndexV2Tests(unittest.TestCase):
    def test_full_capacity_exact_rust_maps_and_original_ids(self):
        with tempfile.TemporaryDirectory(prefix="m12-identity-index-") as tmp:
            directory = Path(tmp)
            frames = corpus(original(directory))
            rust = os.environ.get("TRNM_HIA_RUSTC", "rustc")
            pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
            self.assertEqual(execute([rust, "--version"]).stdout.decode().split()[1], pin)
            adapter = directory / "maps"
            execute([rust, "--edition=2024", "-Dwarnings", "-O", REFERENCE, "-o", adapter])
            rows = list(struct.iter_unpack("<IQ", execute([adapter], input=b"".join(
                bytes([len(raw)]) + raw for raw in frames)).stdout))
        self.assertEqual({rc for rc, _ in rows}, {0, 1, 2, 3})
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module, sealed_library(
                    str(module.library), module.artifact_sha256) as handle:
                p, u = ctypes.c_void_p, ctypes.c_uint64
                run = bind(handle, "f0", u, p, u, p, u, p, u)
                state = ctypes.create_string_buffer(STATE)
                output = ctypes.create_string_buffer(12)
                for i, (raw, (code, value)) in enumerate(zip(frames, rows, strict=True)):
                    previous = state.raw if code else None
                    output.raw = b"o"*12
                    inbuf = ctypes.create_string_buffer(raw)
                    got = run(inbuf, len(raw), output, 12, state, STATE)
                    self.assertEqual(got, code, i)
                    self.assertEqual(output.raw, b"o"*12 if code else struct.pack("<Q", value)+b"oooo", i)
                    if code:
                        self.assertEqual(state.raw, previous, i)
                self.assertEqual(struct.unpack_from("<QQ", state), (4096, 8192))
                before = state.raw
                for raw, out_size, code in ((b"", 12, 101), (bytes([5])+bytes(64), 12, 101),
                                             (bytes(33), 7, 102)):
                    buffer = ctypes.create_string_buffer(raw)
                    output.raw = b"o"*12
                    self.assertEqual(run(buffer, len(raw), output, out_size, state, STATE), code)
                    self.assertEqual((state.raw, output.raw), (before, b"o"*12))
