"""Exact selected outer slices to the existing owned public PQ verifier."""
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import tempfile
import unittest

from hia.platform.pq_auth.build_owned import Build
from hia.platform.pq_auth.qualification.api import buffer, data, load
from hia.tests.native_support import NativeModule
from hia.tests.test_pq_outer_envelope import FRAME_BYTES, MAGICS, ROOT, SOURCE as OUTER, original
from hia.tests import test_pq_outer_preflight as preflight
from hia.tests.test_pq_outer_preflight import (
    EXP, PINS, SOURCE as PREFLIGHT,
    expected, patch, raw, requirements,
)

ADAPTER = Path(__file__).with_name("rust_pq_outer_owned_reference.rs")
PUBLIC = 1974
PIN = 32


def reference(place):
    requirements()
    target = place / "rust-target"
    build = subprocess.run(
        ["cargo", "build", "--locked", "--offline", "--lib", "-p", "trnm-crypto-primitives",
         "--target-dir", str(target), "--message-format=json"],
        cwd=ROOT / "trillionnium", check=True, stdout=subprocess.PIPE, timeout=300,
        env={**os.environ, "CARGO_INCREMENTAL": "0", "CARGO_BUILD_JOBS": "2",
             "CARGO_PROFILE_DEV_DEBUG": "0"})
    modules = {"trnm_protocol", "trnm_crypto_primitives", "zeroize"}
    archives = {}
    for line in build.stdout.splitlines():
        record = json.loads(line)
        name = record.get("target", {}).get("name")
        if record.get("reason") == "compiler-artifact" and name in modules:
            paths = [path for path in record["filenames"] if path.endswith(".rlib")]
            if name in archives or len(paths) != 1:
                raise ValueError("ambiguous locked library " + name)
            archives[name] = paths[0]
    if set(archives) != modules:
        raise ValueError("missing locked original libraries")
    exe = place / "reference"
    command = ["rustc", "--edition=2024", "-Dwarnings", str(ADAPTER),
               "-L", f"dependency={target / 'debug/deps'}", "-o", str(exe)]
    for name, path in sorted(archives.items()):
        command += ["--extern", f"{name}={path}"]
    subprocess.run(command, check=True, timeout=30)
    return exe


def call_reference(exe, mode, payload):
    # The trusted fixture launcher forbids core dumps before entering the
    # zeroizing Rust issuer. Only public bytes cross stdout.
    def no_core():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return subprocess.run([str(exe), mode], preexec_fn=no_core, input=payload,
                          check=True, capture_output=True, timeout=30).stdout


def pack(pins, body, payload):
    return struct.pack("<I", len(payload)) + pins + body + payload


def original_owned(exe, provision, rows):
    answer = call_reference(exe, "verify", provision + b"".join(
        pack(pins, body, payload) for body, payload, pins in rows))
    offset = 0
    output = []
    for _ in rows:
        category, detail = answer[offset:offset + 2]
        offset += 2
        width = PIN + 176 if category == 0 else 0
        output.append((category, detail, answer[offset:offset + width]))
        offset += width
    if offset != len(answer):
        raise ValueError("unexpected original owner reply extent")
    return output


