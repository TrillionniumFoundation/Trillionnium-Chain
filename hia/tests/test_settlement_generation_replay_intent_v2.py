"""Original State::apply differential for the bounded M12 Intent transition."""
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
from hia.tests.test_settlement_generation_event_root_v2 import original as original_journals
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_replay_intent_v2.hepta"
CODEC = SOURCE.with_name("generation_event_codec_v2.hepta")
REFERENCE = Path(__file__).with_name("rust_generation_replay_intent_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 241
ZERO = bytes(32)
ID, CLOCK, OP = (bytes([i]) * 32 for i in (31, 32, 33))
CONFIG = b"".join(bytes([i]) * 32 for i in (1, 2, 3))
MAX = (1 << 64) - 1


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Intent replay needs pinned Rust")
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
    source = output / "intent-oracle.rs"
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
    executable = output / "exact-intent-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_intent"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def anchor(generation=2, height=4, cfg=CONFIG, block=b"b"*32, root=b"r"*32):
    return cfg + block + root + struct.pack("<QQ", height, generation)


def intent(head, *, now=7, clock=CLOCK, key=ID):
    return b"\x01" + key + head + clock + struct.pack("<Q", now)


def projection(event=None, *, prior=None, cfg=CONFIG, flags=1, record=ID, clock=CLOCK,
               winner=7, due=8, chain=5, operation=OP, keys=()):
    event = intent(anchor()) if event is None else event
    encoded = (event + cfg + bytes([prior is not None]) + (prior or bytes(176)) + bytes([flags])
               + record + clock + struct.pack("<QQQ", winner, due, chain)
               + operation + struct.pack("<I", len(keys)) + b"".join(keys))
    assert len(encoded) == 647 + len(keys) * 32
    return encoded


def cases(durable):
    good = []
    for _, entries, _, _ in durable:
        prepare, event, _ = [entry[1] for entry in entries]
        self_id = event[1:33]
        # Prepare statement starts at 217; Borsh deadline and operation fields are
        # copied from the actual same journal's preceding Prepare event.
        head = prepare[1:177]
        clock = prepare[602:634]
        winner, due, chain = struct.unpack_from("<QQQ", prepare, 634)
        operation = prepare[690:722]
        good.append(projection(event, prior=head, cfg=head[:96], record=self_id,
                               clock=clock, winner=winner, due=due, chain=chain, operation=operation))
    same = anchor()
    newer = anchor(3, height=0, block=ZERO, root=ZERO)
    good += [projection(), projection(prior=same), projection(intent(newer), prior=same),
             projection(intent(anchor(MAX, MAX - 1), now=MAX - 1), prior=anchor(MAX - 1),
                        winner=MAX - 1, due=MAX, chain=MAX),
             projection(flags=1 | 4 | 8 | 64)]
    # Every flags combination, plus narrow changes and precedence across rejects.
    trials = [(projection(flags=i), None) for i in range(128)]
    negatives = [
        (projection(intent(anchor(cfg=ZERO * 3), clock=ZERO), prior=newer, flags=0), 1),
        (projection(intent(anchor(1), clock=ZERO), prior=same, flags=0), 2),
        (projection(intent(anchor(block=b"x"*32)), prior=same), 2),
        (projection(intent(anchor(root=b"x"*32)), prior=same), 2),
        (projection(intent(anchor(height=3)), prior=same), 2),
        (projection(flags=0, keys=(OP,)), 3),
        (projection(intent(same, key=ZERO, clock=ZERO), keys=(OP,)), 3),
        (projection(intent(same, clock=ZERO, now=0), flags=3, keys=(OP,)), 4),
        (projection(intent(same, now=6), flags=3, keys=(OP,)), 5),
        (projection(intent(same, now=8), flags=3, keys=(OP,)), 5),
        (projection(intent(same, now=MAX), winner=MAX, due=MAX), 5),
        (projection(chain=4), 6), (projection(chain=3), 6),
        (projection(keys=(OP, ZERO)), 6), (projection(keys=(ZERO, OP)), 6),
    ]
    enormous = tuple(i.to_bytes(32, "little") for i in range(4096))
    good += [projection(keys=(bytes([32])*32, ZERO, bytes([34])*32)),
             projection(keys=enormous)]
    negatives += [(projection(keys=(*enormous[:-1], OP)), 6)]
    rng = random.Random(0x4D313249)
    for _ in range(30):
        base = rng.getrandbits(64)
        now = rng.getrandbits(64)
        clock_at = rng.getrandbits(64)
        end_at = rng.getrandbits(64)
        trials += [(projection(intent(anchor(base), now=now), prior=anchor(rng.getrandbits(64)),
                               winner=clock_at, due=end_at, flags=rng.randrange(128)), None)]
    plain = projection()
    malformed = [b"", plain[:-1], plain + b"x", b"\x02" + plain[1:],
                 plain[:345] + b"\x02" + plain[346:],
                 plain[:522] + b"\x80" + plain[523:],
                 plain[:643] + struct.pack("<I", 0xFFFFFFFF), projection(keys=(*enormous, ZERO))]
    return [(r, 0) for r in good] + negatives + trials + [(r, 101) for r in malformed]


class GenerationReplayIntentV2Tests(unittest.TestCase):
    def test_exact_original_apply_and_native_codec_composition(self):
        with tempfile.TemporaryDirectory(prefix="m12-intent-replay-") as tmp:
            tmp = Path(tmp)
            durable = original_journals(tmp)
            corpus = cases(durable)
            raw_ref = execute([reference(tmp)], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in corpus)).stdout
        expected = []
        for _, want in corpus:
            [rc] = struct.unpack_from("<I", raw_ref)
            raw_ref = raw_ref[4:]
            if want is not None:
                self.assertEqual(rc, want)
            body, raw_ref = (raw_ref[:OUT], raw_ref[OUT:]) if rc == 0 else (b"", raw_ref)
            expected.append((rc, body))
        self.assertFalse(raw_ref)
        self.assertEqual({rc for rc, _ in expected}, {*range(7), 101})
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module, NativeModule(
                    CODEC, byte_exports=("f0",), backend=backend) as codec:
                for start in range(0, len(corpus), 32):
                    group = [raw for raw, _ in corpus[start:start+32]]
                    sends = [("f0", [raw, b"o" * (OUT + 5), b"unused"]) for raw in group]
                    for result, (_, args), (rc, body) in zip(
                            module.call_many(sends), sends, expected[start:start+32], strict=True):
                        got = result.require_returned()
                        self.assertEqual(got.value, rc)
                        self.assertEqual(got.arguments, [args[0], body + args[1][len(body):], args[2]])
                for (raw, _), (status, body) in zip(corpus[:2], expected[:2], strict=True):
                    self.assertEqual(status, 0)
                    event = codec.call("f0", [raw[:249], bytes(49), bytes(1264)]).require_returned()
                    self.assertEqual(event.value, 0)
                    self.assertEqual(event.arguments[0], raw[:249])
                    self.assertEqual(event.arguments[1][:33], raw[:33])
                    got = module.call("f0", [event.arguments[0] + raw[249:],
                                            bytes(OUT), b""]).require_returned()
                    self.assertEqual((got.value, got.arguments[1]), (0, body))
                raw = projection()
                refused = module.call("f0", [raw, bytes(OUT - 1), b"work"]).require_returned()
                self.assertEqual((refused.value, refused.arguments), (102, [raw, bytes(OUT - 1), b"work"]))
