"""Complete original current-use predicate; immutable projections confer no authority."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/release_bundle/pq_current_release.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-release-bundle/src/pq_release.rs"
ADAPTER = Path(__file__).with_name("rust_release_pq_current_reference.rs")
METHOD_SHA256 = "a51378f6bf18bb44bd178d80df7b1cd4f377255a62046852a45bd6c02fe8fe6f"
ZERO = bytes(32)
TIP = bytes(range(32))
CONTENT = b"\x6b" * 32
OTHER = b"\x9d" * 32
MAX = (1 << 64) - 1


def frame(*, role=1, now=12, floor=12, generation=9, expiry=110,
          checkpoint=TIP, expected_checkpoint=TIP, content=CONTENT, current=None):
    if current is None:
        current = {key: (CONTENT, generation, 101) for key in range(1, 5)}
    slots = []
    for key in range(1, 5):
        value = current.get(key)
        slots.append(bytes(56) if value is None else
                     struct.pack("<Q32sQQ", 1, *value))
    return (struct.pack("<8s5Q", b"RLCUR001", role, now, floor, generation, expiry)
            + checkpoint + expected_checkpoint + content + b"".join(slots))


def replace(raw, at, value):
    return raw[:at] + value + raw[at + len(value):]


def word(raw, at, value):
    return replace(raw, at, struct.pack("<Q", value))


def slot(role):
    return 144 + (role - 1) * 56


def exact_original_source():
    raw = ORIGINAL.read_bytes()
    patterns = (
        rb"(?m)^pub type ReleaseDigestV1 = \[u8; 32\];\n",
        rb"(?ms)^#\[derive[^\n]+\n#\[repr\(u8\)\]\npub enum PqReleaseRoleV1 \{.*?^\}\n",
        rb"(?ms)^#\[derive[^\n]+\]\nstruct CurrentPqReleaseV1 \{.*?^\}\n",
        rb"(?ms)^#\[derive[^\n]+\npub enum PqReleaseErrorV1 \{.*?^\}\n",
        rb"(?ms)^    pub fn check_current\(.*?^    \}\n",
    )
    blocks = []
    for pattern in patterns:
        matches = re.findall(pattern, raw)
        if len(matches) != 1:
            raise ValueError(f"Original current-use source boundary changed: {pattern!r}")
        blocks.append(matches[0])
    method = blocks.pop()
    if hashlib.sha256(method).hexdigest() != METHOD_SHA256:
        raise ValueError("Original current-use policy changed; review before rebinding")
    adapter = ADAPTER.read_bytes()
    marker = b"    // EXACT_ORIGINAL_CURRENT_METHOD\n"
    if adapter.count(marker) != 1:
        raise ValueError("Ambiguous original-method insertion point")
    return b"\n".join([*blocks, adapter.replace(marker, method)])


class ReleasePqCurrentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = {path: path.read_bytes() for path in (SOURCE, ORIGINAL, ADAPTER)}
        rustc = os.environ.get("RUSTC", "rustc")
        pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        version = subprocess.run([rustc, "--version"], capture_output=True, check=True,
                                 text=True, timeout=15).stdout.split()
        if version[:2] != ["rustc", pin]:
            raise ValueError(f"Expected pinned Rust {pin}, got {version[:2]}")
        cls.directory = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-pq-current-")))
        code = cls.directory / "original.rs"
        cls.original = cls.directory / "original"
        code.write_bytes(exact_original_source())
        subprocess.run([rustc, "--edition=2024", "-Dwarnings", code, "-o", cls.original],
                       capture_output=True, check=True, timeout=30)
        cls.modules = {
            backend: cls.enterClassContext(NativeModule(SOURCE, backend=backend, byte_exports=("f0",)))
            for backend in ("direct", "selfhost")
        }
        if cls.modules["direct"].artifact_sha256 == cls.modules["selfhost"].artifact_sha256:
            raise ValueError("Expected independently emitted HIA artifacts")

    @classmethod
    def tearDownClass(cls):
        if any(path.read_bytes() != content for path, content in cls.inputs.items()):
            raise AssertionError("Current-use source changed during qualification")

    def compare(self, cases, *, original=True):
        packets = [packet for _, packet, _ in cases]
        if original:
            result = subprocess.run([self.original], input=b"".join(packets), capture_output=True,
                                    check=True, timeout=30)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(len(result.stdout), len(cases))
            expected = list(result.stdout)
            for (name, _, manual), observed in zip(cases, expected):
                if manual is not None:
                    self.assertEqual(observed, manual, name)
        else:
            expected = [code for _, _, code in cases]
        for backend, module in self.modules.items():
            for out, work in ((b"", b""), (b"\x93" * 37, b"\xc7" * 43)):
                calls = [("f0", [packet, out, work]) for packet in packets]
                observations = module.call_many(calls, timeout=45)
                self.assertEqual(len(observations), len(cases))
                for (name, _, _), (_, arguments), observed, status in zip(cases, calls, observations, expected):
                    with self.subTest(backend=backend, name=name, output=len(out)):
                        observed.require_returned()
                        self.assertEqual(observed.value, status)
                        self.assertEqual(observed.arguments, arguments)

    def test_complete_original_policy_and_compound_error_order(self):
        cases = []
        for role in range(1, 5):
            base = frame(role=role)
            at = slot(role)
            cases.extend([
                (f"role-{role}-current", base, 0),
                (f"role-{role}-absent", replace(base, at, bytes(56)), 209),
                (f"role-{role}-wrong-content", replace(base, at + 8, OTHER), 209),
                (f"role-{role}-wrong-generation", word(base, at + 40, 8), 204),
                (f"role-{role}-expiry-exclusive", word(base, at + 48, 12), 203),
                (f"role-{role}-expiry-next-second", word(base, at + 48, 13), 0),
                (f"role-{role}-expiry-precedes-manifest",
                 word(base if role == 3 else replace(base, slot(3), bytes(56)), at + 48, 12), 203),
                (f"role-{role}-checkpoint-precedes-all", replace(word(word(base, 16, 1), 40, 0), 80, OTHER), 205),
                (f"role-{role}-clock-precedes-root-expiry", word(word(base, 16, 1), 40, 0), 202),
                (f"role-{role}-root-expiry-precedes-presence", word(replace(base, at, bytes(56)), 40, 12), 203),
                (f"role-{role}-content-precedes-generation", word(replace(base, at + 8, OTHER), at + 40, 8), 209),
                (f"role-{role}-generation-precedes-expiry", word(word(base, at + 40, 8), at + 48, 0), 204),
            ])
        activation = frame(role=4)
        cases.extend([
            ("activation-needs-manifest", replace(activation, slot(3), bytes(56)), 210),
            ("activation-manifest-content", replace(activation, slot(3) + 8, OTHER), 210),
            ("activation-manifest-generation", word(activation, slot(3) + 40, 8), 210),
            ("activation-manifest-expiry-equal", word(activation, slot(3) + 48, 12), 210),
            ("activation-manifest-expiry-earlier", word(activation, slot(3) + 48, 11), 210),
            ("activation-manifest-expiry-later", word(activation, slot(3) + 48, 13), 0),
            ("activation-unrelated-role-absent", replace(activation, slot(1), bytes(56)), 0),
            ("node-does-not-need-manifest", replace(frame(), slot(3), bytes(56)), 0),
            ("node-does-not-read-other-generation", word(frame(), slot(2) + 40, 0), 0),
        ])
        self.compare(cases)

    def test_unsigned_edges_and_exact_original_projection_semantics(self):
        cases = [
            ("zero-checkpoints-equal", frame(checkpoint=ZERO, expected_checkpoint=ZERO), 0),
            ("some-zero-content-is-present", frame(content=ZERO, current={1: (ZERO, 9, 101)}), 0),
            ("zero-generation-projection", frame(generation=0), 0),
            ("floor-equality", frame(now=0, floor=0), 0),
            ("exclusive-root-expiry", frame(now=110), 203),
            ("root-expiry-one-after", frame(now=100, expiry=101), 0),
            ("max-clock-expired", frame(now=MAX, floor=MAX, expiry=MAX), 203),
            ("max-clock-rollback-first", frame(now=MAX - 1, floor=MAX, expiry=0), 202),
            ("current-expiry-can-exceed-root", frame(current={1: (CONTENT, 9, MAX)}), 0),
        ]
        for role in range(1, 5):
            for boundary in (0, (1 << 63) - 1, 1 << 63, MAX - 1):
                cases.append((f"role-{role}-unsigned-{boundary}",
                              frame(role=role, now=boundary, floor=boundary, generation=MAX,
                                    expiry=MAX, current={r: (CONTENT, MAX, MAX) for r in range(1, 5)}), 0))
        self.compare(cases)

    def test_every_digest_bit_and_random_original_snapshots(self):
        cases = []
        base = frame()
        for bit in range(256):
            changed = bytearray(base)
            changed[80 + bit // 8] ^= 1 << (bit % 8)
            cases.append((f"checkpoint-bit-{bit}", bytes(changed), 205))
        for role in range(1, 5):
            current = frame(role=role)
            for bit in range(256):
                changed = bytearray(current)
                changed[slot(role) + 8 + bit // 8] ^= 1 << (bit % 8)
                cases.append((f"content-role-{role}-bit-{bit}", bytes(changed), 209))
        activation = frame(role=4)
        for bit in range(256):
            changed = bytearray(activation)
            changed[slot(3) + 8 + bit // 8] ^= 1 << (bit % 8)
            cases.append((f"manifest-bit-{bit}", bytes(changed), 210))
        randomizer = random.Random(0xC0A11)
        for index in range(384):
            gen = randomizer.getrandbits(64)
            now = randomizer.getrandbits(64)
            content = randomizer.randbytes(32)
            cp = randomizer.randbytes(32)
            roles = {r: (content if randomizer.randrange(4) else randomizer.randbytes(32),
                         gen if randomizer.randrange(4) else randomizer.getrandbits(64),
                         randomizer.choice((now, min(now + 1, MAX), MAX)))
                     for r in range(1, 5) if randomizer.randrange(5)}
            cases.append((f"random-{index}", frame(
                role=randomizer.randrange(1, 5), now=now,
                floor=randomizer.choice((now, max(now - 1, 0), min(now + 1, MAX))),
                generation=gen, expiry=randomizer.choice((now, min(now + 1, MAX), MAX)),
                checkpoint=cp, expected_checkpoint=cp if randomizer.randrange(6) else randomizer.randbytes(32),
                content=content, current=roles), None))
        self.compare(cases)

    def test_typed_frame_refusals_preserve_all_borrowed_bytes(self):
        valid = frame()
        cases = [(f"truncated-{size}", valid[:size], 100) for size in range(368)]
        cases.append(("trailing-byte", valid + b"\x00", 100))
        for at in range(8):
            changed = bytearray(valid)
            changed[at] ^= 1
            cases.append((f"magic-{at}", bytes(changed), 100))
        for value in (0, 5, 1 << 63, MAX):
            cases.append((f"invalid-role-{value}", word(valid, 8, value), 100))
        for role in range(1, 5):
            for presence in (2, 1 << 63, MAX):
                cases.append((f"typed-presence-{role}-{presence}", word(valid, slot(role), presence), 100))
            absent = replace(valid, slot(role), bytes(56))
            for at in range(48):
                cases.append((f"absent-padding-{role}-{at}",
                              replace(absent, slot(role) + 8 + at, b"\x01"), 100))
        cases.append(("bad-unused-option-precedes-bad-checkpoint", word(replace(valid, 80, OTHER), slot(2), 2), 100))
        self.compare(cases, original=False)


if __name__ == "__main__":
    unittest.main()
