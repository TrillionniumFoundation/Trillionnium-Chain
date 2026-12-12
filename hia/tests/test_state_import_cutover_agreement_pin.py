"""Read-only arithmetic and commitment pin, not cutover authorization."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/state_import/cutover_agreement_pin.hepta"
REFERENCE = ROOT / "hia/tests/rust_state_import_cutover_agreement_pin_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-state-import/src/lib.rs"
WORKSPACE = ROOT / "trillionnium/Cargo.toml"
BIND = (SOURCE, REFERENCE, ORIGINAL, ORIGINAL.parents[1] / "Cargo.toml",
        WORKSPACE, WORKSPACE.with_name("Cargo.lock"))
TAG = b"NCAP0001"
DOMAIN = b"trnm.migration.cutover-agreement.v0"
WORK = 1448
MAX = (1 << 64) - 1


def sha(raw):
    return sha256(raw).hexdigest()


def original(cases):
    before = [sha(p.read_bytes()) for p in BIND]
    rustc, cargo = os.environ.get("RUSTC", "rustc"), os.environ.get("CARGO", "cargo")
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    version = subprocess.check_output([rustc, "--version"], env=env, timeout=15)
    if not version.startswith(b"rustc 1.95.0 (59807616e "):
        raise ValueError("expected original pinned Rust compiler")
    with tempfile.TemporaryDirectory(prefix="trnm-cutover-pin-original-") as tmp:
        target, exe = Path(tmp) / "target", Path(tmp) / "original-cutover-pin"
        build = subprocess.run([cargo, "build", "--locked", "--offline", "--manifest-path",
                                str(WORKSPACE), "-p", "trnm-state-import", "--lib", "--target-dir",
                                str(target), "--message-format=json"], env=env, capture_output=True,
                               check=True, timeout=180)
        [item] = [v for v in map(json.loads, build.stdout.splitlines())
                  if v["reason"] == "compiler-artifact" and v["target"]["name"] == "trnm_state_import"]
        if item["features"] or Path(item["target"]["src_path"]) != ORIGINAL:
            raise ValueError("unexpected original crate source or feature identity")
        [lib] = [Path(x) for x in item["filenames"] if x.endswith(".rlib")]
        library = sha(lib.read_bytes())
        subprocess.run([rustc, "--edition=2024", "-O", str(REFERENCE), "--extern",
                        f"trnm_state_import={lib}", "-L", f"dependency={target / 'debug/deps'}",
                        "-o", str(exe)], env=env, capture_output=True, check=True, timeout=30)
        wire = b"".join(cases)
        result = subprocess.run([exe], input=wire, env=env, capture_output=True, check=True, timeout=15)
        if (result.stderr or len(result.stdout) != 97*len(cases)
                or before != [sha(p.read_bytes()) for p in BIND]
                or library != sha(lib.read_bytes())):
            raise ValueError("changed or incomplete original agreement evidence")
        print(json.dumps({"original_comparisons": len(cases), "original_source": before[2],
                          "adapter": before[1], "cargo_lock": before[-1], "library": library,
                          "oracle_executable": sha(exe.read_bytes()), "oracle_input": sha(wire),
                          "oracle_stdout": sha(result.stdout)}, sort_keys=True), flush=True)
        return [result.stdout[i:i+97] for i in range(0, len(result.stdout), 97)]


def digest(fields):
    parts = (DOMAIN, fields[:32], fields[32:64], fields[64:96],
             fields[96:104], fields[104:112], fields[112:144])
    return sha256(b"".join(struct.pack(">Q", len(p)) + p for p in parts)).digest()


def corpus():
    ids = b"".join(bytes([i])*32 for i in range(1, 4))
    signer = bytes([0x51])*32
    for signed, required in (
        (0, 0), (0, 1), (0, MAX), (1, 0), (MAX, 0),
        (1, 1), (1, 2), (1, MAX), (MAX, 1), (MAX, MAX), (MAX-1, MAX),
        ((1<<63)-1, 1<<63), (1<<63, (1<<63)-1), (1<<63, 1<<63),
        ((1<<32)-1, 1<<32), (1<<32, (1<<32)-1),
    ):
        status = 100 if signed == 0 or required == 0 else 106 if signed < required else 0
        yield ids + struct.pack(">QQ", signed, required) + signer, status
    for slot in range(3):
        invalid = ids[:slot*32] + bytes(32) + ids[(slot+1)*32:]
        for signed, required in ((1, 2), (0, MAX), (MAX, 0), (MAX, 1)):
            yield invalid + struct.pack(">QQ", signed, required) + signer, 100
    rng = random.Random(0x4D3133434150)
    for _ in range(24):
        signed = rng.randrange(1, MAX+1)
        required = rng.randrange(1, MAX+1)
        yield rng.randbytes(96) + struct.pack(">QQ", signed, required) + rng.randbytes(32), (
            0 if signed >= required else 106)


class StateImportCutoverAgreementPin(unittest.TestCase):
    def test_original_error_order_threshold_and_distinct_agreement_domain(self):
        cases = list(corpus())
        results = original([raw for raw, _ in cases])
        native = []
        good = None
        for (raw, status), row in zip(cases, results, strict=True):
            self.assertEqual(row[0], status)
            fields = raw[:112] + row[1:33]
            if status:
                self.assertEqual(row[1:], bytes(96))
                # An unrelated pin must not eclipse original bad-value or insufficient status.
                native.append((TAG + fields + bytes([0x6d])*32, status))
                continue
            pin = row[33:65]
            self.assertEqual(pin, digest(fields))
            self.assertNotEqual(pin, row[65:97])
            good = good or TAG + fields + pin
            native.extend(((TAG + fields + pin, 0), (TAG + fields + row[65:97], 107)))
        self.assertIsNotNone(good)
        for offset in range(8, 184):
            change = good[:offset] + bytes([good[offset] ^ 1]) + good[offset+1:]
            if offset < 104 or offset >= 120:
                native.append((change, 107))
        native.extend((raw, 100) for raw in (b"", TAG, good[:-1], good+b"x", b"X"+good[1:]))
        out, work = b"o"*79, b"w"*(WORK+23)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",),
                                                             backend=backend) as module:
                capsules = [(raw, out, work, status) for raw, status in native]
                capsules += [(good, b"", work[:WORK-1], 102), (good, b"", work, 0),
                             (b"", b"", b"", 100),
                             (TAG+cases[6][0][:112]+bytes(64), b"", b"", 106)]
                for i in range(0, len(capsules), 24):
                    chunk = capsules[i:i+24]
                    answers = module.call_many([("f0", [raw, o, w]) for raw, o, w, _ in chunk])
                    for (raw, o, w, wanted), got in zip(chunk, answers, strict=True):
                        got.require_returned()
                        self.assertEqual(got.value, wanted)
                        self.assertEqual(got.arguments[:2], [raw, o])
                        self.assertEqual(got.arguments[2][WORK:], w[WORK:])
                        if wanted in (100, 102, 106):
                            self.assertEqual(got.arguments[2], w)
                print(json.dumps({"backend": backend, "artifact": module.artifact_sha256,
                                  "native_cases": len(capsules), "publication": False},
                                 sort_keys=True), flush=True)
