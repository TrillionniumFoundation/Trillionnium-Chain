"""Two-record indexed prefix routing measured against exact Rust State::apply."""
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
from hia.tests.test_settlement_generation_native_suffix_v2 import id_for
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG
from hia.tests.test_settlement_generation_two_record_route_v2 import change, corpus as route_corpus, rebind
from hia.tests.test_settlement_generation_replay_verified_v2 import verified
from hia.tests.test_settlement_generation_replay_settlement_v2 import settlement
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_two_record_verified_settlement_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_two_record_verified_settlement_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 306
WORK = 1264


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Prefix replay needs pinned Rust")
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
    source = output / "tail-oracle.rs"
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
    executable = output / "exact-tail-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_tail"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable



def g(anchor, generation):
    return anchor[:168] + struct.pack("<Q", generation)


def corpus(rows):
    prefixes = route_corpus(rows)
    prefix = CONFIG + prefixes[0][0]
    opposite = CONFIG + prefixes[1][0]
    prep_a, intent_a, _ = (p[1] for p in rows[0][1])
    prep_b, intent_b, bind_b = (p[1] for p in rows[1][1])
    prep_b, intent_b, _ = rebind(change(prep_b, 690, b"X"*32), intent_b, bind_b)
    sa, sb = prep_a[217:786], prep_b[217:786]
    ia, ib = intent_a[1:33], intent_b[1:33]
    clock = intent_a[209:241]
    now, = struct.unpack_from("<Q", intent_a, 241)
    anchor = intent_a[33:209]

    def made(part, key):
        return verified(key=key, head=g(anchor, 2), clock=clock, now=now,
                        fields=part[129:289], verifier=part[321:353],
                        consumed=struct.unpack_from("<4Q", part, 537))

    va, vb = made(sa, ia), made(sb, ib)
    xa = settlement(key=ia, head=g(anchor, 3), clock=clock, now=now,
                    op=b"A"*32, wire=b"fixture A")
    xb = settlement(key=ib, head=g(anchor, 3), clock=clock, now=now,
                    op=b"B"*32, wire=b"fixture B")

    def packet(p=prefix, a=va, b=vb, x=xa, y=xb):
        return struct.pack("<4I", len(a), len(b), len(x), len(y)) + p + a + b + x + y

    return [(packet(), 0), (packet(p=opposite, a=vb, b=va, x=xb, y=xa), 0),
            (packet(x=xb, y=xa), 0), (packet(a=vb, b=va), 0),
            (packet(b=change(vb, 281, bytes(32))), 3007),
            (packet(a=change(va, 209, bytes(32))), 3004),
            (packet(b=change(vb, 201, struct.pack("<Q", 1))), 3002),
            (packet(b=va), 3006),
            (packet(y=change(xb, 249, b"A"*32)), 4006),
            (packet(y=change(xb, 249, sa[473:505])), 4006),
            (packet(x=change(xa, 249, sb[473:505])), 4006),
            (packet(y=change(xb, 201, struct.pack("<Q", 2))), 4002),
            (packet(x=change(xa, 209, bytes(32))), 4004),
            (packet(y=change(xb, 241, struct.pack("<Q", 1000))), 4005),
            (packet(y=xa), 4006), (packet()[:-1], 101)]


class GenerationTwoRecordVerifiedSettlementV2Tests(unittest.TestCase):
    def test_two_record_verified_settlement_interleaved_global_census(self):
        with tempfile.TemporaryDirectory(prefix="m12-two-record-route-") as tmp:
            d = Path(tmp)
            cases = corpus(original(d))
            observations = execute([reference(d)], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in cases)).stdout
        parsed = []
        for _, expected_rc in cases:
            [status] = struct.unpack_from("<I", observations)
            self.assertEqual(status, expected_rc)
            size = OUT if status == 0 else 0
            parsed.append((status, observations[4:4+size]))
            observations = observations[4+size:]
        self.assertFalse(observations)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                sends = [("f0", [raw, b"o"*(OUT+4), b"w"*(WORK+6)]) for raw, _ in cases]
                for idx, (result, (_, args), (rc, body)) in enumerate(zip(
                        module.call_many(sends), sends, parsed, strict=True)):
                    got = result.require_returned()
                    self.assertEqual(got.value, rc, idx)
                    self.assertEqual(got.arguments[:2], [args[0], body+args[1][len(body):]], idx)
                    self.assertEqual(got.arguments[2][WORK:], b"w"*6, idx)
                raw = cases[0][0]
                for message, out, rc in ((raw[:-1], OUT, 101), (raw, OUT-1, 102)):
                    args = [message, bytes(out), bytes(WORK)]
                    got = module.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (rc, args))
