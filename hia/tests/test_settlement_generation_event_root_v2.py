"""M12 event-root parity against two original nonempty durable journals."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import random
import sqlite3
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import (
    PINS, ROOT, SOURCE as CHECKPOINT, STORE, WORK as CHECKPOINT_WORK,
    expected as checkpoint_expected,
)
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_event_root_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_event_root_v2_reference.rs")
NAMESPACE = b"pon-native-owner-w1-generation-budget-v2"
WORK = 1328


def raw_event(journal, previous, sequence, payload):
    return journal + previous + sequence.to_bytes(8, "little") + payload


def expected(raw):
    return hashlib.sha256(
        NAMESPACE + raw[:72] + (len(raw) - 72).to_bytes(8, "little") + raw[72:]
    ).digest()


def original(tmp):
    def check_pins():
        for path, value in PINS.items():
            if hashlib.sha256(path.read_bytes()).hexdigest() != value:
                raise ValueError(f"Original generation event source changed: {path.name}")

    check_pins()
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original generation event root requires the pinned Rust compiler")
    _, events = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                  package="trnm-service-settlement", execute=execute)

    def library(name):
        [event] = [e for e in events if e.get("reason") == "compiler-artifact"
                   and e["target"]["name"] == name and e["target"]["kind"] == ["lib"]
                   and not e["profile"]["test"]]
        [lib] = [unlinked_path(p) for p in event["filenames"] if p.endswith(".rlib")]
        return lib, event

    settlement, event = library("trnm_service_settlement")
    if (Path(event["target"]["src_path"]) != STORE / "src/lib.rs"
            or Path(event["manifest_path"]) != STORE / "Cargo.toml" or event["features"] != ["default"]):
        raise ValueError("Unexpected original Settlement library")
    serde_json, _ = library("serde_json")
    [sqlite] = [e for e in events if e.get("reason") == "build-script-executed"
                and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if not native.startswith("native=") or sqlite["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Expected the locked bundled SQLite")
    native_path = unlinked_path(native[7:], directory=True)
    binary = tmp / "original-generation-event-root"
    execute([
        rustc, "--edition=2024", "-Dwarnings", "--extern", f"trnm_service_settlement={settlement}",
        "--extern", f"serde_json={serde_json}", "-L", f"dependency={settlement.parent / 'deps'}",
        "-L", f"native={native_path}", REFERENCE, "-o", binary,
    ], timeout=60)
    result = execute([binary, tmp])
    if result.stderr or len(result.stdout) != 2 * 168:
        raise ValueError("Unexpected original disposable event observation")
    check_pins()

    # Rust committed and cold-reopened the genuine journals before returning.
    # This offline reader only extracts their exact stored payloads and roots.
    rows = []
    for i in range(2):
        db = tmp / f"events-{i + 1}.sqlite"
        if any(db.with_name(db.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
            raise ValueError("Original durable journal left an unobserved sidecar")
        before = hashlib.sha256(db.read_bytes()).digest()
        offset = 168 * i
        journal = result.stdout[offset:offset+32]
        context = result.stdout[offset+32:offset+96]
        point = result.stdout[offset+96:offset+168]
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
            meta = con.execute("SELECT journal,sequence,root FROM native_generation_meta_v2").fetchall()
            events = con.execute(
                "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence"
            ).fetchall()
        if hashlib.sha256(db.read_bytes()).digest() != before:
            raise ValueError("Cold offline read changed the original database")
        if [e[0] for e in events] != [1, 2, 3] or meta != [(journal, 3, events[-1][2])]:
            raise ValueError("Original generation event observation is not the expected committed chain")
        rows.append((journal, events, context, point))
    return rows


class GenerationEventRootV2Tests(unittest.TestCase):
    def test_original_nonempty_journal_and_native_checkpoint_composition(self):
        with tempfile.TemporaryDirectory(prefix="m12-generation-event-root-") as directory:
            rows = original(Path(directory))
        self.assertNotEqual(rows[0][0], rows[1][0])
        self.assertNotEqual(rows[0][1][-1][1], rows[1][1][-1][1])
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as kernel, NativeModule(
                    CHECKPOINT, byte_exports=("f0",), backend=backend) as checkpoint:
                for journal, events, context, point in rows:
                    previous = bytes(32)
                    for sequence, payload, persisted_root in events:
                        frame = raw_event(journal, previous, sequence, payload)
                        self.assertEqual(persisted_root, expected(frame))
                        got = kernel.call("f0", [frame, b"o" * 37, b"w" * (WORK + 5)]).require_returned()
                        self.assertEqual(got.value, 0)
                        self.assertEqual(got.arguments[:2], [frame, persisted_root + b"ooooo"])
                        self.assertEqual(got.arguments[2][WORK:], b"w" * 5)
                        previous = got.arguments[1][:32]
                    frame = context + len(events).to_bytes(8, "big") + previous
                    self.assertEqual(point, checkpoint_expected(context, len(events), previous))
                    got = checkpoint.call("f0", [frame, b"o" * 74, b"w" * CHECKPOINT_WORK]).require_returned()
                    self.assertEqual(got.value, 0)
                    self.assertEqual(got.arguments[:2], [frame, point + b"oo"])

    def test_private_hash_boundaries_and_atomic_refusal(self):
        rng = random.Random(0x4D313245)
        samples = [
            raw_event(rng.randbytes(32), rng.randbytes(32), seq, rng.randbytes(size))
            for size, seq in zip((1, 7, 8, 9, 63, 64, 65, 127, 128, 129, 16383, 16384),
                                 (0, 1, 255, 256, 65535, 65536, 2**32, 2**63 - 1, 2**63,
                                  2**63 + 1, 2**64 - 2, 2**64 - 1), strict=True)
        ]
        valid = samples[0]
        cases = [(raw, 0, expected(raw), 37, WORK + 3) for raw in samples] + [
            (b"", 101, b"", 0, 0), (valid[:-1], 101, b"", 32, WORK),
            (samples[-1] + b"x", 101, b"", 32, WORK),
            (valid, 102, b"", 31, WORK), (valid, 102, b"", 32, WORK - 1),
        ]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as kernel:
                req = [("f0", [raw, b"o" * out, b"w" * scratch])
                       for raw, _, _, out, scratch in cases]
                for call, (_, args), (_, status, body, _, _) in zip(
                        kernel.call_many(req), req, cases, strict=True):
                    got = call.require_returned()
                    self.assertEqual(got.value, status)
                    self.assertEqual(got.arguments[:2], [args[0], body + args[1][len(body):]])
                    if status:
                        self.assertEqual(got.arguments[2], args[2])
                    else:
                        self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])
