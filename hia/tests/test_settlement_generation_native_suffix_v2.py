"""One native-call suffix against exact original State::apply."""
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
from hia.tests.test_settlement_generation_replay_intent_v2 import anchor, CONFIG, CLOCK, ZERO
from hia.tests.test_settlement_generation_replay_verified_v2 import statement, verified
from hia.tests.test_settlement_generation_replay_settlement_v2 import settlement
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_native_suffix_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_native_suffix_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 241
TASK, PROVIDER, PROVIDER_OP, SETTLE_OP = (bytes([i])*32 for i in (1, 2, 3, 4))
def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Suffix replay needs pinned Rust")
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
    source = output / "suffix-oracle.rs"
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
    executable = output / "exact-suffix-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_suffix"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def make_statement():
    raw = bytearray(statement())
    raw[1:33] = TASK
    raw[65:97] = PROVIDER
    raw[473:505] = PROVIDER_OP
    return bytes(raw)


def id_for(raw):
    domain = b"native-w1-generation-statement-v2"
    return hashlib.sha256(struct.pack("<Q", len(domain)) + domain
                          + struct.pack("<Q", len(raw)) + raw).digest()


PIN = make_statement()
ID = id_for(PIN)


def pay(*, head=None, key=ID, source=2, task=TASK, subject=ID,
        beneficiary=PROVIDER, op=SETTLE_OP, gross=9, credit=9):
    return (b"\x07" + key + (anchor(5) if head is None else head) + bytes([source])
            + task + subject + beneficiary + op + struct.pack("<QQ", gross, credit))


def v(**kwargs):
    return verified(key=ID, **kwargs)


def s(head=None, **kwargs):
    return settlement(key=ID, head=anchor(4) if head is None else head, **kwargs)


def frame(a=None, b=None, c=None, prior=None):
    a = v(head=anchor(3)) if a is None else a
    b = s(head=anchor(4), op=SETTLE_OP) if b is None else b
    c = pay() if c is None else c
    return (CONFIG + (anchor(2) if prior is None else prior) + ID + PIN
            + struct.pack("<QII", 9, len(a), len(b)) + a + b + c)


def corpus():
    good = [frame(), frame(v(head=anchor(4)), s(head=anchor(4), op=SETTLE_OP), pay(head=anchor(4))),
            frame(b=s(head=anchor(4), op=SETTLE_OP, wire=bytes(range(256))*16))]
    malformed = frame()
    iv = 889
    ip = len(malformed)-354
    return [(r, 0) for r in good] + [
        (frame(v(head=anchor(1))), 1002),
        (frame(v(head=anchor(3), profile=b"bad")), 1007),
        (frame(v(head=anchor(3), now=8)), 1005),
        (frame(v(head=anchor(3), clock=ZERO)), 1004),
        (frame(v(head=anchor(3)), s(head=anchor(3, block=ZERO), op=SETTLE_OP)), 2002),
        (frame(b=s(op=PROVIDER_OP)), 2006),
        (frame(b=s(op=SETTLE_OP, wire=b"")), 2006),
        (frame(b=s(op=SETTLE_OP, wire=bytes(4097))), 2006),
        (frame(c=pay(head=anchor(3))), 3002),
        (frame(c=pay(op=PROVIDER_OP)), 3004),
        (frame(c=pay(task=ZERO)), 3005),
        (frame(c=pay(subject=ZERO)), 3005),
        (frame(c=pay(beneficiary=ZERO)), 3005),
        (frame(c=pay(gross=8)), 3005),
        (frame(c=pay(credit=8)), 3005),
        (frame(c=pay(source=4)), 3101),
        (malformed[:iv] + b"\x08" + malformed[iv+1:], 1101),
        (malformed[:ip] + b"\x08" + malformed[ip+1:], 3101),
        (malformed[:-1], 101),
    ]


class GenerationNativeSuffixV2Tests(unittest.TestCase):
    def test_one_native_call_matches_original_sequential_application(self):
        corpus_rows = corpus()
        with tempfile.TemporaryDirectory(prefix="m12-native-suffix-") as tmp:
            pinned = reference(Path(tmp))
            stream = execute([pinned], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in corpus_rows)).stdout
        expected = []
        for _, wanted in corpus_rows:
            [rc] = struct.unpack_from("<I", stream)
            stream = stream[4:]
            self.assertEqual(rc, wanted)
            body, stream = (stream[:OUT], stream[OUT:]) if rc == 0 else (b"", stream)
            expected.append((rc, body))
        self.assertFalse(stream)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                requests = [("f0", [raw, b"o"*(OUT+4), b"w"]) for raw, _ in corpus_rows]
                replies = module.call_many(requests)
                for result, (_, args), (rc, body) in zip(replies, requests, expected, strict=True):
                    got = result.require_returned()
                    self.assertEqual(got.value, rc)
                    self.assertEqual(got.arguments, [args[0], body+args[1][len(body):], args[2]])
                raw = frame()
                short = module.call("f0", [raw, bytes(OUT-1), b"w"]).require_returned()
                self.assertEqual((short.value, short.arguments), (102, [raw, bytes(OUT-1), b"w"]))
