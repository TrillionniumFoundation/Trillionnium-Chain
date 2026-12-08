"""Actual independent original pre-signature eligibility, never acceptance."""
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/state_import/cutover_attestation_shape.hepta"
REFERENCE = ROOT / "hia/tests/rust_state_import_cutover_attestation_shape_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-state-import/src/lib.rs"
WORKSPACE = ROOT / "trillionnium/Cargo.toml"
BIND = (SOURCE, REFERENCE, ORIGINAL, ORIGINAL.parents[1] / "Cargo.toml",
        WORKSPACE, WORKSPACE.with_name("Cargo.lock"))
TAG = b"NCAS0001"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def original(cases):
    before = [sha(p.read_bytes()) for p in BIND]
    rustc, cargo = os.environ.get("RUSTC", "rustc"), os.environ.get("CARGO", "cargo")
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    version = subprocess.check_output([rustc, "--version"], env=env, timeout=15)
    if not version.startswith(b"rustc 1.95.0 (59807616e "):
        raise ValueError("expected the original pinned Rust compiler")
    with tempfile.TemporaryDirectory(prefix="trnm-attestation-shape-original-") as tmp:
        target, binary = Path(tmp) / "target", Path(tmp) / "original-shape"
        command = [cargo, "build", "--locked", "--offline", "--manifest-path", str(WORKSPACE),
                   "-p", "trnm-state-import", "--lib", "--target-dir", str(target),
                   "--message-format=json"]
        build = subprocess.run(command, env=env, capture_output=True, check=True, timeout=180)
        [unit] = [entry for entry in map(json.loads, build.stdout.splitlines())
                  if entry["reason"] == "compiler-artifact"
                  and entry["target"]["name"] == "trnm_state_import"]
        if unit["features"] or Path(unit["target"]["src_path"]) != ORIGINAL:
            raise ValueError("unexpected original crate source or features")
        [lib] = [Path(p) for p in unit["filenames"] if p.endswith(".rlib")]
        lib_hash = sha(lib.read_bytes())
        subprocess.run([rustc, "--edition=2024", "-O", str(REFERENCE), "--extern",
                        f"trnm_state_import={lib}", "-L", f"dependency={target / 'debug/deps'}",
                        "-o", str(binary)], env=env, capture_output=True, check=True, timeout=30)
        wire = b"".join(cases)
        observed = subprocess.run([binary], input=wire, env=env, capture_output=True,
                                  check=True, timeout=15)
        if (observed.stderr or len(observed.stdout) != len(cases)*2
                or [sha(p.read_bytes()) for p in BIND] != before
                or sha(lib.read_bytes()) != lib_hash):
            raise ValueError("changed or incomplete original attestation evidence")
        print(json.dumps({"original_comparisons": len(cases), "original_source": before[2],
                          "adapter": before[1], "cargo_lock": before[-1], "library": lib_hash,
                          "oracle_executable": sha(binary.read_bytes()),
                          "oracle_input": sha(wire), "oracle_stdout": sha(observed.stdout),
                          "signature_successes_possible": False}, sort_keys=True), flush=True)
        return list(zip(observed.stdout[::2], observed.stdout[1::2], strict=True))


def field(row, slot, replacement):
    p = 32*slot
    return row[:p] + replacement + row[p+32:]


def canonical(plan, root, genesis, signer, signature):
    return b"".join((plan, root, genesis, signer, plan, root, genesis, signature))


def corpus():
    seed = canonical(*(bytes([i])*32 for i in range(1, 6)))
    rows = [(seed, 0)]
    for pos in range(len(seed)):
        slot = pos // 32
        rows.append((seed[:pos] + bytes([seed[pos] ^ 0x80]) + seed[pos+1:],
                     0 if slot in (3, 7) else 100))
    for slot in range(8):
        rows.append((field(seed, slot, bytes(32)), 100))
    for slot in range(3):
        matched = field(field(seed, slot, bytes(32)), slot+4, bytes(32))
        rows.append((matched, 100))
        for offset in (0, 7, 8, 15, 16, 23, 24, 31):
            one = bytes(offset) + b"\x01" + bytes(31-offset)
            rows.append((field(field(seed, slot, one), slot+4, one), 0))
    for slot in (3, 7):
        for offset in (0, 7, 8, 15, 16, 23, 24, 31):
            one = bytes(offset) + b"\x80" + bytes(31-offset)
            rows.append((field(seed, slot, one), 0))
    rng = random.Random(0x4D3133434153)
    for _ in range(16):
        rows.append((canonical(*(rng.randbytes(32) for _ in range(5))), 0))
    return rows


class StateImportCutoverAttestationShape(unittest.TestCase):
    def test_original_callback_fence_and_pinned_native_loan_preservation(self):
        cases = corpus()
        observations = original([raw for raw, _ in cases])
        self.assertEqual(observations, [(status, int(status == 0)) for _, status in cases])
        shaped = [(TAG+raw, status) for (raw, _), (status, _) in zip(cases, observations, strict=True)]
        good = shaped[0][0]
        shaped += [(data, 100) for data in (b"", TAG, good[:-1], good+b"?", b"X"+good[1:])]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",),
                                                             backend=backend) as module:
                calls = [(raw, b"O"*43, b"W"*31, status) for raw, status in shaped]
                calls += [(good, b"", b"", 0), (good[:-1], b"", b"", 100)]
                for i in range(0, len(calls), 32):
                    chunk = calls[i:i+32]
                    answers = module.call_many([("f0", [raw, out, work])
                                                for raw, out, work, _ in chunk])
                    for (raw, out, work, status), got in zip(chunk, answers, strict=True):
                        got.require_returned()
                        self.assertEqual(got.value, status)
                        self.assertEqual(got.arguments, [raw, out, work])
                print(json.dumps({"backend": backend, "artifact": module.artifact_sha256,
                                  "native_calls": len(calls), "buffers_written": False},
                                 sort_keys=True), flush=True)
