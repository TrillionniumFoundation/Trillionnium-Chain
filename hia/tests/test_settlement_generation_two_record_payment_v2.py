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
from hia.tests.test_settlement_generation_two_record_route_v2 import change, rebind
from hia.tests.test_settlement_generation_two_record_verified_settlement_v2 import corpus as ten_events, g
from hia.tests.test_settlement_generation_native_suffix_v2 import pay
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_two_record_payment_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_two_record_payment_v2_reference.rs")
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
    source = output / "payment-oracle.rs"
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
    executable = output / "exact-payment-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_payment"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable



def corpus(rows):
    past = ten_events(rows)
    prep_a, intent_a, _ = (r[1] for r in rows[0][1])
    prep_b, intent_b, job_b = (r[1] for r in rows[1][1])
    prep_b, intent_b, _ = rebind(change(prep_b, 690, b"X"*32), intent_b, job_b)

    def payment(prepare, intent, generation, operation):
        statement = prepare[217:786]
        key = intent[1:33]
        amount, = struct.unpack_from("<Q", prepare, 850)
        return pay(head=g(intent[33:209], generation), key=key, task=statement[1:33],
                   subject=key, beneficiary=statement[65:97], op=operation,
                   gross=amount, credit=amount)

    pa = payment(prep_a, intent_a, 4, b"A"*32)
    pb = payment(prep_b, intent_b, 4, b"B"*32)
    clean = past[0][0]

    def packet(a=pa, b=pb, prefix=clean):
        return prefix + a + b

    return [(packet(), 0), (packet(a=pb, b=pa), 0),
            (packet(prefix=past[1][0], a=pb, b=pa), 0),
            (packet(b=change(pb, 201, struct.pack("<Q", 5))), 0),
            (packet(b=pa), 5004),
            (packet(b=change(pb, 306, b"A"*32)), 5004),
            (packet(a=change(pa, 306, b"B"*32)), 5004),
            (packet(b=change(pb, 201, struct.pack("<Q", 3))), 5002),
            (packet(a=change(pa, 33, bytes(32))), 5001),
            (packet(b=change(pb, 1, bytes(32))), 5003),
            (packet(b=change(pb, 210, bytes(32))), 5005),
            (packet(a=change(pa, 242, bytes(32))), 5005),
            (packet(b=change(pb, 274, bytes(32))), 5005),
            (packet(a=change(pa, 338, bytes(8))), 5005),
            (packet(b=change(pb, 346, bytes(8))), 5005),
            (packet(prefix=past[-2][0]), 4006), (packet()[:-1], 101)]


class GenerationTwoRecordPaymentV2Tests(unittest.TestCase):
    def test_two_record_payment_with_native_states_global_anchor_and_exact_binding(self):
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
