"""Raw profile envelope joined to unchanged HIA/Rust public TPQ1 preflight."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_pq_outer_envelope import (
    FRAME_BYTES, MAGICS, ROOT, SOURCE as OUTER, original, wire,
)

SOURCE = ROOT / "hia/src/crypto/pq_frame.hepta"
ADAPTER = Path(__file__).with_name("rust_pq_outer_preflight_reference.rs")
DOMAIN = b"TRNM/PoN/PQAuth/ML-DSA-65/v1\0payload\0"
PINS = tuple(bytes(range(start, start + 32)) for start in (1, 33, 65))
GEN, SEQ, EXP = 0x0102030405060708, 37, 97
SCRATCH = 131328
OUT = b"o" * (4096 + 7)
GUARD = b"scratch guard"
CHUNK = 32768
HEADER = struct.Struct("<8sB7x6Q")
REPLY = struct.Struct("<3Q")


def expected(*, purpose=6, pins=PINS, generation=GEN, sequence=SEQ, expiry=EXP, now=EXP):
    return bytes([purpose]) + bytes(7) + b"".join(pins) + struct.pack(
        "<4Q", generation, sequence, expiry, now)


def signed(payload, *, generation=GEN, sequence=SEQ, expiry=EXP):
    statement = (b"TPQ1\x01\x65\x06\x00" + b"".join(PINS)
                 + struct.pack(">3Q", generation, sequence, expiry)
                 + hashlib.sha384(DOMAIN + struct.pack(">Q", len(payload)) + payload).digest())
    # Arbitrary bytes are deliberate: structural success is not signature success.
    return statement + struct.pack(">H", 3309) + bytes(range(251)) * 13 + bytes(46)


def patch(frame, at):
    return frame[:at] + bytes([frame[at] ^ 1]) + frame[at + 1:]


def command(op, data=b"", descriptor=b"", *, payload_size=0):
    if op == 4:
        counts = (len(data), len(descriptor), payload_size, 0, 0, 0)
    elif op in (2, 3):
        counts = (len(data), 0, 0, 0, 0, 0)
        assert not (descriptor or payload_size)
    else:
        raise ValueError("unknown native streaming operation")
    return HEADER.pack(b"TRNMPQF1", op, *counts) + data + descriptor


def requirements():
    for name, prefix in (("rustc", "rustc 1.95.0 (59807616e "), ("cargo", "cargo 1.95.0 ")):
        exe = shutil.which(name)
        if not exe or not subprocess.check_output([exe, "--version"], text=True,
                                                 timeout=10).startswith(prefix):
            raise ValueError(f"expected pinned {name}")


def original_preflight(rows):
    requirements()
    with tempfile.TemporaryDirectory(prefix="pq-outer-original-") as place:
        target = Path(place) / "target"
        built = subprocess.run(
            ["cargo", "build", "--locked", "--offline", "--lib", "-p", "trnm-protocol",
             "--target-dir", str(target), "--message-format=json"],
            cwd=ROOT / "trillionnium", check=True, stdout=subprocess.PIPE, timeout=300,
            env={**os.environ, "CARGO_INCREMENTAL": "0", "CARGO_BUILD_JOBS": "2",
                 "CARGO_PROFILE_DEV_DEBUG": "0"})
        libs = [filename for line in built.stdout.splitlines()
                if (value := json.loads(line)).get("reason") == "compiler-artifact"
                and value["target"]["name"] == "trnm_protocol"
                for filename in value["filenames"] if filename.endswith(".rlib")]
        if len(libs) != 1:
            raise ValueError("expected exactly one actual locked trnm-protocol rlib")
        exe = Path(place) / "reference"
        subprocess.run(["rustc", "--edition=2024", "-Dwarnings", str(ADAPTER),
                        "-L", f"dependency={target / 'debug/deps'}",
                        "--extern", f"trnm_protocol={libs[0]}", "-o", str(exe)],
                       check=True, timeout=30)
        data = b"".join(struct.pack("<2Q", len(frame), len(payload)) + pin + frame + payload
                        for frame, payload, pin in rows)
        output = subprocess.run([str(exe)], input=data, check=True,
                                capture_output=True, timeout=30).stdout
    results = []
    at = 0
    for _ in rows:
        code = output[at]
        at += 1
        if code:
            results.append((code, (), b""))
        else:
            offsets = struct.unpack_from("<4I", output, at)
            at += 16
            width = offsets[1] + offsets[3]
            results.append((0, offsets, output[at:at + width]))
            at += width
    if at != len(output):
        raise ValueError("original result length drift")
    return results


def raw(direction, body, payload, **kwargs):
    template = wire(direction, len(payload), **kwargs)
    return template[:9] + body + payload


class PqOuterPreflightTests(unittest.TestCase):
    def compare_preflight(self, native, frame, payload, pin, expected_result):
        code, offsets, borrowed = expected_result
        scratch = b"s" * SCRATCH + GUARD

        def invoke(data, prior):
            observed = native.call("f0", [data, OUT, prior]).require_returned()
            self.assertIn(observed.value, (24, 24 + FRAME_BYTES))
            self.assertEqual(observed.arguments[0], data)
            self.assertEqual(observed.arguments[2][SCRATCH:], GUARD)
            self.assertEqual(observed.arguments[1][observed.value:], OUT[observed.value:])
            return (observed.value, REPLY.unpack_from(observed.arguments[1]),
                    observed.arguments[1], observed.arguments[2])

        size, detail, output, scratch = invoke(command(4, frame, pin, payload_size=len(payload)), scratch)
        self.assertEqual(size, 24)
        if code in (1, 2, 3, 4, 5, 6, 7):
            self.assertEqual(detail, (code, 0, 0))
            self.assertEqual(scratch[:SCRATCH], bytes(SCRATCH))
            return
        self.assertEqual(detail, (0, 0, len(payload)))
        for start in range(0, len(payload), CHUNK):
            end = min(start + CHUNK, len(payload))
            size, detail, output, scratch = invoke(command(2, payload[start:end]), scratch)
            self.assertEqual((size, detail), (24, (0, end, len(payload))))
        size, detail, output, scratch = invoke(command(3), scratch)
        self.assertEqual(scratch[:SCRATCH], bytes(SCRATCH))
        if code:
            self.assertEqual((size, detail), (24, (code, 0, 0)))
            return
        self.assertEqual(offsets, (0, 176, 178, 3309))
        self.assertEqual((size, detail), (24 + FRAME_BYTES, (0, offsets[1], offsets[3])))
        self.assertEqual(output[24:size], frame)
        a, n, b, m = offsets
        self.assertEqual(output[24 + a:24 + a + n] + output[24 + b:24 + b + m], borrowed)

    def test_original_protocol_and_both_native_paths(self):
        payload = b"opaque payload with non-JSON bytes\x00\xff"
        body = signed(payload)
        self.assertEqual(len(body), FRAME_BYTES)
        pin = expected()
        rows = [(raw(direction, body, payload), pin) for direction in range(len(MAGICS))]
        for extra in (b"", bytes(128), bytes(range(251)) * 132):
            rows.append((raw(4, signed(extra), extra), pin))
        for at in (0, 4, 5, 6, 7, 39, 71, 103, 111, 119, 127, 175, 177):
            rows.append((raw(0, patch(body, at), payload), pin))
        for config in (expected(purpose=5), expected(now=EXP + 1),
                       expected(generation=GEN + 1), expected(sequence=SEQ + 1),
                       expected(expiry=EXP + 1)):
            rows.append((raw(5, body, payload), config))
        for bad, expect in ((patch(patch(body, 4), 103), 2),
                            (patch(patch(body, 7), 111), 3),
                            (patch(patch(body, 103), 119), 4),
                            (patch(patch(body, 119), 175), 5),
                            (patch(body, 177), 6),
                            (patch(patch(body, 175), 177), 8)):
            match_pin = expected(now=EXP + 1) if expect == 6 else pin
            rows.append((raw(2, bad, payload), match_pin))
        rows += [(raw(0, body, payload, magic=b"PNP2"), pin),
                 (raw(1, body, payload, declared=0), pin)]
        outer_result = original([value for value, _ in rows])
        forward = [(value[9:9 + FRAME_BYTES], value[9 + FRAME_BYTES:], descriptor)
                   for (value, descriptor), (code, _) in zip(rows, outer_result, strict=True)
                   if code == 0]
        standalone = [(body[:-1], payload, pin),
                      (signed(payload, generation=0), payload, expected(generation=0)),
                      (body, payload + b"changed", pin)]
        originals = original_preflight(forward + standalone)
        self.assertEqual(set(code for code, _, _ in originals), {0, 1, 2, 3, 4, 5, 6, 8, 9})
        self.assertEqual([code for code, _, _ in originals[-9:-3]], [2, 3, 4, 5, 6, 8])
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend):
                with NativeModule(OUTER, byte_exports=("f0",), backend=backend) as outer:
                    obs = outer.call_many([("f0", [value, b"o" * 5, b"s"]) for value, _ in rows])
                    actual = []
                    for result, (value, descriptor), (code, length) in zip(
                        obs, rows, outer_result, strict=True
                    ):
                        self.assertEqual(result.require_returned().value, code)
                        if code == 0:
                            self.assertEqual(result.arguments, [value, length + b"o", b"s"])
                            count = int.from_bytes(result.arguments[1][:4], "little")
                            start = 9 + FRAME_BYTES
                            self.assertEqual(start + count, len(value))
                            actual.append((value[9:start], value[start:start + count], descriptor))
                        else:
                            self.assertEqual(result.arguments, [value, b"o" * 5, b"s"])
                self.assertEqual(actual, forward)
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                    for (frame, payload, descriptor), want in zip(actual + standalone, originals, strict=True):
                        self.compare_preflight(native, frame, payload, descriptor, want)
