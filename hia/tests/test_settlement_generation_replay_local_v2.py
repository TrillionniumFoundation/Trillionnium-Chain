"""Original State::apply differential for no-anchor generation replay events."""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_local_v2.hepta"
CODEC = SOURCE.with_name("generation_event_codec_v2.hepta")
REFERENCE = Path(__file__).with_name("rust_generation_replay_local_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
BIND = bytes([0x17]) * 32 + bytes([0x18]) * 32 + bytes([0x19]) * 32
ID = bytes([0x39]) * 32


def reference(output, *, adapter=REFERENCE):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original replay needs the pinned Rust compiler")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    names = {"borsh": None, "trnm_service_settlement": None, "sha2": "sha2@0.10.9"}
    libs = {}
    for name, exact in names.items():
        [artifact] = [e for e in artifacts if e.get("reason") == "compiler-artifact"
                      and e["target"]["name"] == name and e["target"]["kind"] == ["lib"]
                      and not e["profile"]["test"] and (exact is None or e["package_id"].endswith(exact))]
        [lib] = [unlinked_path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
        libs[name] = lib
    [sql] = [e for e in artifacts if e.get("reason") == "build-script-executed"
             and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sql["linked_paths"]
    if not native.startswith("native=") or sql["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Unexpected original SQLite link")
    source = output / "oracle.rs"
    # Keep these original byte ranges intact, including State::apply, all Event
    # variants, nested Borsh types and the original ProviderJobV2::check.
    begin, end = raw.index(b"fn require("), raw.index(b"fn parse_hash(")
    prelude = b"""#![allow(dead_code)]
use borsh::{BorshDeserialize, BorshSerialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use trnm_service_settlement::{native_budget::{NativeBudgetAnchorV1, NativeBudgetErrorV1,
 NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1},
 native_generation_budget_v2::{Hash, Result, PROFILE}};
"""
    source.write_bytes(prelude + raw[begin:end] + adapter.read_bytes())
    executable = output / "oracle"
    args = [rustc, "--edition=2024", "-Dwarnings"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", native, source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def context(flags, event, pin=ID):
    return bytes([flags]) + pin + BIND + event


def bind(job, fields=BIND):
    return bytes([2]) + ID + fields + struct.pack("<I", len(job)) + job


def failure(kind, measured=False):
    return bytes([4]) + ID + bytes([kind]) + b"f" * 32 + bytes([measured]) + (b"m" * 32 if measured else b"")


def cancel():
    return bytes([5]) + ID + b"c" * 32


def corpus():
    for mask in range(128):
        for event in (bind("保留的作业".encode()), failure(2), failure(2, True), cancel()):
            yield context(mask, event)
    for value in (b"", b"a"*512, b"a"*513, b"\xc2\x9f", b"\xc2\xa0", "🙂".encode(),
                  b"\xf0\x80\x80\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80"):
        yield context(3, bind(value))
    for char in list(range(32)) + list(range(127, 160)):
        yield context(3, bind(chr(char).encode()))
    for index in (0, 31, 32, 63, 64, 95):
        wrong = BIND[:index] + bytes([BIND[index] ^ 1]) + BIND[index+1:]
        yield context(7, bind(b"job", wrong))
    for kind in range(4):
        for measured in (False, True):
            yield context(3, failure(kind, measured))
    for event in (bind(b"job"), failure(3, True), cancel()):
        yield context(3, event, bytes(32))
        yield context(3, event + b"x")
    for event in (b"\x09" + ID + bytes(32), failure(4), failure(2)[:-1] + b"\x02"):
        yield context(3, event)


class GenerationLocalReplayTests(unittest.TestCase):
    def test_original_state_apply_and_native_codec_to_reducer(self):
        frames = list(corpus())
        with tempfile.TemporaryDirectory(prefix="m12-generation-replay-") as tmp:
            data = execute([reference(Path(tmp))], input=b"".join(
                struct.pack("<I", len(r)) + r for r in frames)).stdout
        results = []
        for _ in frames:
            code, flags, size = struct.unpack_from("<IBI", data)
            results.append((code, flags, data[9:9+size]))
            data = data[9+size:]
        self.assertFalse(data)
        self.assertEqual({code for code, _, _ in results}, {0, 1, 2, 3, 4, 5, 6, 101})
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as reducer, NativeModule(
                    CODEC, byte_exports=("f0",), backend=backend) as codec:
                for i in range(0, len(frames), 80):
                    chunk = frames[i:i+80]
                    calls = reducer.call_many([("f0", [r, b"o"*15, b"unused"]) for r in chunk])
                    for raw, call, (status, flags, payload) in zip(
                            chunk, calls, results[i:i+80], strict=True):
                        got = call.require_returned()
                        body = struct.pack("<BII", flags, 162, len(payload)) if status == 0 else b""
                        self.assertEqual(got.value, status)
                        self.assertEqual(got.arguments, [raw, body + b"o"*(15-len(body)), b"unused"])
                        if status == 0:
                            self.assertEqual(raw[162:], payload)
                success = [(r, want) for r, want in zip(frames, results, strict=True) if want[0] == 0]
                for start in range(0, len(success), 32):
                    group = success[start:start+32]
                    input_rows = [("f0", [r[129:], b"p"*49, bytes(1264)]) for r, _ in group]
                    next_rows = []
                    for result, (r, _) in zip(codec.call_many(input_rows), group, strict=True):
                        got = result.require_returned()
                        self.assertEqual(got.value, 0)
                        self.assertEqual(got.arguments[0], r[129:])
                        self.assertEqual(got.arguments[1][:33], bytes([r[129]]) + r[130:162])
                        # Use the original immutable bytes returned by the native
                        # codec, not a reconstructed or preaccepted field slice.
                        next_rows.append(("f0", [r[:129] + got.arguments[0], b"d"*9, b"w"]))
                    for result, (_, (_, new_flags, expected)) in zip(
                            reducer.call_many(next_rows), group, strict=True):
                        got = result.require_returned()
                        self.assertEqual((got.value, got.arguments[1]),
                                         (0, struct.pack("<BII", new_flags, 162, len(expected))))

    def test_local_capacity_and_flag_framing_refuse_without_publication(self):
        frames = [(context(3, cancel()), 8, 102),
                  (context(128, cancel()), 9, 101), (bytes(193), 9, 101)]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as reducer:
                for raw, out, status in frames:
                    args = [raw, b"x"*out, b"scratch"]
                    got = reducer.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (status, args))
