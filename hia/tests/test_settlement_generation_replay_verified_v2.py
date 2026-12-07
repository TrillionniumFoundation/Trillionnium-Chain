"""Original State::apply differential for the bounded M12 Verified transition."""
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
from hia.tests.test_settlement_generation_replay_intent_v2 import anchor, CONFIG, CLOCK, ID, MAX, ZERO
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_verified_v2.hepta"
CODEC = SOURCE.with_name("generation_event_codec_v2.hepta")
REFERENCE = Path(__file__).with_name("rust_generation_replay_verified_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 217
PROFILE = b"trnm-w1-risc0-3.0.6-poseidon2-join-v2"
FIELDS = bytes(range(160))
VERIFIER = b"v" * 32
CAPS = (12, 34, 56, MAX)


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Verified replay needs pinned Rust")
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
    source = output / "verified-oracle.rs"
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
    executable = output / "exact-verified-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_verified"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def blob(raw):
    return struct.pack("<I", len(raw)) + raw


def statement(*, clock=CLOCK, winner=7, due=8, chain=5, caps=CAPS):
    parts = bytearray(569)
    parts[129:289] = FIELDS
    parts[321:353] = VERIFIER
    parts[385:417] = clock
    struct.pack_into("<QQQ", parts, 417, winner, due, chain)
    struct.pack_into("<4Q", parts, 537, *caps)
    return bytes(parts)


def verified(*, head=None, clock=CLOCK, now=7, fields=FIELDS, profile=PROFILE, sdk=b"3.0.6",
             verifier=VERIFIER, evidence=bytes(31) + b"e", consumed=CAPS, receipt=ZERO, key=ID):
    return (b"\x03" + key + (anchor() if head is None else head) + clock + struct.pack("<Q", now)
            + receipt + fields + blob(profile) + blob(sdk) + verifier + evidence
            + struct.pack("<4Q", *consumed))


def projection(event=None, *, prior=None, cfg=CONFIG, flags=7, record=ID, pin=None):
    return (cfg + bytes([prior is not None]) + (prior or bytes(176)) + bytes([flags]) + record
            + (statement() if pin is None else pin) + (verified() if event is None else event))


def cases():
    success = [projection(), projection(prior=anchor()), projection(flags=7|64),
               projection(verified(receipt=b"r"*32)),
               projection(verified(head=anchor(3, 0, block=ZERO), consumed=(0, 0, 0, 0)), prior=anchor()),
               projection(verified(head=anchor(MAX, MAX-1), now=MAX-1), prior=anchor(MAX-1),
                          pin=statement(winner=MAX-1, due=MAX, chain=MAX))]
    failures = [
        (projection(verified(head=anchor(cfg=ZERO*3), clock=ZERO), flags=0), 1),
        (projection(verified(head=anchor(1), clock=ZERO), prior=anchor(), flags=0), 2),
        (projection(verified(head=anchor(block=ZERO)), prior=anchor()), 2),
        (projection(verified(head=anchor(root=ZERO)), prior=anchor()), 2),
        (projection(verified(key=ZERO, clock=ZERO)), 3),
        (projection(verified(clock=ZERO, now=0, fields=bytes(160)), flags=1), 4),
        (projection(verified(now=6, fields=bytes(160)), flags=1), 5),
        (projection(verified(now=8, fields=bytes(160)), flags=1), 5),
        (projection(verified(head=anchor(height=5), fields=bytes(160))), 6),
        (projection(verified(profile=b"\xc3\xa9")), 7),
        (projection(verified(profile=PROFILE[:-1], sdk=b"3.0.6+")), 7),
        (projection(verified(profile=PROFILE[:-1]+b"z")), 7),
        (projection(verified(sdk=b"3.0.7")), 7),
        (projection(verified(profile=b"", sdk=b"")), 7),
        (projection(verified(profile=b"a"*(16384-550))), 7),
        (projection(verified(verifier=ZERO)), 7),
        (projection(verified(evidence=ZERO)), 7),
    ]
    for at in (0, 31, 32, 63, 64, 95, 96, 127, 128, 159):
        corrupted = FIELDS[:at] + bytes((FIELDS[at] ^ 1,)) + FIELDS[at+1:]
        failures.append((projection(verified(fields=corrupted)), 7))
    for i in range(4):
        if i < 3:
            too_much = (*CAPS[:i], CAPS[i]+1, *CAPS[i+1:])
            failures.append((projection(verified(consumed=too_much)), 7))
        backed = [*CAPS]
        backed[i] = 0
        failures.append((projection(pin=statement(caps=backed)), 7))
    for i in (0, 8, 16, 24, 31):
        witness = bytes(i) + b"\x80" + bytes(31-i)
        success.append(projection(verified(evidence=witness)))
    plain = projection()
    malformed = [
        b"", plain[:-1], plain+b"x", plain[:875]+b"\x02"+plain[876:],
        plain[:96]+b"\x02"+plain[97:], plain[:273]+b"\x80"+plain[274:],
        plain[:306]+b"\x01"+plain[307:],
        projection(verified(profile=b"\xc0\x80")), projection(verified(sdk=b"\xed\xa0\x80")),
        plain[:1316]+b"\xff"*4+plain[1320:],
        projection(verified(profile=b"a"*(16384-549))),
    ]
    return ([(raw, 0) for raw in success] + failures +
            [(projection(flags=flags), None) for flags in range(128)]
            + [(raw, 101) for raw in malformed])


class GenerationReplayVerifiedV2Tests(unittest.TestCase):
    def test_original_verified_apply_and_native_codec_composition(self):
        rows = cases()
        with tempfile.TemporaryDirectory(prefix="m12-verified-replay-") as tmp:
            result = execute([reference(Path(tmp))], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in rows))
        self.assertFalse(result.stderr)
        expected = []
        ref = result.stdout
        for _, want in rows:
            [rc] = struct.unpack_from("<I", ref)
            ref = ref[4:]
            if want is not None:
                self.assertEqual(rc, want)
            body, ref = (ref[:OUT], ref[OUT:]) if rc == 0 else (b"", ref)
            expected.append((rc, body))
        self.assertFalse(ref)
        self.assertEqual({rc for rc, _ in expected}, {*range(8), 101})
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
                for (raw, _), (rc, body) in zip(rows[:11], expected[:11], strict=True):
                    self.assertEqual(rc, 0)
                    event = codec.call("f0", [raw[875:], bytes(49), bytes(1264)]).require_returned()
                    self.assertEqual(event.value, 0)
                    self.assertEqual(event.arguments[0], raw[875:])
                    self.assertEqual(event.arguments[1][:33], raw[875:908])
                    got = module.call("f0", [raw[:875]+event.arguments[0],
                                            bytes(OUT), b""]).require_returned()
                    self.assertEqual((got.value, got.arguments[1]), (0, body))
                raw = projection()
                refused = module.call("f0", [raw, bytes(OUT-1), b"work"]).require_returned()
                self.assertEqual((refused.value, refused.arguments), (102, [raw, bytes(OUT-1), b"work"]))
