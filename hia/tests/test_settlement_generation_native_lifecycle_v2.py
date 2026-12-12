"""Linked six-event native replay against exact original State::apply."""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_settlement_generation_replay_verified_v2 import verified
from hia.tests.test_settlement_generation_replay_settlement_v2 import settlement
from hia.tests.test_settlement_generation_native_suffix_v2 import pay
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_native_lifecycle_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_native_lifecycle_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 241
WORK = 1264


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Lifecycle replay needs pinned Rust")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    packages = {"borsh": None, "trnm_service_settlement": None, "sha2": "sha2@0.10.9"}
    libs = {}
    for name, exact in packages.items():
        [artifact] = [e for e in artifacts if e.get("reason") == "compiler-artifact"
                      and e["target"]["name"] == name and e["target"]["kind"] == ["lib"]
                      and not e["profile"]["test"] and (exact is None or e["package_id"].endswith(exact))]
        if name == "trnm_service_settlement" and (
                artifact["features"] != ["default"]
                or Path(artifact["manifest_path"]) != STORE / "Cargo.toml"
                or Path(artifact["target"]["src_path"]) != STORE / "src/lib.rs"):
            raise ValueError("Unexpected Settlement owner")
        [libs[name]] = [unlinked_path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
    [sql] = [e for e in artifacts if e.get("reason") == "build-script-executed"
             and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sql["linked_paths"]
    if not native.startswith("native=") or sql["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Unexpected original SQLite link")
    native_path = unlinked_path(native[7:], directory=True)
    source = output / "lifecycle-oracle.rs"
    # Use exact closed byte ranges, as with the retained no-anchor reducer.
    first, last = raw.index(b"fn require("), raw.index(b"fn parse_hash(")
    prelude = b"""#![allow(dead_code)]
use borsh::{BorshDeserialize, BorshSerialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use trnm_service_settlement::{native_budget::{NativeBudgetAnchorV1, NativeBudgetErrorV1,
 NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1},
 native_generation_budget_v2::{Hash, Result, PROFILE}};
"""
    source.write_bytes(prelude + raw[first:last] + REFERENCE.read_bytes())
    executable = output / "exact-lifecycle-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_lifecycle"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def flipped(raw, at):
    return raw[:at] + bytes([raw[at] ^ 1]) + raw[at+1:]


def bumped(anchor, generation):
    return anchor[:168] + struct.pack("<Q", generation)


def fixture(source):
    prepare, intent, bind = (row[1] for row in source[1])
    prior = intent[33:209]
    statement = prepare[217:786]
    rid, clock = intent[1:33], intent[209:241]
    when, = struct.unpack_from("<Q", intent, 241)
    whole, = struct.unpack_from("<Q", prepare, 850)
    generation, = struct.unpack_from("<Q", prior, 168)
    vhead, shead, phead = (bumped(prior, generation + n) for n in (1, 2, 3))
    op = b"S"*32
    original_v = verified(key=rid, head=vhead, clock=clock, now=when,
                          fields=statement[129:289], verifier=statement[321:353],
                          consumed=struct.unpack_from("<4Q", statement, 537))
    original_s = settlement(key=rid, head=shead, clock=clock, now=when,
                            op=op, wire=b"\xff synthetic fixture")
    original_p = pay(key=rid, head=phead, task=statement[1:33], subject=rid,
                     beneficiary=statement[65:97], op=op, gross=whole, credit=whole)

    def link(p=prepare, i=intent, b=bind, v=original_v, s=original_s, y=original_p):
        return struct.pack("<3I", len(b), len(v), len(s)) + CONFIG + p + i + b + v + s + y

    return [(link(), 0), (link(p=flipped(prepare, 1)), 1001),
            (link(i=flipped(intent, 1)), 2003),
            (link(b=flipped(bind, 33)), 3002),
            (link(v=flipped(original_v, 281)), 5007),
            (link(s=original_s[:249]+statement[473:505]+original_s[281:]), 6006),
            (link(s=original_s[:201]+struct.pack("<Q", generation)+original_s[209:]), 6002),
            (link(y=flipped(original_p, 306)), 7004),
            (link(y=flipped(original_p, 274)), 7005),
            (link()[:-1], 101)]


class GenerationNativeLifecycleV2Tests(unittest.TestCase):
    def test_actual_original_prefix_and_linked_synthetic_suffix(self):
        with tempfile.TemporaryDirectory(prefix="m12-native-lifecycle-") as d:
            tmp = Path(d)
            cases = [case for source in original(tmp) for case in fixture(source)]
            adapter = reference(tmp)
            result = execute([adapter], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in cases))
        self.assertFalse(result.stderr)
        remaining, expected = result.stdout, []
        for _, wanted in cases:
            [rc] = struct.unpack_from("<I", remaining)
            self.assertEqual(rc, wanted)
            size = OUT if rc == 0 else 0
            expected.append((rc, remaining[4:4+size]))
            remaining = remaining[4+size:]
        self.assertFalse(remaining)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                args = [["f0", [raw, b"o"*(OUT+4), b"w"*(WORK+3)]] for raw, _ in cases]
                replies = module.call_many(args, timeout=50)
                for index, (result, (_, values), (rc, body)) in enumerate(
                        zip(replies, args, expected, strict=True)):
                    checked = result.require_returned()
                    self.assertEqual(checked.value, rc, index)
                    self.assertEqual(checked.arguments[:2],
                                     [values[0], body+values[1][len(body):]], index)
                    self.assertEqual(checked.arguments[2][WORK:], b"www")
                raw = cases[0][0]
                short = module.call("f0", [raw, bytes(OUT-1), bytes(WORK)])
                self.assertEqual(short.require_returned().value, 102)
                self.assertEqual(short.arguments[1], bytes(OUT-1))