class PqOuterOwnedTests(unittest.TestCase):
    @staticmethod
    def owner_result(api, result, success):
        if result.status != 0 or not result.value:
            raise AssertionError(f"owned operation failed: {result.status}")
        h = result.value
        try:
            kind = api["kind"](h)
            if kind == 255:
                return (api["value_code"](h), api["value_detail_a"](h), b"")
            if kind != success:
                raise AssertionError(f"unexpected owned result kind {kind}")
            if kind == 104:
                statement = data(api["frame_authenticated_statement"], h)
                if statement != data(api["frame_statement"], h):
                    raise AssertionError("observation statement alias differs")
                return (0, 0, data(api["frame_signer_key_id"], h) + statement)
            raise AssertionError("expected a returned authentication observation")
        finally:
            if api["drop"](h):
                raise AssertionError("failed to drop owned result")

    def test_genuine_owned_verification_after_outer_decode(self):
        with tempfile.TemporaryDirectory(prefix="pq-raw-owned-") as folder:
            base = Path(folder)
            exe = reference(base)
            built = base / "owned"
            receipt = Build(built).run()
            self.assertEqual(receipt["status"], "PASS")
            library, api = load(built / "pq-owned.so")
            self.assertIsNotNone(library)
            payloads = [bytes([i, 0, 255]) for i in range(len(MAGICS))]
            # Different preconfigured context per profile/direction. Configure
            # before constructing untrusted outer bytes; never read a pin from them.
            pin_rows = [expected(pins=(PINS[0], bytes([i + 1]) * 32, PINS[2]))
                        for i in range(len(MAGICS))]
            issued = call_reference(exe, "issue", b"".join(
                pack(pins, b"", p) for pins, p in zip(pin_rows, payloads, strict=True)))
            self.assertEqual(len(issued), PUBLIC + PIN + len(MAGICS) * FRAME_BYTES)
            spki, pin = issued[:PUBLIC], issued[PUBLIC:PUBLIC + PIN]
            frames = [issued[i:i + FRAME_BYTES]
                      for i in range(PUBLIC + PIN, len(issued), FRAME_BYTES)]
            pins_for = [p[:72] + pin + p[104:] for p in pin_rows]
            rows = [(raw(i, f, p), expectation)
                    for i, (f, p, expectation) in enumerate(zip(
                        frames, payloads, pins_for, strict=True))]
            f, p, e = frames[0], payloads[0], pins_for[0]
            rows += [
                (raw(0, patch(f, 177), p), e),                    # signature size
                (raw(0, f, p + b"x"), e),                        # payload commitment
                (raw(0, f, p + b"x"), e[:128] + struct.pack("<Q", EXP + 1)),  # expired first
                (raw(0, f, p), pins_for[1]),                     # caller context
                (raw(0, patch(f, 178), p), e),                   # signature mathematically refused
                (raw(0, f, p, magic=MAGICS[1]), e),              # don't invoke verifier
                (raw(0, f, p, declared=0), e),                    # don't invoke verifier
                (raw(0, f, p), e),                               # fresh success on same verifier
            ]
            out = original([value for value, _ in rows])
            admit = [(value[9:9 + FRAME_BYTES], value[9 + FRAME_BYTES:], pins)
                     for (value, pins), (code, _) in zip(rows, out, strict=True) if code == 0]
            provision = spki + pin
            original_result = original_owned(exe, provision, admit)
            self.assertEqual([x[:2] for x in original_result],
                             [(0, 0)] * 6 + [(1, 9), (1, 8), (1, 6), (1, 4), (4, 0), (0, 0)])
            wrong_pin = patch(pin, 31)
            self.assertEqual(call_reference(exe, "verify", spki + wrong_pin), b"\x03\x00")
            self.assertEqual(self.owner_result(api, api["verifier_from_pinned_spki"](
                buffer(spki), len(spki), buffer(wrong_pin)), 3), (3, 0, b""))

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                    OUTER, byte_exports=("f0",), backend=backend
                ) as envelope, NativeModule(
                    PREFLIGHT, byte_exports=("f0",), backend=backend
                ) as structural:
                    verifier = api["verifier_from_pinned_spki"](buffer(spki), len(spki), buffer(pin))
                    self.assertEqual(verifier.status, 0)
                    self.assertTrue(verifier.value)
                    try:
                        self.assertEqual(api["kind"](verifier.value), 3)
                        self.assertEqual(data(api["key_public_key_id"], verifier.value), pin)
                        controls = [("f0", [value, b"outer", b"s"]) for value, _ in rows]
                        observed = []
                        for (value, expectation), result, (code, width) in zip(
                            rows, envelope.call_many(controls), out, strict=True
                        ):
                            self.assertEqual(result.require_returned().value, code)
                            if code:
                                self.assertEqual(result.arguments, [value, b"outer", b"s"])
                                continue
                            raw_bytes = result.arguments[0]
                            self.assertEqual(result.arguments, [value, width + b"r", b"s"])
                            count = int.from_bytes(result.arguments[1][:4], "little")
                            start = 9 + FRAME_BYTES
                            self.assertEqual(start + count, len(raw_bytes))
                            frame, payload = raw_bytes[9:start], raw_bytes[start:start + count]
                            # Read-only side observation. Never an input to verify_frame:
                            # owner rechecks full raw bytes and independently selected pins.
                            checklist = original_result[len(observed)]
                            proof = ((checklist[1], (), b"") if checklist[0] == 1 else
                                     (0, (0, 176, 178, 3309), frame[:176] + frame[178:]))
                            preflight.PqOuterPreflightTests().compare_preflight(
                                structural, frame, payload, expectation, proof)
                            auth = api["verify_frame"](verifier.value, buffer(frame), len(frame),
                                                       buffer(expectation), buffer(payload), len(payload))
                            observed.append(self.owner_result(api, auth, 104))
                        self.assertEqual(observed, original_result)
                    finally:
                        self.assertEqual(api["drop"](verifier.value), 0)
