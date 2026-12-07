"""Execute the typed quorum kernel against the original Rust release reader."""

import hashlib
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
SOURCE = ROOT / "hia/src/consensus/release_finality_quorum.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_quorum_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-pon-node/src/release_finality.rs"
CRYPTO = ROOT / "trillionnium/crates/trnm-crypto-primitives/src/lib.rs"
LOCK = ROOT / "trillionnium/Cargo.lock"
U63 = 1 << 63
U64 = (1 << 64) - 1
MAGIC = b"RLFQ0001"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(args, *, env, timeout, stdin=None):
    return subprocess.run(
        args, env=env, timeout=timeout, input=stdin,
        check=True, capture_output=True, text=True,
    )


def build_reference(directory):
    cargo, rustc = os.environ.get("CARGO", "cargo"), os.environ.get("RUSTC", "rustc")
    env = {
        **os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
        "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_INCREMENTAL": "0",
    }
    if not invoke([rustc, "--version"], env=env, timeout=10).stdout.startswith(
        "rustc 1.95.0 (59807616e "
    ):
        raise ValueError("Expected the locked Rust 1.95.0 toolchain")
    target = Path(os.environ.get("TRNM_HIA_RELEASE_FINALITY_CARGO_TARGET",
                                 str(directory / "target"))).resolve()
    build = invoke([
        cargo, "build", "--locked", "--offline",
        "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"),
        "-p", "trnm-pon-node", "--lib", "--target-dir", str(target),
        "--message-format=json",
    ], env=env, timeout=360)
    events = [json.loads(line) for line in build.stdout.splitlines()]

    def library(name, *, expected_features=None):
        (artifact,) = [
            record for record in events if record.get("reason") == "compiler-artifact"
            and record["target"]["name"] == name and record["target"]["kind"] == ["lib"]
        ]
        if expected_features is not None and artifact["features"] != expected_features:
            raise ValueError("Unexpected retained release library features")
        (path,) = [Path(value) for value in artifact["filenames"] if value.endswith(".rlib")]
        return path

    original = library("trnm_pon_node", expected_features=["default"])
    crypto = library("trnm_crypto_primitives")
    executable = directory / "reference"
    invoke([
        rustc, "--edition=2021", "-O", str(REFERENCE),
        "--extern", f"trnm_pon_node={original}",
        "--extern", f"trnm_crypto_primitives={crypto}",
        "-L", f"dependency={target / 'debug/deps'}",
        "-o", str(executable),
    ], env=env, timeout=30)
    return executable, original, crypto, env


def frame(f, q, rows):
    return MAGIC + struct.pack("<QQ", f, q) + b"".join(rows)


def cases(keys):
    # Exercise all supported member counts and both transition inequalities at
    # the exact integer floors, including empty and oversized committees.
    for n in range(34):
        smallest_safe_intersection = (n + n // 3) // 2 + 1
        for f, q in (
            (0, 1), (0, n), (0, n + 1), (0, 0),
            (n // 3, smallest_safe_intersection - 1),
            (n // 3, smallest_safe_intersection),
            ((n - 1) // 3 if n else 0, n - n // 3),
            (n // 3 + 1, n), (U63 - 1, n), (U63, n),
            (0, U63 - 1), (0, U63), (U64, U64),
        ):
            yield f, q, keys[:n]
    yield 1, 3, keys[:4]
    yield 1, 3, (keys[0], keys[1], keys[1], keys[3])
    yield 1, 3, (keys[1], keys[0], keys[2], keys[3])
    yield 1, 3, (keys[0], keys[1], keys[3], keys[2])
    for i in range(31):
        shuffled = list(keys[:32])
        shuffled[i], shuffled[i + 1] = shuffled[i + 1], shuffled[i]
        yield 10, 22, tuple(shuffled)
    rng = random.Random(0x524C4651)
    for _ in range(128):
        n = rng.randrange(1, 34)
        keys_here = tuple(sorted(rng.sample(keys, n)))
        yield rng.randrange(n + 1), rng.randrange(n + 2), keys_here


class ReleaseFinalityQuorumTests(unittest.TestCase):
    def test_actual_retained_committee_stage_and_native_emitters(self):
        pinned = (ORIGINAL, CRYPTO, LOCK, REFERENCE)
        before = tuple(map(digest, pinned))
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-quorum-") as tmp:
            executable, original, crypto, env = build_reference(Path(tmp))
            key_result = invoke([str(executable), "--keys"], env=env, timeout=15)
            self.assertFalse(key_result.stderr)
            keys = tuple(sorted(bytes.fromhex(line) for line in key_result.stdout.splitlines()))
            self.assertEqual(len(keys), 33)
            self.assertEqual(len(set(keys)), 33)
            self.assertTrue(all(len(key) == 32 for key in keys))
            samples = list(cases(keys))
            wire = "".join(
                " ".join((str(f), str(q), *(key.hex() for key in keys_here))) + "\n"
                for f, q, keys_here in samples
            )
            observation = invoke([str(executable)], env=env, timeout=60, stdin=wire)
            self.assertFalse(observation.stderr)
            answers = list(map(int, observation.stdout.splitlines()))
            self.assertEqual(len(answers), len(samples))
            self.assertEqual(set(answers), {0, 16, 17})
            print(json.dumps({
                "original_sha256": before[0], "original_crypto_sha256": before[1],
                "locked_cargo_sha256": before[2], "oracle_source_sha256": before[3],
                "original_node_artifact_sha256": digest(original),
                "original_crypto_artifact_sha256": digest(crypto),
                "oracle_artifact_sha256": digest(executable),
                "oracle_input_sha256": hashlib.sha256(wire.encode()).hexdigest(),
                "oracle_output_sha256": hashlib.sha256(observation.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(before, tuple(map(digest, pinned)))

        wire_frames = [frame(*item) for item in samples]
        fixture = frame(1, 3, keys[:4])
        format_errors = [b"", fixture[:23], fixture[:-1], fixture + b"\0",
                         bytes([fixture[0] ^ 1]) + fixture[1:]]
        expected = list(zip(wire_frames, answers, strict=True)) + [
            (value, 1) for value in format_errors
        ]
        # Long equal key prefixes exercise exact byte ordering within HIA.
        # Synthetic points here test this byte interface only; real key
        # validity is established by the caller in the Rust differential.
        key_prefix = b"\xa5" * 31
        low, high = key_prefix + b"\x00", key_prefix + b"\xff"
        expected += [
            (frame(0, 2, (low, high)), 0),
            (frame(0, 2, (high, low)), 17),
            (frame(0, 2, (low, low)), 17),
        ]

        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                canaries = (b"\xab" * 15, b"\xcc" * 19)
                invocations = [("f0", [data, *canaries]) for data, _ in expected]
                invocations += [("f0", [fixture, b"", b""])]
                actual = native.call_many(invocations)
                for actual_call, (_, arguments), (_, status) in zip(
                    actual[:-1], invocations[:-1], expected, strict=True
                ):
                    self.assertEqual(actual_call.require_returned().value, status)
                    self.assertEqual(actual_call.arguments, arguments)
                self.assertEqual(actual[-1].require_returned().value, 0)
                self.assertEqual(actual[-1].arguments, [fixture, b"", b""])
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "original_compared": len(samples),
                    "local_abi_and_byte_order_cases": len(actual) - len(samples),
                }, sort_keys=True), flush=True)
