"""Field-preflight parity with the complete unchanged Rust relay source."""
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
SOURCE = ROOT / "hia/src/types/relay_auth_preflight.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-types/src/relay.rs"
ADAPTER = Path(__file__).with_name("rust_relay_auth_preflight_reference.rs")
MAGIC = b"RLPF0001"
SCRATCH = 256
MAX_FRAME = 3 << 20
MAX_PAYLOAD = 2 << 20
U64 = struct.Struct("<Q")
U32 = struct.Struct("<I")
FIELD_NAMES = ("version", "chain_id", "task_id", "session_id", "msg_type", "from", "to", "nonce", "payload_hash")
DEFAULT_FIELDS = ("p2p-v0.2", "test-chain", "task-1", "session-1", "INPUT_CHUNK", "alice", "bob", "nonce-1", "0" * 64)
SUPPORTED = ("TASK_ACCEPT", "INPUT_CHUNK", "RESULT_META", "RESULT_POINTER", "ACK", "ERROR", "CLOSE")
WHITESPACE = tuple(map(chr, (*range(9, 14), 32, 0x85, 0xA0, 0x1680, *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000)))


def fields(**changes):
    values = dict(zip(FIELD_NAMES, DEFAULT_FIELDS, strict=True))
    values.update(changes)
    return tuple(values[name] for name in FIELD_NAMES)


def request(mode=1, values=DEFAULT_FIELDS, *, expected_chain="test-chain", seq=7, timestamp=11,
            payload=b"payload", signature=""):
    encoded = [value.encode() if isinstance(value, str) else value for value in values]
    signature = signature.encode() if isinstance(signature, str) else signature
    expected_chain = expected_chain.encode() if isinstance(expected_chain, str) else expected_chain
    return (MAGIC + U64.pack(mode) + U64.pack(seq) + timestamp.to_bytes(16, "little")
            + b"".join(U64.pack(len(value)) for value in encoded)
            + U64.pack(len(payload)) + U64.pack(len(signature)) + U64.pack(len(expected_chain)) + U64.pack(0)
            + b"".join(encoded) + payload + signature + expected_chain)


