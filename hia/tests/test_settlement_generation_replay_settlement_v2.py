"""Original State::apply differential for the bounded M12 Settlement reducer."""
import hashlib
import os
from pathlib import Path
import random
import struct
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_settlement_generation_replay_intent_v2 import anchor, CONFIG, CLOCK, ID, MAX, ZERO
from hia.tests.test_settlement_generation_replay_verified_v2 import statement
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_settlement_v2.hepta"
CODEC = SOURCE.with_name("generation_event_codec_v2.hepta")
REFERENCE = Path(__file__).with_name("rust_generation_replay_settlement_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 249
OP = bytes([45]) * 32


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Settlement replay needs pinned Rust")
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
    source = output / "settlement-oracle.rs"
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
    executable = output / "exact-settlement-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_settlement"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def settlement(*, head=None, now=7, clock=CLOCK, op=OP, key=ID, wire=b"\0\xff"):
    return (b"\x06" + key + (anchor() if head is None else head) + clock
            + struct.pack("<Q", now) + op + struct.pack("<I", len(wire)) + wire)


def projection(event=None, *, prior=None, cfg=CONFIG, flags=9, record=ID, pin=None, keys=()):
    return (cfg + bytes([prior is not None]) + (prior or bytes(176)) + bytes([flags]) + record
            + (statement() if pin is None else pin) + (settlement() if event is None else event)
            + struct.pack("<I", len(keys)) + b"".join(keys))


def cases():
    enormous = tuple(i.to_bytes(32, "little") for i in range(4096))
    success = [
        projection(), projection(prior=anchor()), projection(flags=15),
        projection(settlement(wire=b"\xff")), projection(settlement(wire=bytes(range(256))*16)),
        projection(settlement(head=anchor(3, height=0, block=ZERO)), prior=anchor()),
        projection(settlement(head=anchor(MAX, MAX-1), now=MAX-1), prior=anchor(MAX-1),
                   pin=statement(winner=MAX-1, due=MAX, chain=MAX)),
        projection(settlement(op=ZERO), keys=(OP,)), projection(keys=enormous),
    ]
    failures = [
        (projection(settlement(head=anchor(cfg=ZERO*3), now=0, wire=b""), flags=0), 1),
        (projection(settlement(head=anchor(1), clock=ZERO), prior=anchor(), flags=0), 2),
        (projection(settlement(head=anchor(root=ZERO)), prior=anchor()), 2),
        (projection(settlement(key=ZERO, clock=ZERO, wire=b"")), 3),
        (projection(settlement(clock=ZERO, now=0, wire=b""), flags=1), 4),
        (projection(settlement(now=6, wire=b""), keys=(OP,)), 5),
        (projection(settlement(now=8), flags=1), 5),
        (projection(settlement(head=anchor(height=5))), 6),
        (projection(settlement(head=anchor(height=3)), pin=statement(chain=2)), 6),
        (projection(settlement(wire=b"")), 6),
        (projection(settlement(wire=bytes(4097))), 6),
        (projection(settlement(wire=bytes(16099))), 6),
        (projection(keys=(OP, ZERO)), 6), (projection(keys=(ZERO, OP)), 6),
        (projection(keys=(*enormous[:-1], OP)), 6),
        (projection(settlement(op=ZERO), keys=(OP, ZERO)), 6),
    ]
    rng = random.Random(0x4D313253)
    flags = [(projection(flags=i), None) for i in range(128)]
    probes = [(projection(settlement(now=rng.getrandbits(64)), pin=statement(
        winner=rng.getrandbits(64), due=rng.getrandbits(64)), keys=(OP,)), None) for _ in range(24)]
    plain = projection()
    malformed = [
        b"", plain[:-1], plain+b"x", plain[:875]+b"\x02"+plain[876:],
        plain[:96]+b"\x02"+plain[97:], plain[:273]+b"\x80"+plain[274:],
        plain[:306]+b"\x01"+plain[307:],
        plain[:1156]+b"\xff"*4+plain[1160:], plain[:-4]+b"\xff"*4,
        projection(settlement(wire=bytes(16100))), projection(keys=(*enormous, ZERO)),
    ]
    return [(raw, 0) for raw in success] + failures + flags + probes + [(raw, 101) for raw in malformed]


class GenerationReplaySettlementV2Tests(unittest.TestCase):
    def test_original_settlement_apply_and_native_codec_composition(self):
        rows = cases()
        with tempfile.TemporaryDirectory(prefix="m12-settlement-replay-") as tmp:
            result = execute([reference(Path(tmp))], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in rows))
        self.assertFalse(result.stderr)
        ref = result.stdout
        expected = []
        for _, want in rows:
            [rc] = struct.unpack_from("<I", ref)
            ref = ref[4:]
            if want is not None:
                self.assertEqual(rc, want)
            body, ref = (ref[:OUT], ref[OUT:]) if rc == 0 else (b"", ref)
            expected.append((rc, body))
        self.assertFalse(ref)
        self.assertEqual({rc for rc, _ in expected}, {*range(7), 101})
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module, NativeModule(
                    CODEC, byte_exports=("f0",), backend=backend) as codec:
                for start in range(0, len(rows), 32):
                    sends = [("f0", [raw, b"o"*(OUT+5), b"unused"]) for raw, _ in rows[start:start+32]]
                    for result, (_, args), (rc, body) in zip(
                            module.call_many(sends), sends, expected[start:start+32], strict=True):
                        got = result.require_returned()
                        self.assertEqual(got.value, rc)
                        self.assertEqual(got.arguments, [args[0], body + args[1][len(body):], args[2]])
                for (raw, _), (rc, body) in zip(rows[:9], expected[:9], strict=True):
                    self.assertEqual(rc, 0)
                    [wire_len] = struct.unpack_from("<I", raw, 1156)
                    end = 1160 + wire_len
                    event = codec.call("f0", [raw[875:end], bytes(49), bytes(1264)]).require_returned()
                    self.assertEqual(event.value, 0)
                    self.assertEqual(event.arguments[0], raw[875:end])
                    self.assertEqual(event.arguments[1][:33], raw[875:908])
                    self.assertEqual(struct.unpack_from("<II", event.arguments[1], 33), (285, wire_len))
                    got = module.call("f0", [raw[:875]+event.arguments[0]+raw[end:],
                                            bytes(OUT), b""]).require_returned()
                    self.assertEqual((got.value, got.arguments[1]), (0, body))
                raw = projection()
                short = module.call("f0", [raw, bytes(OUT-1), b"work"]).require_returned()
                self.assertEqual((short.value, short.arguments), (102, [raw, bytes(OUT-1), b"work"]))
