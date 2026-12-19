"""Execute real original RelayAuthEnvelope methods against both HIA emitters."""
from __future__ import annotations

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
SOURCE = ROOT / "hia/src/types/relay_auth_values.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-types/src/relay.rs"
ADAPTER = Path(__file__).with_name("rust_relay_auth_values_reference.rs")
MAGIC = b"RLAV0001"
SCRATCH = 1536
MAX_FRAME = 1 << 20
MAX_PAYLOAD = 2 << 20
U64 = struct.Struct("<Q")
SUPPORTED = ("TASK_ACCEPT", "INPUT_CHUNK", "RESULT_META", "RESULT_POINTER", "ACK", "ERROR", "CLOSE")
DEFAULT_FIELDS = ("p2p-v0.2", "test-chain", "task-1", "session-1", "INPUT_CHUNK", "alice", "bob", "nonce-1", "ff" * 32)


def request(op=0, fields=DEFAULT_FIELDS, *, seq=7, timestamp=11, payload=b"payload", signature="ignored"):
    encoded = [value.encode() if isinstance(value, str) else value for value in fields]
    signature = signature.encode() if isinstance(signature, str) else signature
    return (MAGIC + U64.pack(op) + U64.pack(seq) + timestamp.to_bytes(16, "little")
            + b"".join(U64.pack(len(value)) for value in encoded)
            + U64.pack(len(payload)) + U64.pack(len(signature))
            + b"".join(encoded) + payload + signature)


def payload_request(payload):
    return MAGIC + U64.pack(2) + payload


def build_original(directory):
    configured = os.environ.get("TRNM_HIA_RUST_TYPES_RLIB")
    if not configured:
        raise RuntimeError("TRNM_HIA_RUST_TYPES_RLIB must identify the actual unchanged original crate")
    library = Path(configured).resolve(strict=True)
    deps = library.parent / "deps"
    if not deps.is_dir():
        raise RuntimeError("original trnm-types dependency directory is missing")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "--version"], capture_output=True, check=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise RuntimeError("RelayAuthEnvelope reference requires the locked Rust compiler")
    original = ORIGINAL.read_bytes()
    binary = directory / "relay-original"
    subprocess.run(["rustc", "--edition=2021", "-Dwarnings", "-Cstrip=symbols", str(ADAPTER),
                    "--extern", "trnm_types=" + str(library), "-L", "dependency=" + str(deps),
                    "-o", str(binary)], capture_output=True, check=True, timeout=30)
    if ORIGINAL.read_bytes() != original:
        raise RuntimeError("original relay source changed during reference build")
    return binary


class RelayAuthValuesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                       check=True, capture_output=True, timeout=20)
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-relay-values-")))
        cls.reference = build_original(cls.work)
        cls.modules = {mode: cls.enterClassContext(NativeModule(SOURCE, backend=mode, byte_exports=("f0",),
                       **({"max_input_extent": MAX_PAYLOAD + 17} if mode == "selfhost" else {})))
                       for mode in ("direct", "selfhost")}
        if len({module.artifact_sha256 for module in cls.modules.values()}) != 2:
            raise AssertionError("expected independent direct and selfhost images")

    def original(self, requests):
        stream = b"".join(U64.pack(len(value)) + value for value in requests)
        result = subprocess.run([self.reference], input=stream, capture_output=True, check=True, timeout=30)
        self.assertEqual(result.stderr, b"")
        output, pos = [], 0
        for _ in requests:
            extent, = U64.unpack_from(result.stdout, pos)
            pos += 8
            output.append(result.stdout[pos:pos + extent])
            pos += extent
        self.assertEqual(pos, len(result.stdout))
        return output

    def compare(self, requests, *, modes=("direct", "selfhost")):
        expected = self.original(requests)
        for mode in modes:
            module = self.modules[mode]
            for start in range(0, len(requests), 24):
                batch = list(zip(requests[start:start + 24], expected[start:start + 24], strict=True))
                args = [(wire, b"\xa5" * (8 + len(value) + 17), b"\xd3" * (SCRATCH + 11))
                        for wire, value in batch]
                calls = module.call_many([("f0", list(row)) for row in args], timeout=30)
                for index, (call, (wire, value), (_, before, scratch)) in enumerate(zip(calls, batch, args, strict=True), start):
                    with self.subTest(mode=mode, index=index):
                        call.require_returned()
                        self.assertEqual(call.value, 0)
                        self.assertEqual(call.arguments[0], wire)
                        prefix = U64.pack(len(value)) + value
                        self.assertEqual(call.arguments[1], prefix + before[len(prefix):])
                        self.assertEqual(call.arguments[2][SCRATCH:], scratch[SCRATCH:])
        return expected

    def refuse(self, rows, *, modes=("direct", "selfhost")):
        for mode in modes:
            for start in range(0, len(rows), 24):
                batch = rows[start:start + 24]
                calls = self.modules[mode].call_many([
                    ("f0", [wire, b"\xa5" * output, b"\xd3" * scratch])
                    for wire, output, scratch, _ in batch])
                for index, (call, (wire, output, scratch, code)) in enumerate(zip(calls, batch, strict=True), start):
                    with self.subTest(mode=mode, index=index):
                        call.require_returned()
                        self.assertEqual(call.value, code)
                        self.assertEqual(call.arguments[0], wire)
                        self.assertEqual(call.arguments[1], b"\xa5" * output)
                        self.assertEqual(call.arguments[2][SCRATCH:], b"\xd3" * max(0, scratch - SCRATCH))

    def test_original_current_and_legacy_signing_domains_all_integer_widths(self):
        integers = (0, 1, 9, 10, 99, 100, 2**32 - 1, 2**32, 2**53 + 1, 2**63, 2**64 - 1)
        timestamps = (0, 1, 10, 2**64 - 1, 2**64, 2**64 + 1, 2**96, 2**127, 2**128 - 1)
        requests = [request(op, seq=seq, timestamp=timestamp)
                    for op in (0, 1) for seq in integers for timestamp in timestamps]
        answers = self.compare(requests)
        self.assertTrue(answers[0].startswith(b"TRNM_P2P_V1|test-chain|INPUT_CHUNK|p2p-v0.2|"))
        self.assertTrue(answers[len(answers) // 2].startswith(b"p2p-v0.2|task-1|session-1|0|0|INPUT_CHUNK|"))

    def test_typed_unicode_delimiters_empty_and_ignored_fields_match_original(self):
        rng = random.Random(0x524C4156)
        atoms = ["", "|", "a|b", "\0", "\r\n", "π", "汉字", "🧠", "e\u0301", "\u202e", "\ufeff", "p2p-v0.1"]
        rows = []
        for idx in range(48):
            fields = ["".join(rng.choices(atoms, k=rng.randrange(5))) for _ in range(9)]
            rows.extend(request(op, fields, seq=rng.getrandbits(64), timestamp=rng.getrandbits(128),
                                payload=rng.randbytes(idx), signature="|ignored\0🧠") for op in (0, 1, 3))
        self.compare(rows)
        # Payload and signature are excluded by both original signing methods.
        for op in (0, 1):
            got = self.compare([request(op, payload=b"", signature=""),
                                request(op, payload=bytes(range(256)), signature="ignored|different")])
            self.assertEqual(*got)
        # Only the current transcript includes chain_id.
        fields = list(DEFAULT_FIELDS)
        fields[1] = "another-chain"
        got = self.compare([request(1), request(1, fields), request(0), request(0, fields)])
        self.assertEqual(got[0], got[1])
        self.assertNotEqual(got[2], got[3])

    def test_all_original_message_kinds_and_exact_case_sensitive_matches(self):
        kinds = list(SUPPORTED) + ["", "ack", "Error", "CLOSE\0", "INPUT_CHUNK ", " RESULT_META", "TASK_ACCEPTx"]
        kinds += [kind[:at] + chr(ord(kind[at]) ^ 1) + kind[at + 1:]
                  for kind in SUPPORTED for at in range(len(kind))]
        rows = []
        for kind in kinds:
            fields = list(DEFAULT_FIELDS)
            fields[4] = kind
            rows.append(request(3, fields))
        actual = self.compare(rows)
        self.assertEqual(actual, [bytes([kind in SUPPORTED] * 2) for kind in kinds])

    def test_payload_sha256_raw_bytes_and_block_padding_edges(self):
        sizes = (0, 1, 2, 55, 56, 63, 64, 65, 119, 120, 127, 128, 129, 255, 256, 1024, 4096)
        payloads = [bytes((j * 131 + 7) % 256 for j in range(size)) for size in sizes]
        self.assertEqual(self.compare([payload_request(p) for p in payloads]),
                         [hashlib.sha256(p).hexdigest().encode() for p in payloads])

    def test_maximum_profiles_and_real_original_larger_contrast(self):
        fields = [""] * 9
        fields[0] = "v" * (MAX_FRAME - 128)
        rows = [request(op, fields, seq=2**64 - 1, timestamp=2**128 - 1, payload=b"", signature="")
                for op in (0, 1)]
        self.assertEqual([len(row) for row in rows], [MAX_FRAME] * 2)
        self.compare(rows)
        self.compare([payload_request(b"\xa7" * (MAX_FRAME - 16))])
        full = payload_request(b"\xb6" * MAX_PAYLOAD)
        self.compare([full], modes=("selfhost",))
        larger = full + b"x"
        self.assertEqual(self.original([larger])[0], hashlib.sha256(larger[16:]).hexdigest().encode())
        self.refuse([(larger, 80, SCRATCH, 105)], modes=("selfhost",))
        # The Rust typed string methods also accept larger values; the profile
        # explicitly refuses rather than silently truncating an original value.
        fields[0] += "x"
        oversized = request(0, fields, payload=b"", signature="")
        self.assertIn(fields[0].encode(), self.original([oversized])[0])
        self.refuse([(oversized, 100, SCRATCH, 105)], modes=("selfhost",))

    def test_complete_framing_unicode_refusal_and_output_atomicity(self):
        wire = request()
        rows = [(wire[:size], 512, SCRATCH + 3, 100) for size in range(len(wire))]
        rows += [(wire + b"x", 512, SCRATCH, 100), (b"RLAV0002" + wire[8:], 512, SCRATCH, 101),
                 (wire[:8] + U64.pack(4) + wire[16:], 512, SCRATCH, 101)]
        for at in range(40, 128, 8):
            for invalid in (len(wire), 2**63, 2**64 - 1):
                bad = wire[:at] + U64.pack(invalid) + wire[at + 8:]
                rows.append((bad, 512, SCRATCH, 100))
        self.refuse(rows)
        for index in range(9):
            for malformed in (b"\x80", b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82"):
                fields = list(DEFAULT_FIELDS)
                fields[index] = malformed
                self.refuse([(request(0, fields), 512, SCRATCH, 103)])
        self.refuse([(request(signature=b"\xff"), 512, SCRATCH, 103)])
        candidates = [request(0), request(1), request(3), payload_request(b"data")]
        expected = self.original(candidates)
        short = []
        for item, answer in zip(candidates, expected, strict=True):
            for capacity in (0, 7, 8, len(answer) + 7):
                short.append((item, capacity, SCRATCH, 102))
            for capacity in (0, 1208, SCRATCH - 1):
                short.append((item, len(answer) + 8, capacity, 102))
        self.refuse(short)


if __name__ == "__main__":
    unittest.main()