def build_original(directory):
    configured = os.environ.get("TRNM_HIA_RUST_TYPES_RLIB")
    if not configured:
        raise RuntimeError("TRNM_HIA_RUST_TYPES_RLIB must identify the actual original crate")
    library = Path(configured).resolve(strict=True)
    target = library.parent.parent
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "--version"], capture_output=True, check=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise RuntimeError("Relay field reference requires the locked Rust compiler")
    original = ORIGINAL.read_bytes()
    metadata = subprocess.run(["cargo", "metadata", "--locked", "--offline", "--format-version=1",
                               "--filter-platform", "x86_64-unknown-linux-gnu",
                               "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
                              cwd=ROOT, capture_output=True, text=True, timeout=30)
    if metadata.returncode:
        raise RuntimeError("Locked original dependency graph failed:\n" + metadata.stderr)
    graph = json.loads(metadata.stdout)
    types_manifest = ROOT / "trillionnium/crates/trnm-types/Cargo.toml"
    types_id, = [row["id"] for row in graph["packages"] if Path(row["manifest_path"]) == types_manifest]
    node, = [row for row in graph["resolve"]["nodes"] if row["id"] == types_id]
    wanted = {row["name"]: row["pkg"] for row in node["deps"] if row["name"] in {"serde", "sha2"}}
    wanted["trnm_types"] = types_id
    build = subprocess.run(["cargo", "build", "--locked", "--lib", "-p", "trnm-types",
                            "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"),
                            "--target-dir", str(target), "--message-format=json"],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
    if build.returncode:
        raise RuntimeError("Original Cargo build failed:\n" + build.stderr)
    artifacts = {}
    for line in build.stdout.splitlines():
        row = json.loads(line)
        if row.get("reason") != "compiler-artifact":
            continue
        name = row["target"]["name"]
        if name in wanted and row["package_id"] == wanted[name]:
            artifacts.setdefault(name, set()).update(path for path in row["filenames"] if path.endswith(".rlib"))
    if set(artifacts) != {"trnm_types", "serde", "sha2"} or any(len(value) != 1 for value in artifacts.values()):
        raise RuntimeError("Original Cargo dependency identities were missing or ambiguous")
    dependencies = {name: Path(next(iter(paths))).resolve(strict=True) for name, paths in artifacts.items()}
    command = ["rustc", "--edition=2021", "-Dwarnings", "-Cstrip=symbols", str(ADAPTER),
               "-L", "dependency=" + str(dependencies["serde"].parent)]
    for name, path in sorted(dependencies.items()):
        command += ["--extern", name + "=" + str(path)]
    binary = directory / "relay-preflight-original"
    command += ["-o", str(binary)]
    env = dict(os.environ, TRNM_RELAY_SOURCE=str(ORIGINAL))
    build = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
    if build.returncode:
        raise RuntimeError("Complete original relay reference failed:\n" + build.stderr)
    if ORIGINAL.read_bytes() != original:
        raise RuntimeError("Original relay source changed during reference build")
    return binary


class RelayAuthPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                       check=True, capture_output=True, timeout=20)
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-relay-preflight-")))
        cls.reference = build_original(cls.work)
        cls.modules = {mode: cls.enterClassContext(NativeModule(SOURCE, backend=mode, byte_exports=("f0",),
                       **({"max_input_extent": MAX_FRAME + 1} if mode == "selfhost" else {})))
                       for mode in ("direct", "selfhost")}
        if len({module.artifact_sha256 for module in cls.modules.values()}) != 2:
            raise AssertionError("expected independent direct and selfhost images")
        cls.native_cases = cls.native_processes = cls.original_cases = cls.original_processes = 0

    @classmethod
    def tearDownClass(cls):
        print(json.dumps({"relay_preflight": {"native_cases": cls.native_cases,
                         "native_worker_processes": cls.native_processes,
                         "original_cases": cls.original_cases, "original_processes": cls.original_processes,
                         "original_source_sha256": hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),
                         "native_artifacts": {name: module.artifact_sha256 for name, module in cls.modules.items()}}},
                         sort_keys=True), flush=True)

    def original(self, requests):
        stream = b"".join(U64.pack(len(value)) + value for value in requests)
        type(self).original_cases += len(requests)
        type(self).original_processes += 1
        result = subprocess.run([self.reference], input=stream, capture_output=True, check=True, timeout=30)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(len(result.stdout), 4 * len(requests))
        return [U32.unpack_from(result.stdout, 4 * at)[0] for at in range(len(requests))]

    def compare(self, requests, *, modes=("direct", "selfhost")):
        expected = self.original(requests)
        chunk = 1 if any(len(wire) > 65536 for wire in requests) else 24
        for mode in modes:
            for start in range(0, len(requests), chunk):
                batch = list(zip(requests[start:start + chunk], expected[start:start + chunk], strict=True))
                args = [(wire, b"\xa5" * (index % 19), b"\xd3" * (SCRATCH + 11))
                        for index, (wire, _) in enumerate(batch, start)]
                type(self).native_cases += len(batch)
                type(self).native_processes += 1
                calls = self.modules[mode].call_many([("f0", list(row)) for row in args], timeout=30)
                for index, (call, (wire, status), (_, before, scratch)) in enumerate(zip(calls, batch, args, strict=True), start):
                    with self.subTest(mode=mode, index=index):
                        call.require_returned()
                        self.assertEqual(call.value, status)
                        self.assertEqual(call.arguments[0], wire)
                        self.assertEqual(call.arguments[1], before)
                        self.assertEqual(call.arguments[2][176:], scratch[176:])
        return expected

    def refuse(self, rows, *, modes=("direct", "selfhost")):
        chunk = 1 if any(len(wire) > 65536 for wire, _, _ in rows) else 24
        for mode in modes:
            for start in range(0, len(rows), chunk):
                batch = rows[start:start + chunk]
                type(self).native_cases += len(batch)
                type(self).native_processes += 1
                calls = self.modules[mode].call_many([
                    ("f0", [wire, b"\xa5" * 17, b"\xd3" * scratch])
                    for wire, scratch, _ in batch])
                for index, (call, (wire, scratch, code)) in enumerate(zip(calls, batch, strict=True), start):
                    with self.subTest(mode=mode, index=index):
                        call.require_returned()
                        self.assertEqual(call.value, code)
                        self.assertEqual(call.arguments[0], wire)
                        self.assertEqual(call.arguments[1], b"\xa5" * 17)
                        self.assertEqual(call.arguments[2][176:], b"\xd3" * max(0, scratch - 176))

    def test_constructor_version_type_and_exact_chain_identity(self):
        rows, expected = [], []
        for mode in range(4):
            for version in ("p2p-v0.2", "p2p-v0.1", "", "P2P-v0.2", "p2p-v0.2\0", "p2p-v0.2 "):
                rows.append(request(mode, fields(version=version)))
                expected.append((0 if mode == 1 else 11) if version == "p2p-v0.2" else 1)
        self.assertEqual(self.compare(rows), expected)
        kinds = list(SUPPORTED) + ["", "ack", "Error", "CLOSE\0", "INPUT_CHUNK ", " RESULT_META", "x" * 257]
        kinds += [kind[:at] + chr(ord(kind[at]) ^ 1) + kind[at + 1:]
                  for kind in SUPPORTED for at in range(len(kind))]
        self.assertEqual(self.compare([request(values=fields(msg_type=kind)) for kind in kinds]),
                         [0 if kind in SUPPORTED else 2 for kind in kinds])
        self.assertEqual(self.compare([request(expected_chain="other-chain"), request(expected_chain=""),
                                       request(values=fields(chain_id=""), expected_chain=""),
                                       request(values=fields(chain_id="é"), expected_chain="e\u0301"),
                                       request(values=fields(chain_id="链\0id"), expected_chain="链\0id")]),
                         [4, 4, 11, 4, 0])

    def test_unicode_trim_internal_whitespace_and_delimiter_rules(self):
        missing = {"chain_id": 11, "task_id": 14, "session_id": 12, "from": 16, "to": 17, "nonce": 18, "payload_hash": 19}
        rows, expected = [], []
        for name, code in missing.items():
            base = "0" * 64 if name == "payload_hash" else "x"
            for space in WHITESPACE:
                for text in (space + base, base + space, space):
                    changes = {name: text}
                    rows.append(request(values=fields(**changes), expected_chain=text if name == "chain_id" else "test-chain"))
                    expected.append(code)
            for text in ("", "x|y", "|x", "x|"):
                rows.append(request(values=fields(**{name: text}), expected_chain=text if name == "chain_id" else "test-chain"))
                expected.append(code)
        self.assertEqual(self.compare(rows), expected)
        rows, expected = [], []
        # Rust does not trim these Unicode/control characters. Internal white
        # space is legal; the field method does not invent actor-name policy.
        for name in ("chain_id", "task_id", "session_id", "from", "to", "nonce"):
            for text in ("\u200bx", "x\u200b", "\ufeffx", "x\ufeff", "\0x", "x\0", "a\u00a0b", "a\n b", "\x1cx", "x\x1c", "\u180ex"):
                rows.append(request(values=fields(**{name: text}), expected_chain=text if name == "chain_id" else "test-chain"))
                expected.append(0)
        self.assertEqual(self.compare(rows), expected)

    def test_byte_bounds_and_typed_method_differences_from_serde(self):
        rows, expected = [], []
        for name in ("task_id", "session_id", "from", "to", "nonce"):
            code = FIELD_NAMES.index(name) + 19
            for text, status in (("x" * 256, 0), ("x" * 257, code), ("é" * 128, 0), ("é" * 129, code)):
                rows.append(request(values=fields(**{name: text})))
                expected.append(status)
        for text, status in (("0" * 256, 5), ("0" * 257, 27), ("|" + "0" * 256, 19), (" " + "0" * 256, 19)):
            rows.append(request(values=fields(payload_hash=text)))
            expected.append(status)
        for signature in ("", "x" * 256, "é" * 128, "x" * 257, "é" * 129, "x" * 512):
            rows.append(request(signature=signature))
            expected.append(0 if len(signature.encode()) <= 256 else 29)
        for chain in ("x" * 257, "链" * 400):
            rows.append(request(values=fields(chain_id=chain), expected_chain=chain))
            expected.append(0)
        self.assertEqual(self.compare(rows), expected)

    def test_original_error_priority_for_independent_simultaneous_faults(self):
        # In original evaluation order. These changes target disjoint inputs
        # except explicitly skipped pairs; no second implementation is used.
        faults = [
            ({"version": "bad"}, {}, 1), ({"msg_type": "bad"}, {}, 2),
            ({"chain_id": ""}, {}, 11), ({}, {"expected_chain": "other"}, 4),
            ({"session_id": " "}, {}, 12), ({}, {"seq": 0}, 13),
            ({"task_id": ""}, {}, 14), ({"task_id": "x" * 257}, {}, 21),
            ({"session_id": "x|y"}, {}, 12), ({"session_id": "x" * 257}, {}, 22),
            ({"from": ""}, {}, 16), ({"from": "x" * 257}, {}, 24),
            ({"to": ""}, {}, 17), ({"to": "x" * 257}, {}, 25),
            ({"nonce": ""}, {}, 18), ({"nonce": "x" * 257}, {}, 26),
            ({"payload_hash": ""}, {}, 19), ({"payload_hash": "0" * 257}, {}, 27),
            ({}, {"signature": "x" * 257}, 29),
            ({"chain_id": "x|y"}, {"expected_chain": "x|y"}, 11),
            ({"payload_hash": "A" * 64}, {}, 5),
        ]
        rows, expected = [], []
        for at, (left, options, code) in enumerate(faults):
            rows.append(request(values=fields(**left), **options))
            expected.append(code)
            for right, extra, _ in faults[at + 1:]:
                if left.keys() & right.keys() or options.keys() & extra.keys():
                    continue
                rows.append(request(values=fields(**(left | right)), **(options | extra)))
                expected.append(code)
        self.assertEqual(self.compare(rows), expected)
        # Shape precedes size within one field, and session trim precedes the
        # sequence check while the later session delimiter check follows it.
        self.assertEqual(self.compare([
            request(values=fields(task_id="x|" + "y" * 256)),
            request(values=fields(session_id="x|y"), seq=0),
            request(values=fields(session_id=" x"), seq=0),
        ]), [14, 13, 12])

    def test_hash_shape_only_and_absence_of_signature_or_replay_authority(self):
        rows, expected = [], []
        for text in ("0" * 64, "f" * 64, "0123456789abcdef" * 4, "0" * 63, "0" * 65, "A" * 64,
                     "g" + "0" * 63, "/" + "0" * 63, ":" + "0" * 63, "`" + "0" * 63):
            rows.append(request(values=fields(payload_hash=text)))
            expected.append(0 if text in {"0" * 64, "f" * 64, "0123456789abcdef" * 4} else 5)
        self.assertEqual(self.compare(rows), expected)
        ascii_rows = [request(values=fields(payload_hash="0" * 31 + chr(byte) + "0" * 32))
                      for byte in range(128)]
        self.assertEqual(self.compare(ascii_rows), [
            0 if chr(byte) in "0123456789abcdef" else 19 if byte == 124 else 5
            for byte in range(128)])
        self.assertEqual(self.compare([request(values=fields(payload_hash="0" * at + "g" + "0" * (63 - at)))
                                       for at in range(64)]), [5] * 64)
        rows = [request(timestamp=stamp, seq=seq, payload=payload, signature=signature)
                for stamp in (0, 2**64, 2**128 - 1) for seq in (1, 2**64 - 1)
                for payload, signature in ((b"", ""), (b"wrong digest", "definitely not a signature"))]
        # Arbitrary payloads and signatures are intentionally not verified by
        # this one method. Repeating identical input has no replay side effect.
        self.assertEqual(self.compare(rows + rows), [0] * (2 * len(rows)))

    def test_seeded_typed_mutations_against_original(self):
        rng = random.Random(0x524C5046)
        atoms = ("", "x", "|", "x|y", "\0", "\n", "π", "链", "🧠", "\u00a0", "\u200b", "\ufeff", "0" * 64, "x" * 257)
        rows = []
        for _ in range(320):
            values = list(DEFAULT_FIELDS)
            for index in rng.sample(range(9), rng.randrange(1, 5)):
                values[index] = "".join(rng.choices(atoms, k=rng.randrange(1, 4)))
            mode = rng.randrange(4) if rng.randrange(5) == 0 else 1
            expected_chain = values[1] if rng.randrange(3) else "test-chain"
            rows.append(request(mode, values, expected_chain=expected_chain,
                                seq=rng.choice((0, 1, 2**64 - 1)), timestamp=rng.getrandbits(128),
                                payload=rng.randbytes(rng.randrange(32)), signature=rng.choice(atoms)))
        self.compare(rows)

    def test_payload_limits_and_full_private_profile(self):
        self.assertEqual(self.compare([request(payload=b"x" * 65536)]), [0])
        full = request(payload=b"\xff" * MAX_PAYLOAD)
        large = request(payload=b"\xff" * (MAX_PAYLOAD + 1))
        self.assertEqual(self.compare([full, large], modes=("selfhost",)), [0, 28])
        self.assertEqual(self.compare([
            request(payload=b"x" * (MAX_PAYLOAD + 1), signature="x" * 257),
            request(values=fields(chain_id="x|y"), expected_chain="x|y", payload=b"x" * (MAX_PAYLOAD + 1)),
            request(values=fields(chain_id="x|y"), expected_chain="x|y", signature="x" * 257),
            request(values=fields(task_id=""), payload=b"x" * (MAX_PAYLOAD + 1)),
        ], modes=("selfhost",)), [28, 28, 29, 14])
        base = len(request(values=fields(chain_id=""), expected_chain="", payload=b""))
        width, remainder = divmod(MAX_FRAME - base, 2)
        chain = "c" * width
        full = request(values=fields(chain_id=chain), expected_chain=chain, payload=b"x" * remainder)
        larger = request(values=fields(chain_id=chain), expected_chain=chain, payload=b"x" * (remainder + 1))
        self.assertEqual(len(full), MAX_FRAME)
        self.assertEqual(len(larger), MAX_FRAME + 1)
        self.assertEqual(self.compare([full], modes=("selfhost",)), [0])
        self.assertEqual(self.original([larger]), [0])
        self.refuse([(larger, SCRATCH, 105)], modes=("selfhost",))

    def test_malformed_frame_utf8_overflow_and_unchanged_output(self):
        wire = request()
        rows = [(wire[:size], SCRATCH + 3, 100) for size in range(len(wire))]
        rows += [(wire + b"x", SCRATCH, 100), (b"RLPF0002" + wire[8:], SCRATCH, 101),
                 (wire[:8] + U64.pack(4) + wire[16:], SCRATCH, 101),
                 (wire[:136] + U64.pack(1) + wire[144:], SCRATCH, 101)]
        for at in range(40, 136, 8):
            for invalid in (len(wire), 2**63, 2**64 - 1):
                rows.append((wire[:at] + U64.pack(invalid) + wire[at + 8:], SCRATCH, 100))
        self.refuse(rows)
        rows = []
        for index in range(11):
            for invalid in (b"\x80", b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82"):
                values, options = list(DEFAULT_FIELDS), {}
                if index < 9:
                    values[index] = invalid
                else:
                    options["signature" if index == 9 else "expected_chain"] = invalid
                rows.append((request(values=values, **options), SCRATCH, 103))
        self.refuse(rows)
        self.refuse([(wire, capacity, 102) for capacity in (0, 175, 255)])


if __name__ == "__main__":
    unittest.main()
