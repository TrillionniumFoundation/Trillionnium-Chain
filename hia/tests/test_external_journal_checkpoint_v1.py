"""Execute the HIA full-journal pin decoder against the original M03 crate."""
import hashlib
import json
import os
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

from hia.tests.native_support import NativeModule, unlinked_path

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "trillionnium"
CRATE = WORKSPACE / "crates/trnm-checkpoint-store"
SOURCE = ROOT / "hia/src/checkpoint_store/external_journal_checkpoint_v1.hepta"
ADAPTER = ROOT / "hia/tests/rust_external_journal_checkpoint_v1_reference.rs"
WORK = 1264
OUT = b"\xa5" * 45
DOMAIN = b"trnm.external-node-checkpoint.journal-export.v1\0"


def run(argv, timeout=20, **kwargs):
    return subprocess.run(argv, check=True, timeout=timeout, capture_output=True, **kwargs)


def build_original(tmp):
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    expected = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if run([rustc, "--version"]).stdout.decode().split()[1] != expected:
        raise ValueError("Original checkpoint-store requires pinned Rust")
    target = tmp / "target"
    build = run([
        cargo, "build", "--locked", "--offline", "--lib",
        "--manifest-path", str(WORKSPACE / "Cargo.toml"),
        "--target-dir", str(target), "-p", "trnm-checkpoint-store", "--message-format=json",
    ], timeout=120, env={**os.environ, "RUSTC": rustc})
    events = [json.loads(line) for line in build.stdout.splitlines()]
    [artifact] = [
        event for event in events if event["reason"] == "compiler-artifact"
        and event["target"]["name"] == "trnm_checkpoint_store"
        and event["target"]["kind"] == ["lib"]
    ]
    if (artifact["features"] or Path(artifact["manifest_path"]) != CRATE / "Cargo.toml"
            or Path(artifact["target"]["src_path"]) != CRATE / "src/lib.rs"):
        raise ValueError("Unexpected original checkpoint-store build source or profile")
    [library] = [unlinked_path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
    executable = tmp / "reference"
    run([
        rustc, "--edition=2021", "-O", str(ADAPTER),
        "--extern", f"trnm_checkpoint_store={library}",
        "-L", f"dependency={target / 'debug/deps'}", "-o", str(executable),
    ])
    return executable


def seal(body):
    return body + hashlib.sha256(DOMAIN + len(body).to_bytes(8, "big") + body).digest()


def encode(count, root):
    return seal(b"TRNMCPX1\x01\0\0\0" + count.to_bytes(8, "big") + root)


def corpus():
    empty = encode(0, bytes(32))
    full = encode((1 << 64) - 1, bytes(range(32)))
    cases = [(empty, 0, empty[12:52]), (full, 0, full[12:52])]
    rng = random.Random(0x43505831)
    for pos in range(32):
        root = bytearray(32)
        root[pos] = 1 << (pos % 8)
        raw = encode(1 << (pos * 2), root)
        cases.append((raw, 0, raw[12:52]))
        invalid = encode(0, root)
        cases.append((invalid, 101, b""))
    for _ in range(12):
        raw = encode(rng.getrandbits(64) or 1, rng.randbytes(32))
        cases.append((raw, 0, raw[12:52]))
    cases.extend((encode(count, bytes(32)), 101, b"") for count in (1, 1 << 63, (1 << 64) - 1))
    # Mutating a count, root or trailer byte without resealing must not
    # reach the semantic check. Reseal bad headers to isolate their checks.
    for pos in range(len(full)):
        wrong = full[:pos] + bytes([full[pos] ^ 0x80]) + full[pos + 1:]
        cases.append((wrong, 100, b""))
        if pos < 12:
            cases.append((seal(wrong[:52]), 100, b""))
    # Invalid shape plus invalid checksum reports encoding before shape.
    shape = encode(0, bytes(range(32)))
    cases += [(shape[:-1] + bytes([shape[-1] ^ 1]), 100, b""),
              (b"", 100, b""), (empty[:-1], 100, b""), (full + b"\0", 100, b"")]
    return cases


class ExternalJournalCheckpointV1Tests(unittest.TestCase):
    def test_locked_original_exact_decode(self):
        paths = (
            WORKSPACE / "Cargo.toml", WORKSPACE / "Cargo.lock", CRATE / "Cargo.toml",
            CRATE / "src/lib.rs", CRATE / "src/journal_checkpoint_v1.rs", ADAPTER,
        )

        def source_hashes():
            return tuple(hashlib.sha256(p.read_bytes()).digest() for p in paths)

        before = source_hashes()
        cases = corpus()
        wire = b"".join(struct.pack("<I", len(raw)) + raw for raw, _, _ in cases)
        with tempfile.TemporaryDirectory(prefix="m03-original-journal-pin-") as temp:
            oracle = build_original(Path(temp))
            observations = run([oracle], input=wire)
        self.assertEqual(observations.stderr, b"")
        self.assertEqual(observations.stdout, b"".join(bytes([rc]) + exact for _, rc, exact in cases))
        self.assertEqual(source_hashes(), before)

    def check_native(self, backend):
        vectors = [(raw, rc, exact, WORK + 9, len(OUT)) for raw, rc, exact in corpus()]
        valid = corpus()[0][0]
        vectors += [(valid, 102, b"", WORK - 1, len(OUT)), (valid, 102, b"", WORK, 39)]
        with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
            results = module.call_many([
                ("f0", [raw, OUT[:size], b"\x6d" * scratch])
                for raw, _, _, scratch, size in vectors
            ], timeout=50)
        self.assertEqual(len(results), len(vectors))
        for i, (result, (raw, rc, exact, scratch, size)) in enumerate(zip(results, vectors)):
            with self.subTest(vector=i):
                self.assertEqual(result.require_returned().value, rc)
                self.assertEqual(result.arguments[:2], [raw, exact + OUT[len(exact):size]])
                self.assertEqual(result.arguments[2][WORK:], b"\x6d" * max(0, scratch - WORK))

    def test_direct_native(self):
        self.check_native("direct")

    def test_selfhost_native(self):
        self.check_native("selfhost")
