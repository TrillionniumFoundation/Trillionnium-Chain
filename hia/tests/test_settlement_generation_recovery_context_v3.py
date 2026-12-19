"""M12 native configuration framing, disposable owner and checkpoint composition."""
import hashlib
import os
from pathlib import Path
import random
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import (
    PINS, ROOT, SOURCE as CHECKPOINT, STORE, WORK, expected as checkpoint_expected,
)
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_recovery_context_v3.hepta"
MATCH = SOURCE.with_name("generation_recovery_match_v3.hepta")
REFERENCE = Path(__file__).with_name("rust_generation_recovery_context_v3_reference.rs")
DOMAIN = b"TRNM/M12/full-generation-recovery/context/v3\0"


def expected(raw):
    return hashlib.sha512(DOMAIN + (100).to_bytes(8, "big") + raw).digest()


def original(tmp):
    def check_pins():
        for path, value in PINS.items():
            if hashlib.sha256(path.read_bytes()).hexdigest() != value:
                raise ValueError(f"Original generation recovery source changed: {path.name}")

    check_pins()
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original generation context requires the pinned Rust compiler")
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
    borsh, _ = library("borsh")
    [sqlite] = [e for e in events if e.get("reason") == "build-script-executed"
                and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if not native.startswith("native=") or sqlite["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Expected the locked bundled SQLite")
    native_path = unlinked_path(native[7:], directory=True)
    binary = tmp / "original-generation-context"
    execute([
        rustc, "--edition=2024", "-Dwarnings", "--extern", f"trnm_service_settlement={settlement}",
        "--extern", f"borsh={borsh}", "-L", f"dependency={settlement.parent / 'deps'}",
        "-L", f"native={native_path}", REFERENCE, "-o", binary,
    ], timeout=60)
    result = execute([binary, tmp])
    if result.stderr:
        raise ValueError("Original disposable context emitted unexpected diagnostics")
    check_pins()
    return result.stdout


class GenerationRecoveryContextV3Tests(unittest.TestCase):
    def test_original_owner_borsh_identity_context_and_checkpoint_composition(self):
        with tempfile.TemporaryDirectory(prefix="m12-generation-context-") as directory:
            observation = original(Path(directory))
        self.assertEqual(len(observation), 4 * 268)
        cases = []
        for i in range(0, len(observation), 268):
            data, context, point = (observation[i:i+132], observation[i+132:i+196],
                                    observation[i+196:i+268])
            self.assertEqual(context, expected(data))
            self.assertEqual(point, checkpoint_expected(context, 0, bytes(32)))
            cases.append((data, context, 0, bytes(32), point))
        self.assertEqual(cases[0][0][:100], cases[1][0][:100])
        self.assertNotEqual(cases[0][0][100:], cases[1][0][100:])
        self.assertEqual(len({case[1] for case in cases}), 4)

        # Private pure-value vectors are not attempts to open or validate a store.
        base = bytes(range(132))
        rng = random.Random(0x4D313243)
        for j, pos in enumerate((0, 31, 32, 63, 64, 95, 96, 97, 98, 99, 100, 131)):
            data = base[:pos] + bytes([base[pos] ^ 0x80]) + base[pos + 1:]
            context, head = expected(data), rng.randbytes(32)
            count = 0 if j == 0 else (1 << (5 * j))
            cases.append((data, context, count, head, checkpoint_expected(context, count, head)))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as first, NativeModule(
                    CHECKPOINT, byte_exports=("f0",), backend=backend) as second:
                ctx_calls = [("f0", [data, b"o" * 67, b"w" * (WORK + 8)])
                             for data, *_ in cases]
                ctx_results = first.call_many(ctx_calls)
                next_calls = []
                for call, (_, args), (_, target, count, root, _) in zip(
                        ctx_results, ctx_calls, cases, strict=True):
                    got = call.require_returned()
                    self.assertEqual(got.value, 0)
                    self.assertEqual(got.arguments[:2], [args[0], target + b"ooo"])
                    self.assertEqual(got.arguments[2][WORK:], b"w" * 8)
                    next_calls.append(("f0", [
                        got.arguments[1][:64] + count.to_bytes(8, "big") + root,
                        b"o" * 75, b"w" * (WORK + 8),
                    ]))
                for result, (_, args), (*_, want) in zip(
                        second.call_many(next_calls), next_calls, cases, strict=True):
                    got = result.require_returned()
                    self.assertEqual(got.value, 0)
                    self.assertEqual(got.arguments[:2], [args[0], want + b"ooo"])
                    self.assertEqual(got.arguments[2][WORK:], b"w" * 8)

            with self.subTest(backend=backend), NativeModule(
                    MATCH, byte_exports=("f0",), backend=backend) as combined:
                calls = [("f0", [data + count.to_bytes(8, "big") + root + point,
                                  b"o" * 75, b"w" * (WORK + 8)])
                         for data, _, count, root, point in cases]
                for result, (_, args), (*_, point) in zip(
                        combined.call_many(calls), calls, cases, strict=True):
                    got = result.require_returned()
                    self.assertEqual((got.value, got.arguments[:2]), (0, [args[0], point + b"ooo"]))
                    self.assertEqual(got.arguments[2][WORK:], b"w" * 8)

    def test_native_head_match_refuses_changed_fields_and_short_buffers(self):
        raw = bytes(range(132))
        root = bytes(range(200, 232))
        original = raw + ((1 << 64) - 2).to_bytes(8, "big") + root
        point = checkpoint_expected(expected(raw), (1 << 64) - 2, root)
        good = original + point
        cases = [(good, 75, WORK + 8, 0)]
        for offset in (0, 31, 63, 96, 99, 100, 131, 132, 139, 140, 171,
                       172, 179, 180, 211, 243):
            changed = good[:offset] + bytes([good[offset] ^ 1]) + good[offset + 1:]
            cases.append((changed, 75, WORK + 8, 1 if offset == 139 else 2))
        cases += [(good[:-1], 72, WORK, 101), (good + b"x", 72, WORK, 101),
                  (good, 71, WORK, 102), (good, 72, WORK - 1, 102)]
        requests = [("f0", [data, b"o" * out, b"w" * work]) for data, out, work, _ in cases]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    MATCH, byte_exports=("f0",), backend=backend) as combined:
                for result, (_, args), (*_, status) in zip(
                        combined.call_many(requests), requests, cases, strict=True):
                    got = result.require_returned()
                    self.assertEqual(got.value, status)
                    self.assertEqual(got.arguments[0], args[0])
                    self.assertEqual(got.arguments[1], args[1] if status else point + b"ooo")
                    if status in (1, 101, 102):
                        self.assertEqual(got.arguments[2], args[2])
                    else:
                        self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])

    def test_refusals_do_not_write(self):
        base = bytes(132)
        cases = [(b"", 0, 0, 101), (base[:-1], 64, WORK, 101),
                 (base + b"x", 64, WORK, 101), (base, 63, WORK, 102),
                 (base, 64, WORK - 1, 102)]
        requests = [("f0", [data, b"o" * out, b"w" * work]) for data, out, work, _ in cases]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                for result, (_, args), (*_, status) in zip(
                        module.call_many(requests), requests, cases, strict=True):
                    got = result.require_returned()
                    self.assertEqual((got.value, got.arguments), (status, args))
