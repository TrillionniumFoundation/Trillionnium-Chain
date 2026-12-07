"""M12 bounded private checkpoint value; original SQLite owner stays intact."""
import hashlib
import os
from pathlib import Path
import random
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_task_operation_binding_v2 import execute

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/service_settlement/generation_recovery_checkpoint_v3.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_recovery_checkpoint_v3_reference.rs")
STORE = ROOT / "trillionnium/crates/trnm-service-settlement"
PINS = {
    STORE / "src/native_generation_budget_v2.rs":
        "05f0896425d3495124758396c3513d52949f29550e84eef7fe9d6790715c2257",
    STORE / "src/native_generation_budget_v2/recovery_checkpoint_v3.rs":
        "af4d32879a2509f2cd9877b19b69b233ca3fe609949eed04dba7942a00340618",
}
DOMAIN = b"TRNM/M12/full-generation-recovery/checkpoint/v3\0"
MAX = (1 << 64) - 1
WORK = 133120


def original_rows(out):
    def check_pins():
        for path, expected in PINS.items():
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Original generation recovery source changed: {path.name}")

    check_pins()
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original generation recovery requires the pinned Rust compiler")
    _, events = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                  package="trnm-service-settlement", execute=execute)
    [event] = [e for e in events if e.get("reason") == "compiler-artifact"
               and e["target"]["name"] == "trnm_service_settlement"
               and not e["profile"]["test"]]
    if Path(event["target"]["src_path"]) != STORE / "src/lib.rs" or event["features"] != ["default"]:
        raise ValueError("Unexpected original Settlement crate or profile")
    [rlib] = [unlinked_path(p) for p in event["filenames"] if p.endswith(".rlib")]
    [sqlite] = [e for e in events if e.get("reason") == "build-script-executed"
                and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if not native.startswith("native=") or sqlite["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Expected the locked bundled SQLite")
    binary = out / "original"
    execute([rustc, "--edition=2024", "-Dwarnings", "--extern",
             f"trnm_service_settlement={rlib}", "-L", f"dependency={rlib.parent / 'deps'}",
             "-L", native, REFERENCE, "-o", binary], timeout=60)
    result = execute([binary, out]).stdout
    check_pins()
    return result


def expected(context, count, event_root):
    sequence = (count + 1).to_bytes(8, "big")
    return sequence + hashlib.sha512(DOMAIN + context + sequence + event_root).digest()


class GenerationRecoveryCheckpointTests(unittest.TestCase):
    def test_original_disposable_sqlite_reopen_and_synthetic_edges(self):
        with tempfile.TemporaryDirectory(prefix="m12-generation-recovery-") as directory:
            raw = original_rows(Path(directory))
        self.assertEqual(len(raw), 3 * 136)
        contexts = [raw[i:i+64] for i in range(0, len(raw), 136)]
        self.assertEqual(len(set(contexts)), 3)
        rows = []
        for offset, context in zip(range(0, len(raw), 136), contexts, strict=True):
            body = raw[offset+64:offset+136]
            self.assertEqual(body, expected(context, 0, bytes(32)))
            rows.append((context + bytes(40), body))
        rng = random.Random(0x4D3132)
        for count in [0, 1, 254, 255, 256, 65535, 65536, 2**32-1, 2**32, 2**63-1, 2**63, MAX-1]:
            context, event_root = rng.randbytes(64), rng.randbytes(32)
            rows.append((context + count.to_bytes(8, "big") + event_root,
                         expected(context, count, event_root)))
        frames = [(frame, b"o" * 79, b"w" * (WORK + 9)) for frame, _ in rows]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as native:
                results = native.call_many([("f0", frame) for frame in frames])
                for call, args, (_, body) in zip(results, frames, rows, strict=True):
                    got = call.require_returned()
                    self.assertEqual(got.value, 0)
                    self.assertEqual(got.arguments[0], args[0])
                    self.assertEqual(got.arguments[1], body + args[1][72:])
                    self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])

    def test_overflow_shape_and_short_buffers_do_not_write(self):
        valid = bytes(104)
        overflow = bytes(64) + MAX.to_bytes(8, "big") + bytes(32)
        cases = [(overflow, 72, WORK, 1), (valid[:-1], 72, WORK, 101),
                 (valid + b"x", 72, WORK, 101), (valid, 71, WORK, 102),
                 (valid, 72, WORK - 1, 102)]
        args = [[value, b"o" * out, b"w" * work] for value, out, work, _ in cases]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as native:
                calls = native.call_many([("f0", row) for row in args])
                for call, row, (_, _, _, status) in zip(calls, args, cases, strict=True):
                    got = call.require_returned()
                    self.assertEqual((got.value, got.arguments), (status, row))
