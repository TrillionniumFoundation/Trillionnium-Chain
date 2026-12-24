"""M12 native exact Borsh journal event decode, all eight original variants."""
import hashlib
import os
import random
import re
import struct
import tempfile
import tomllib
import unittest
from pathlib import Path

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS, ROOT, STORE
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_event_codec_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_event_codec_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
WORK = 1264
OUT = 49


def exact_private_declarations():
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original private generation event declarations changed")
    parts = []
    for name in (b"struct NativeTaskPinV2", b"enum Event"):
        pattern = rb"(?m)^#\[derive\([^\n]*\)\]\n" + name + rb" \{\n[\s\S]*?^\}\n"
        [section] = re.findall(pattern, raw)
        if b"BorshSerialize, BorshDeserialize" not in section.splitlines()[0]:
            raise ValueError("Original event declaration did not use Borsh derives")
        parts.append(section)
    return b"\n".join(parts)


def original_codec(tmp):
    exact = exact_private_declarations()
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original private Event requires pinned Rust")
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
        raise ValueError("Expected locked bundled SQLite")
    native_path = unlinked_path(native[7:], directory=True)
    captured = tmp / "original_event_codec.rs"
    captured.write_bytes(REFERENCE.read_bytes() + b"\n" + exact)
    binary = tmp / "exact-original-codec"
    execute([
        rustc, "--edition=2024", "-Dwarnings", "--extern", f"trnm_service_settlement={settlement}",
        "--extern", f"borsh={borsh}", "-L", f"dependency={settlement.parent / 'deps'}",
        "-L", f"native={native_path}", captured, "-o", binary,
    ], timeout=60, env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if exact_private_declarations() != exact:
        raise ValueError("Original private event declarations changed during adapter build")
    return binary


def blob(data):
    return struct.pack("<I", len(data)) + data


def fixtures(durable):
    rng = random.Random(0x4D3132455632)
    random_bytes = rng.randbytes
    lane = [h for h in durable if h[0] == 0][0]
    prepare = bytes([0]) + random_bytes(216) + bytes([0]) + random_bytes(648)
    assert len(prepare) == len(lane) == 866 and lane[217] == 0
    intent = b"\x01" + random_bytes(248)
    bind_prefix = b"\x02" + random_bytes(128)
    verify_prefix = b"\x03" + random_bytes(440)
    verify_tail = random_bytes(96)
    settlement_prefix = b"\x06" + random_bytes(280)
    good = [prepare, intent, b"\x05" + random_bytes(64)]
    for text in (b"", b"A\0\n", "工作💎".encode(), b"z" * (16384 - 133)):
        good.append(bind_prefix + blob(text))
    for first, second in ((b"", b""), ("校验".encode(), "💎 SDK".encode()),
                          (b"x" * (16384 - 545), b"")):
        good.append(verify_prefix + blob(first) + blob(second) + verify_tail)
    for kind in range(4):
        h = b"\x04" + random_bytes(32) + bytes([kind]) + random_bytes(32)
        good += [h + bytes([0]), h + bytes([1]) + random_bytes(32)]
    for data in (b"", b"\0\xff\x01", random_bytes(16384 - 285)):
        good.append(settlement_prefix + blob(data))
    for source in range(4):
        good.append(b"\x07" + random_bytes(208) + bytes([source]) + random_bytes(144))
    bad = [b"", b"\x08", b"\xff", b"\x00", prepare[:217] + b"\x01" + prepare[218:]]
    for bad_text in (b"\x80", b"\xc0\x80", b"\xe0\x9f\xbf", b"\xed\xa0\x80", b"\xf0\x8f\xbf\xbf",
                     b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xf0\x90\x80"):
        bad += [bind_prefix + blob(bad_text),
                verify_prefix + blob(bad_text) + blob(b"") + verify_tail,
                verify_prefix + blob(b"") + blob(bad_text) + verify_tail]
    bad += [prefix + b"\xff" * 4 for prefix in (bind_prefix, verify_prefix, settlement_prefix)]
    bad += [good[10][:33] + b"\x04" + good[10][34:],
            good[10][:66] + b"\x02" + good[10][67:],
            good[-1][:209] + b"\x04" + good[-1][210:]]
    for raw in (*durable, *good):
        bad += [raw[:-1], raw + b"\0"]
    return [*durable, *good], bad


def observations(binary, cases):
    wire = b"".join(struct.pack("<I", len(raw)) + raw for raw in cases)
    result = execute([binary], input=wire, timeout=40)
    if result.stderr:
        raise ValueError("Original exact Event decoder produced unexpected diagnostics")
    remain = result.stdout
    decoded = []
    for _ in cases:
        status = remain[0]
        if status == 0:
            decoded.append((status, remain[1:50]))
            remain = remain[50:]
        elif status == 101:
            decoded.append((status, b""))
            remain = remain[1:]
        else:
            raise ValueError("Unexpected original exact codec status")
    if remain:
        raise ValueError("Original decoder observation had trailing bytes")
    return decoded


class GenerationEventCodecV2Tests(unittest.TestCase):
    def test_all_original_borsh_variants_and_real_durable_rows(self):
        with tempfile.TemporaryDirectory(prefix="m12-event-codec-") as tmp:
            tmp = Path(tmp)
            durable = [raw for _, events, _, _ in original(tmp) for _, raw, _ in events]
            self.assertEqual([x[0] for x in durable], [0, 1, 2, 0, 1, 2])
            good, bad = fixtures(durable)
            cases = good + bad
            decoded = observations(original_codec(tmp), cases)
        self.assertEqual({x[0] for x in good}, set(range(8)))
        self.assertEqual([x[0] for x in decoded], [0] * len(good) + [101] * len(bad))
        controls = [(good[0], 102, b"", OUT - 1, WORK),
                    (good[0], 102, b"", OUT, WORK - 1),
                    (b"", 101, b"", 0, 0)]
        vectors = [(raw, rc, body, OUT + 5, WORK + 7)
                   for raw, (rc, body) in zip(cases, decoded, strict=True)] + controls
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                sends = [("f0", [raw, b"o" * out, b"w" * work])
                         for raw, _, _, out, work in vectors]
                for i, (call, (_, args), (_, rc, body, _, _)) in enumerate(zip(
                        module.call_many(sends, timeout=50), sends, vectors, strict=True)):
                    with self.subTest(vector=i):
                        got = call.require_returned()
                        self.assertEqual(got.value, rc)
                        self.assertEqual(got.arguments[:2], [args[0], body + args[1][len(body):]])
                        if rc or args[0][0] != 0:
                            self.assertEqual(got.arguments[2], args[2])
                        else:
                            self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])
