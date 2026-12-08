"""Exact original weighted signer commitment, not attestation verification."""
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
SOURCE = ROOT / "hia/src/state_import/cutover_signer_fold.hepta"
REFERENCE = ROOT / "hia/tests/rust_state_import_cutover_signer_fold_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-state-import/src/lib.rs"
WORKSPACE = ROOT / "trillionnium/Cargo.toml"
MANIFEST = ORIGINAL.parents[1] / "Cargo.toml"
LOCK = WORKSPACE.with_name("Cargo.lock")
TAG = b"NCFS0001"
DOMAIN = b"trnm.migration.cutover-signers.v0"
MAX_U64 = (1 << 64) - 1
WORK = 1248


def digest(data):
    return sha256(data).hexdigest()


def oracle(cases):
    setup = (SOURCE, REFERENCE, ORIGINAL, MANIFEST, WORKSPACE, LOCK)
    snapshot = [digest(p.read_bytes()) for p in setup]
    with tempfile.TemporaryDirectory(prefix="trnm-cutover-signer-oracle-") as tmp:
        base = Path(tmp)
        target = base / "locked-target"
        rustc, cargo = os.environ.get("RUSTC", "rustc"), os.environ.get("CARGO", "cargo")
        env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
               "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
        rust_version = subprocess.check_output([rustc, "--version"], env=env, timeout=15)
        if not rust_version.startswith(b"rustc 1.95.0 (59807616e "):
            raise ValueError("expected exact Rust 1.95.0 original cutover verifier")
        command = [cargo, "build", "--locked", "--offline", "--manifest-path", str(WORKSPACE),
                   "-p", "trnm-state-import", "--lib", "--target-dir", str(target),
                   "--message-format=json"]
        built = subprocess.run(command, env=env, capture_output=True, check=True, timeout=180)
        [unit] = [item for item in map(json.loads, built.stdout.splitlines())
                  if item["reason"] == "compiler-artifact" and item["target"]["name"] == "trnm_state_import"]
        if unit["features"] or Path(unit["target"]["src_path"]) != ORIGINAL:
            raise ValueError("incorrect original StateImport namespace/features")
        [rlib] = [Path(name) for name in unit["filenames"] if name.endswith(".rlib")]
        library_sha = digest(rlib.read_bytes())
        exe = base / "original-cutover-signers"
        subprocess.run([rustc, "--edition=2024", "-O", str(REFERENCE),
                        "--extern", f"trnm_state_import={rlib}", "-L",
                        f"dependency={target / 'debug/deps'}", "-o", str(exe)],
                       env=env, check=True, capture_output=True, timeout=30)
        wire = b"".join(struct.pack("<Q", len(case)) + case for case in cases)
        results = subprocess.run([exe], input=wire, env=env, check=True,
                                 capture_output=True, timeout=15)
        if (results.stderr or len(results.stdout) != 44 * len(cases)
                or snapshot != [digest(p.read_bytes()) for p in setup]
                or library_sha != digest(rlib.read_bytes())):
            raise ValueError("incomplete or changed original signer evidence")
        print(json.dumps({"original_build_sha256": library_sha, "original_source": snapshot[2],
                          "original_adapter": snapshot[1], "locked_cargo": snapshot[-1],
                          "oracle_executable": digest(exe.read_bytes()),
                          "input_sha256": digest(wire), "stdout_sha256": digest(results.stdout),
                          "actual_original_rows": len(cases)}, sort_keys=True), flush=True)
        return [results.stdout[i:i+44] for i in range(0, len(results.stdout), 44)]


def row(name, weight):
    return name + weight.to_bytes(8, "big")


def key(number):
    return number.to_bytes(32, "big")


def corpus():
    rng = random.Random(0x4D3133434653)
    base = row(key(1), 1) + row(key(256), 256)
    good = [
        base, row(key(1), MAX_U64), row(key(1), MAX_U64-1) + row(key(2), 1),
        row(b"\x01" + bytes(31), (1 << 63)) + row(b"\x80" + bytes(31), 1),
        b"".join(row(key(i), i + 11) for i in range(1, 1025)),
    ]
    for count in (1, 2, 3, 7, 8, 11, 16, 31, 64):
        for _ in range(3):
            signers = sorted({rng.randbytes(32) for _ in range(count)})
            good.append(b"".join(row(signer, rng.randrange(1, 1 << 37)) for signer in signers))
    bad = [
        (b"", 100), (row(key(0), 1), 100), (row(key(1), 0), 100),
        (row(key(1), 1) + row(key(1), 2), 100),
        (row(key(1), MAX_U64) + row(key(2), 1), 108),
        (row(key(1), 1) + row(key(2), MAX_U64), 108),
        (b"".join(row(key(i), 1) for i in range(1, 1026)), 100),
        (good[4][:-8] + bytes(8), 100),
    ]
    return good, bad


def frame(raw):
    return TAG + struct.pack("<Q", len(raw)//40) + raw


class StateImportCutoverSignerFold(unittest.TestCase):
    def test_original_weight_and_digest_with_both_native_backends(self):
        valid, invalid = corpus()
        # The original sorts; the private leaf requires canonical input.
        reverse = valid[0][40:] + valid[0][:40]
        observations = oracle(valid + [raw for raw, _ in invalid] + [reverse])
        expected = []
        for raw, found in zip(valid, observations[:len(valid)], strict=True):
            weight = sum(int.from_bytes(raw[i+32:i+40], "big") for i in range(0, len(raw), 40))
            pair = struct.pack("<Q", weight) + sha256(DOMAIN + raw).digest()
            self.assertEqual(found, b"\x00"*4 + pair)
            expected.append((frame(raw), 0, pair))
        for (raw, wanted), found in zip(invalid, observations[len(valid):-1], strict=True):
            self.assertEqual(found, struct.pack("<I", wanted) + bytes(40))
            expected.append((frame(raw), wanted, None))
        self.assertEqual(observations[-1], observations[0])
        expected.append((frame(reverse), 100, None))
        good = frame(valid[0])
        expected += [(wrong, 100, None) for wrong in (
            b"", good[:15], good[:-1], good+b"!", b"x"+good[1:],
            good[:8] + struct.pack("<Q", MAX_U64) + good[16:],
            good[:8] + struct.pack("<Q", 1) + good[16:],
        )]
        out, work = b"P"*57, b"Q"*(WORK+17)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",),
                                                             backend=backend) as native:
                capsules = [(raw, out, work, status, result) for raw, status, result in expected]
                capsules += [(good, out[:39], work, 102, None),
                             (good, out, work[:WORK-1], 102, None),
                             (b"", b"", b"", 100, None)]
                for i in range(0, len(capsules), 8):
                    chunk = capsules[i:i+8]
                    outputs = native.call_many([("f0", [raw, output, scratch])
                                               for raw, output, scratch, _, _ in chunk])
                    for (raw, output, scratch, status, result), actual in zip(chunk, outputs, strict=True):
                        actual.require_returned()
                        self.assertEqual(actual.value, status)
                        self.assertEqual(actual.arguments[0], raw)
                        self.assertEqual(actual.arguments[1], output if result is None else result+output[40:])
                        self.assertEqual(actual.arguments[2][WORK:], scratch[WORK:])
                        if status:
                            self.assertEqual(actual.arguments[2], scratch)
                print(json.dumps({"backend": backend, "artifact": native.artifact_sha256,
                                  "native_comparisons": len(capsules), "max_signers": 1024},
                                 sort_keys=True), flush=True)
