"""Actual Rust proof-ingress policy versus both pinned HIA native backends."""
from itertools import product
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
SOURCE = ROOT / "hia/src/transport/proof_ingress_decision.hepta"
REFERENCE = ROOT / "hia/tests/rust_transport_proof_ingress_decision_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-transport/src/proof_admission.rs"
MAGIC = b"TPID0001"
ZERO = bytes(32)
A, B, C, D = (bytes([i]) * 32 for i in range(1, 5))
# Isolate identity comparisons at the final byte, not only the first.
X, Y, Z = (bytes(31) + bytes([i]) for i in range(1, 4))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frame(lane, stopped, peer, digest, held):
    return (MAGIC + bytes([lane, stopped]) + bytes(6) + peer + digest
            + b"".join(bytes([kind]) + key + tag for kind, key, tag in held))


def corpus():
    first, second, third = (0, A, X), (0, A, Y), (0, B, Z)
    local = (1, ZERO, X)
    for held in (
        (), (first,), (local,), (first, second), (first, third),
        (first, second, third), (first, second, third, local),
        (local, first, second, third), (first, local, second),
        ((0, ZERO, ZERO), (1, ZERO, ZERO)),
    ):
        for stop, tag in product((0, 1), (ZERO, X, Y, Z, D)):
            yield frame(1, stop, ZERO, tag, held)
            for peer in (ZERO, A, B, C):
                yield frame(0, stop, peer, tag, held)
    rng = random.Random(0x54504944)
    tags = (ZERO, X, Y, Z, A, B, C, D)
    for _ in range(240):
        peers = (ZERO, A, B, C)
        used = list(rng.sample(tags, rng.randrange(4)))
        held = []
        for tag in used:
            available = [p for p in peers if sum(row[1] == p for row in held) < 2]
            held.append((0, rng.choice(available), tag))
        if rng.getrandbits(1):
            held.append((1, ZERO, rng.choice(tags)))
        rng.shuffle(held)
        lane = rng.getrandbits(1)
        yield frame(lane, rng.getrandbits(1), ZERO if lane else rng.choice(peers),
                    rng.choice(tags), held)


class TransportProofIngressDecisionTests(unittest.TestCase):
    def test_exact_original_existing_ingress_and_both_native_emitters(self):
        cases = list(corpus())
        previous = (sha(ORIGINAL), sha(REFERENCE))
        wire = "".join(value.hex() + "\n" for value in cases)
        rustc = os.environ.get("RUSTC", "rustc")
        version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                                 text=True, timeout=10).stdout
        self.assertTrue(version.startswith("rustc 1.95.0 (59807616e "), version)
        with tempfile.TemporaryDirectory(prefix="trnm-proof-ingress-reference-") as temp:
            retained, adapter = Path(temp) / "retained", Path(temp) / "adapter"
            for source, destination, extra in (
                (ORIGINAL, retained, ["--test"]), (REFERENCE, adapter, []),
            ):
                subprocess.run([rustc, "--edition=2021", "-O", *extra,
                                str(source), "-o", str(destination)],
                               check=True, capture_output=True, timeout=30)
            retained_result = subprocess.run([str(retained)], check=True, capture_output=True,
                                             text=True, timeout=30)
            self.assertIn("6 passed; 0 failed; 0 ignored;", retained_result.stdout)
            expected = subprocess.run([str(adapter)], input=wire, check=True, capture_output=True,
                                      text=True, timeout=20)
            self.assertFalse(expected.stderr)
            statuses = [int(value) for value in expected.stdout.splitlines()]
            self.assertEqual(len(statuses), len(cases))
            self.assertEqual(set(statuses), {0, 16, 17, 18, 19})
            print(json.dumps({
                "original_source_sha256": previous[0], "adapter_source_sha256": previous[1],
                "original_test_artifact_sha256": sha(retained), "adapter_sha256": sha(adapter),
                "original_tests_passed": 6,
                "retained_stdout_sha256": hashlib.sha256(retained_result.stdout.encode()).hexdigest(),
                "oracle_input_sha256": hashlib.sha256(wire.encode()).hexdigest(),
                "oracle_output_sha256": hashlib.sha256(expected.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(previous, (sha(ORIGINAL), sha(REFERENCE)))

        accepted = frame(0, 0, A, X, ())
        inconsistent = (
            ((2, ZERO, Z),),
            ((1, A, X),),
            ((1, ZERO, X), (1, ZERO, Y)),
            ((0, A, X), (0, B, X)),
            ((0, A, X), (0, A, Y), (0, A, Z)),
            ((0, A, X), (0, A, Y), (0, B, Z), (0, B, A)),
        )
        malformed = [
            b"", accepted[:79], accepted + b"x", b"x" + accepted[1:],
            accepted[:8] + b"\x02" + accepted[9:],
            accepted[:9] + b"\xff" + accepted[10:],
            accepted[:10] + b"\x01" + accepted[11:],
            frame(1, 0, A, X, ()),
            frame(0, 0, A, X, ((0, A, X),) * 5),
        ]
        pairs = list(zip(cases, statuses, strict=True)) + [(value, 1) for value in malformed]
        pairs.extend((frame(0, stop, C, X, held), 2)
                     for held, stop in product(inconsistent, (0, 1)))
        pairs.append((accepted, 0))
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                controls = [
                    ("f0", [value, b"o" * 23, b"s" * 29]) if i < len(pairs) - 1
                    else ("f0", [value, b"", b""])
                    for i, (value, _) in enumerate(pairs)
                ]
                observations = native.call_many(controls)
                for result, (_, original_input), (_, want) in zip(
                    observations, controls, pairs, strict=True
                ):
                    self.assertEqual(result.require_returned().value, want)
                    self.assertEqual(result.arguments, original_input)
                print(json.dumps({
                    "backend": backend, "native_artifact_sha256": native.artifact_sha256,
                    "original_compared": len(cases), "local_abi_cases": len(pairs) - len(cases),
                }, sort_keys=True), flush=True)
