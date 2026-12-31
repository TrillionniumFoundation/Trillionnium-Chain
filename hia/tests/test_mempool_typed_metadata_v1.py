"""Actual HIA machines versus the complete original default M05 public API.

No Python model substitutes for the Rust decision. Framing/arena refusals are
private ABI controls; the original public Rust API has no such wire format.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/mempool/typed_metadata_v1.hepta"
ABI = SOURCE.with_name("typed_metadata_v1_abi.json")
CRATE = ROOT / "trillionnium/crates/trnm-mempool"
REFERENCE = Path(__file__).with_name("rust_mempool_typed_metadata_v1_reference.rs")
U64 = (1 << 64) - 1
U128 = (1 << 128) - 1
MARK = b"\xa5"
SCRATCH = b"\x3c" * 37


@dataclass(frozen=True)
class Metadata:
    digest: bytes = b"\x11" * 32
    signer: bytes = b"\x22" * 32
    nonce: int = 1
    fee: int = (1 << 127) + 7
    gas: int = 99
    maximum: int = 1024
    body: bytes = b"\x00original\xff"

    def header(self):
        return struct.pack("<32s32sQ16sQQQ", self.digest, self.signer, self.nonce,
                           self.fee.to_bytes(16, "little"), self.gas,
                           self.maximum, len(self.body))


def frame(candidate=Metadata(), *, configured=1024, queued=None, probe=None,
          canonical=0, signer_status=0, absent_duplicate=False):
    mode = int(queued is not None or absent_duplicate)
    present = int(queued is not None)
    return (struct.pack("<8sQQQ", b"TMDV0001", mode, configured, present)
            + (candidate.digest if probe is None else probe)
            + candidate.header()
            + (bytes(112) if queued is None else queued.header())
            + struct.pack("<QQ", canonical, signer_status)
            + candidate.body + (b"" if queued is None else queued.body))


def original_cases():
    rows = [frame()]
    for size in (0, 1, 2, 7, 8, 31, 32, 255, 256, 1023, 1024, 1025, 4096):
        body = bytes(i % 256 for i in range(size))
        for configured in (0, max(1, size - 1), max(1, size), U64):
            rows.append(frame(replace(Metadata(), body=body, maximum=max(1, size)),
                              configured=configured))
    for field, values in {
        "nonce": (0, 1, (1 << 63) - 1, 1 << 63, U64),
        "fee": (0, 1, (1 << 64) - 1, 1 << 64, (1 << 127) - 1, 1 << 127, U128),
        "gas": (0, 1, 1 << 63, U64),
        "maximum": (0, 1, 9, 10, 11, 1024, 1 << 63, U64),
    }.items():
        for value in values:
            rows.append(frame(replace(Metadata(), **{field: value})))
    for index in range(32):
        value = bytearray(32)
        value[index] = 1 << (index % 8)
        rows.append(frame(replace(Metadata(), digest=bytes(value))))
        rows.append(frame(replace(Metadata(), signer=bytes(value))))
    rows.append(frame(replace(Metadata(), signer=bytes(32))))

    queued = replace(Metadata(), body=bytes(range(256)))
    rows.append(frame(queued, queued=queued))
    for index in range(len(queued.body)):
        body = bytearray(queued.body)
        body[index] ^= 0xff
        rows.append(frame(replace(queued, body=bytes(body)), queued=queued))
    for index in range(128):
        rows.append(frame(replace(queued, fee=queued.fee ^ (1 << index)), queued=queued))
    for index in range(32):
        signer = bytearray(queued.signer)
        signer[index] ^= 0xff
        rows.append(frame(replace(queued, signer=bytes(signer)), queued=queued))
        digest = bytearray(queued.digest)
        digest[index] ^= 0xff
        rows.append(frame(replace(queued, digest=bytes(digest)), queued=queued,
                          probe=queued.digest))
    for candidate in (
        replace(queued, nonce=0), replace(queued, nonce=U64),
        replace(queued, body=b""), replace(queued, body=queued.body[:-1]),
        replace(queued, body=queued.body + b"\0"),
        replace(queued, gas=0), replace(queued, gas=1),
        replace(queued, maximum=0), replace(queued, maximum=1),
        replace(queued, maximum=U64), replace(queued, signer=bytes(32)),
    ):
        rows.append(frame(candidate, queued=queued))

    # Simultaneous failures check actual original precedence. Every duplicate
    # fixture is initially admitted by the real public API, then preserved.
    invalid = replace(queued, nonce=0, gas=0, maximum=0, body=b"")
    changed = replace(invalid, digest=b"\x33" * 32)
    for canonical in (0, 3, 4):
        for signer_status in (0, 7, 8):
            rows.extend((frame(invalid, canonical=canonical, signer_status=signer_status),
                         frame(changed, canonical=canonical, signer_status=signer_status,
                               probe=queued.digest),
                         frame(invalid, queued=queued, canonical=canonical,
                               signer_status=signer_status),
                         frame(changed, queued=queued, canonical=canonical,
                               signer_status=signer_status, probe=queued.digest)))
    rows.append(frame(replace(invalid, signer=b"\x44" * 32), queued=queued))
    rows.append(frame(replace(Metadata(), nonce=0, gas=0), configured=1))
    rows.append(frame(replace(Metadata(), nonce=0, gas=0, maximum=1)))
    rows.append(frame(replace(Metadata(), gas=0, maximum=1)))
    for original_error in range(3, 24):
        rows.append(frame(canonical=original_error))
        rows.append(frame(signer_status=original_error))
        rows.append(frame(queued=Metadata(), canonical=original_error))
        rows.append(frame(queued=Metadata(), signer_status=original_error))

    rng = random.Random(0x544d445631)
    for index in range(256):
        body = rng.randbytes(rng.randrange(1, 257))
        original = Metadata(rng.randbytes(32), rng.randbytes(32),
                            rng.randrange(1, 1 << 64), rng.randrange(1 << 128),
                            rng.randrange(1, 1 << 64), rng.randrange(256, 1 << 64), body)
        candidate = original
        mutation = index % 8
        if mutation == 1:
            candidate = replace(original, body=body[::-1])
        elif mutation == 2:
            candidate = replace(original, nonce=0)
        elif mutation == 3:
            candidate = replace(original, gas=0)
        elif mutation == 4:
            candidate = replace(original, maximum=max(0, len(body) - 1))
        elif mutation == 5:
            candidate = replace(original, fee=original.fee ^ (1 << rng.randrange(128)))
        elif mutation == 6:
            candidate = replace(original, signer=rng.randbytes(32))
        rows.append(frame(candidate, queued=original if index % 2 else None,
                          configured=1024, canonical=3 if index % 31 == 0 else 0,
                          signer_status=7 if index % 23 == 0 else 0))
    return rows


def source_identity():
    paths = sorted((CRATE / "src").rglob("*.rs"))
    paths += [CRATE / "Cargo.toml", ROOT / "trillionnium/Cargo.lock",
              ROOT / "rust-toolchain.toml", REFERENCE, SOURCE, ABI]
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in paths}


def run_original(rows):
    toolchain = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], cwd=ROOT, check=True,
                             capture_output=True, text=True, timeout=15).stdout.split()
    if version[:2] != ["rustc", toolchain]:
        raise ValueError("Original Rust toolchain differs: " + repr(version[:2]))
    package = tomllib.loads((CRATE / "Cargo.toml").read_text())
    if package.get("dependencies") or package["features"]["default"]:
        raise ValueError("Default original crate is no longer dependency-free")
    with tempfile.TemporaryDirectory(prefix="trnm-hia-typed-metadata-rust-") as temporary:
        directory = Path(temporary)
        library = directory / "libtrnm_mempool.rlib"
        executable = directory / "original-metadata"
        commands = (
            [rustc, "--edition=2021", "--crate-name=trnm_mempool", "--crate-type=rlib",
             str(CRATE / "src/lib.rs"), "-o", str(library)],
            [rustc, "--edition=2021", str(REFERENCE), "--extern", f"trnm_mempool={library}",
             "-o", str(executable)],
        )
        for command in commands:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=120)
            if result.returncode:
                raise AssertionError(result.stderr.decode("utf-8", "replace"))
        digest = hashlib.sha256(executable.read_bytes()).hexdigest()
        request = "".join(raw.hex() + "\n" for raw in rows)
        result = subprocess.run([str(executable)], input=request, capture_output=True,
                                text=True, timeout=60, check=False)
        if result.returncode or result.stderr:
            raise AssertionError(result.stderr)
        return result.stdout.splitlines(), digest


class TypedMetadataNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = source_identity()
        cls.native = []
        cls.calls = {}
        cls.original_sha256 = None
        try:
            for backend in ("direct", "selfhost"):
                cls.native.append((backend, NativeModule(SOURCE, byte_exports=("f0",), backend=backend)))
                cls.calls[backend] = 0
        except BaseException:
            for _, native in cls.native:
                native.close()
            raise

    @classmethod
    def tearDownClass(cls):
        try:
            if source_identity() != cls.sources:
                raise AssertionError("Original or candidate source changed during qualification")
            print(json.dumps({"schema": "trnm.hia.mempool-typed-metadata-test.v1",
                              "original_executable_sha256": cls.original_sha256,
                              "actual_native_invocations": cls.calls,
                              "native_artifacts": {backend: native.artifact_sha256
                                                   for backend, native in cls.native},
                              "original_source_files": len(cls.sources)}, sort_keys=True))
        finally:
            for _, native in cls.native:
                native.close()

    def compare(self, cases):
        """cases are (wire, status, exact_success_prefix, output_extent)."""
        for backend, native in self.native:
            for start in range(0, len(cases), 48):
                batch = cases[start:start + 48]
                sent = [("f0", [raw, MARK * extent, SCRATCH])
                        for raw, _, _, extent in batch]
                observed = native.call_many(sent)
                self.calls[backend] += len(observed)
                for offset, ((raw, status, prefix, extent), answer) in enumerate(zip(batch, observed)):
                    with self.subTest(backend=backend, case=start + offset):
                        answer.require_returned()
                        self.assertEqual(answer.value, status)
                        self.assertEqual(answer.arguments[0], raw)
                        self.assertEqual(answer.arguments[2], SCRATCH)
                        expected = prefix + MARK * (extent - len(prefix)) if status == 0 else MARK * extent
                        self.assertEqual(answer.arguments[1], expected)

    def test_original_public_metadata_and_duplicate_paths(self):
        rows = original_cases()
        observed, type(self).original_sha256 = run_original(rows)
        self.assertEqual(len(observed), len(rows))
        cases = []
        for raw, line in zip(rows, observed):
            status, prefix = line.split(" ", 1)
            cases.append((raw, int(status), bytes.fromhex(prefix), 139 + struct.unpack_from("<Q", raw, 168)[0]))
        self.compare(cases)

    def test_header_and_extent_refusals_preserve_all_buffers(self):
        valid = frame()
        cases = [(valid[:length], 1, b"", 200) for length in range(304)]
        cases.extend(((valid[:-1], 1, b"", 200), (valid + b"x", 1, b"", 200)))
        for position in range(8):
            changed = bytearray(valid)
            changed[position] ^= 1
            cases.append((bytes(changed), 1, b"", 200))
        for position, value in ((8, 2), (8, U64), (24, 2), (24, 1),
                                (168, U64), (280, U64), (288, 1), (296, 2),
                                (288, 24), (296, U64),
                                (176, 1), (240, 1)):
            changed = bytearray(valid)
            struct.pack_into("<Q", changed, position, value)
            cases.append((bytes(changed), 1, b"", 200))
        for extent in (0, 1, 119, 120, 129):
            cases.append((valid, 2, b"", extent))
        body_size = len(Metadata().body)
        cases.append((valid, 0, b"TMDR0001" + Metadata().header() + Metadata().body, 120 + body_size))
        self.compare(cases)

    def test_private_snapshot_integrity_and_precedence(self):
        # These impossible/corrupted typed observations cannot be created by
        # ordinary safe Rust constructors; they have separate native controls.
        zero = replace(Metadata(), digest=bytes(32))
        cases = [(frame(zero), 6, b"", 200),
                 (frame(zero, canonical=3), 3, b"", 200),
                 (frame(absent_duplicate=True), 14, b"", 200),
                 (frame(replace(Metadata(), body=b""), absent_duplicate=True), 14, b"", 200),
                 (frame(queued=replace(Metadata(), digest=b"\x33" * 32)), 4, b"", 200),
                 (frame(queued=replace(Metadata(), signer=b"\x33" * 32)), 4, b"", 200)]
        self.compare(cases)

    def test_declared_abi_matches_native_entry(self):
        document = json.loads(ABI.read_text())
        self.assertEqual(document["schema"], "trnm.hia.mempool-typed-metadata.v1")
        self.assertEqual(document["input_header_bytes"], 304)
        self.assertEqual(document["output_header_bytes"], 120)
        self.assertEqual(document["scratch_bytes"], 0)
        self.assertFalse(document["authentication_authority"])
        self.assertFalse(document["ordinary_cargo_selection"])
        for _, native in self.native:
            entry = native.functions["f0"]
            self.assertEqual([param["type"] for param in entry["params"]],
                             ["readbuf", "mutbuf", "mutbuf"])
            self.assertEqual(entry["returns"], ["u32"])


if __name__ == "__main__":
    unittest.main()
