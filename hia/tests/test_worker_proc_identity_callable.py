"""Execute the real callable HIA archive and exact original error observations."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.platform.worker_proc_identity_callable_v1 import static_build as build
from hia.tests import test_worker_proc_identity as retained

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/worker_proc_identity_callable_v1"
C_SOURCE = ROOT / "hia/tests/c_worker_proc_identity_callable.c"
RUST_SOURCE = ROOT / "hia/tests/rust_worker_proc_identity_callable.rs"
_TEMPORARY = None
_OUTPUT = None
_MANIFEST = None


def command(argv, *, input=None, timeout=60):
    result = subprocess.run([str(value) for value in argv], input=input, capture_output=True,
                            timeout=timeout, cwd=ROOT)
    if result.returncode:
        raise AssertionError((argv, result.returncode, result.stdout[-4096:], result.stderr[-4096:]))
    if result.stderr:
        raise AssertionError((argv, "unexpected stderr", result.stderr[-4096:]))
    return result.stdout


def setUpModule():
    global _TEMPORARY, _OUTPUT, _MANIFEST
    evidence = os.environ.get("TRNM_PROC_IDENTITY_CALLABLE_EVIDENCE")
    if evidence:
        _OUTPUT = Path(evidence).absolute()
        if _OUTPUT.exists():
            raise FileExistsError("fresh callable evidence required: " + str(_OUTPUT))
        _OUTPUT.mkdir(parents=True)
    else:
        _TEMPORARY = tempfile.TemporaryDirectory(prefix="trnm-proc-callable-")
        _OUTPUT = Path(_TEMPORARY.name)
    _MANIFEST = build.build(_OUTPUT / "native")
    archive = _OUTPUT / "native" / build.ARCHIVE
    command([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread",
             "-I", HERE, C_SOURCE, archive, "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", _OUTPUT / "c-caller"])


def tearDownModule():
    if _TEMPORARY is not None:
        _TEMPORARY.cleanup()


def native_rows(cases):
    wire = b"".join(struct.pack("<III", len(raw), capacity, scratch) + raw
                    for raw, capacity, scratch in cases)
    data = command([_OUTPUT / "c-caller", "batch"], input=wire)
    rows = []
    position = 0
    for _, capacity, scratch in cases:
        end = position + 4 + capacity + scratch
        if end > len(data):
            raise AssertionError("partial native observation")
        code, = struct.unpack_from("<I", data, position)
        rows.append((code, data[position + 4:position + 4 + capacity],
                     data[position + 4 + capacity:end]))
        position = end
    if position != len(data):
        raise AssertionError("extra native observations")
    return rows


def rust_rows(binary, mode, frames):
    wire = b"".join(struct.pack("<I", len(raw)) + raw for raw in frames)
    data = command([binary, mode], input=wire)
    rows = []
    position = 0
    for _ in frames:
        if len(data) - position < 4:
            raise AssertionError("partial typed observation")
        length, = struct.unpack_from("<I", data, position)
        end = position + 4 + length
        if length < 48 or end > len(data):
            raise AssertionError("invalid typed observation length")
        row = data[position + 4:end]
        offset = 40
        strings = []
        for _ in range(2):
            width, = struct.unpack_from("<I", row, offset)
            offset += 4
            if offset + width > len(row):
                raise AssertionError("invalid diagnostic string length")
            strings.append(row[offset:offset + width].decode())
            offset += width
        if offset != len(row):
            raise AssertionError("trailing diagnostic bytes")
        rows.append({"code": struct.unpack_from("<I", row)[0], "identity": row[4:24],
                     "utf8": struct.unpack_from("<QQ", row, 24), "display": strings[0],
                     "debug": strings[1]})
        position = end
    if position != len(data):
        raise AssertionError("extra typed observations")
    return rows


class CallableNativeTests(unittest.TestCase):
    def test_product_contains_only_the_actual_native_parser(self):
        self.assertEqual(_MANIFEST["public_symbols"], [build.SYMBOL])
        self.assertEqual(_MANIFEST["members"], [build.MEMBER])
        self.assertEqual(_MANIFEST["source_map"], build.source_map())
        self.assertTrue(_MANIFEST["emission"]["claims"]["self_hosted"])
        self.assertFalse(_MANIFEST["emission"]["claims"]["python_emitter_used"])
        self.assertFalse(_MANIFEST["emission"]["claims"]["fallback_used"])
        original = build.elf_object((_OUTPUT / "native/original.o").read_bytes(), "f0")
        renamed = build.elf_object((_OUTPUT / "native" / build.MEMBER).read_bytes(), build.SYMBOL)
        self.assertEqual(original, renamed)
        self.assertGreater(len(renamed), 0)

    def test_error_precedence_and_every_output_capacity_are_atomic(self):
        valid = retained.stat()
        values = [
            (valid, 0), (b"\xff", 1), (b"", 2), (b"29)", 3),
            (retained.stat(pid=b""), 4), (retained.stat(group=b"-1"), 5),
            (retained.stat(start=b"18446744073709551616"), 6),
            (retained.stat(parent=b"x", count=19), 7),
            (b"\xff" * (1048576 + 1), 100),
        ]
        cases = [(raw, capacity, scratch) for raw, _ in values
                 for capacity in (0, 1, 19, 20, 21, 37, 64) for scratch in (0, 19)]
        results = native_rows(cases)
        for (raw, capacity, scratch), (status, output, workspace) in zip(cases, results, strict=True):
            expected = next(code for value, code in values if raw == value)
            with self.subTest(error=expected, capacity=capacity, scratch=scratch):
                if expected == 0 and capacity < 20:
                    expected = 102
                self.assertEqual(status, expected)
                self.assertEqual(workspace, b"\x6c" * scratch)
                if status == 0:
                    self.assertEqual(output[:20], struct.pack("<IIIQ", 29, 17, 29, 987654321))
                    self.assertEqual(output[20:], b"\xa5" * (capacity - 20))
                else:
                    self.assertEqual(output, b"\xa5" * capacity)

    def test_readonly_guarded_spans_and_concurrent_repeated_calls(self):
        self.assertEqual(command([_OUTPUT / "c-caller", "guard"]),
                         b"guard-pages:pass reentrant-calls:8192\n")

    def test_source_closure_and_oracle_mutations_refuse(self):
        with tempfile.TemporaryDirectory(prefix="trnm-proc-source-refusals-") as temporary:
            clone = Path(temporary)
            for name in build.ROSTER:
                destination = clone / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(build.source_map(clone), build.source_map())
            for name in (*build.PINS, build.ORIGINAL):
                path = clone / name
                original = path.read_bytes()
                changed = (original.replace(b"fields.len() >= 20", b"fields.len() >= 19")
                           if name == build.ORIGINAL else original + b"\n")
                self.assertNotEqual(changed, original)
                path.write_bytes(changed)
                with self.subTest(path=name), self.assertRaises(ValueError):
                    build.source_map(clone)
                path.write_bytes(original)
            manifest = clone / "hia/components.json"
            original = manifest.read_bytes()
            value = json.loads(original)
            value["includes"][build.SOURCE.removeprefix("hia/")][0]["functions"] = ["value_nibble"]
            manifest.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "include roster"):
                build.source_map(clone)
            manifest.write_bytes(original)
            target = clone / build.SOURCE
            original = target.read_bytes()
            target.unlink()
            target.symlink_to(ROOT / build.SOURCE)
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                build.source_map(clone)
            target.unlink()
            target.write_bytes(original)
            os.link(target, clone / "duplicate.hia")
            with self.assertRaisesRegex(ValueError, "single regular"):
                build.source_map(clone)

    def test_elf_and_export_refusals_do_not_trust_a_receipt(self):
        raw = (_OUTPUT / "native" / build.MEMBER).read_bytes()
        with self.assertRaises(ValueError):
            build.elf_object(raw, "unrelated_symbol")
        for mutant in (b"", raw[:63], raw[:18] + b"\xb7\0" + raw[20:], raw[:-48]):
            with self.assertRaises(ValueError):
                build.elf_object(mutant, build.SYMBOL)
        self.assertEqual(_MANIFEST["archive"]["sha256"], hashlib.sha256(
            (_OUTPUT / "native" / build.ARCHIVE).read_bytes()).hexdigest())


class CallableOriginalRustTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rustc = os.environ.get("RUSTC", "rustc")
        pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        version = command([cls.rustc, "--version"]).decode().split()
        if version[:2] != ["rustc", pin]:
            raise AssertionError("exact original Rust toolchain required")
        source = RUST_SOURCE.read_bytes()
        identity, parser = build.original_declarations()
        for marker, body in ((b"include_original_identity!();", identity),
                             (b"include_original_parse_identity!();", parser),
                             (b"include_native_binding!();", b"mod binding {\n" + (HERE / "binding.rs").read_bytes().replace(b"//!", b"//") + b"\n}\n")):
            if source.count(marker) != 1:
                raise AssertionError("ambiguous Rust caller template")
            source = source.replace(marker, body)
        path = _OUTPUT / "caller.rs"
        path.write_bytes(source)
        cls.binary = _OUTPUT / "rust-caller"
        command([cls.rustc, "--edition=2021", "-Dwarnings", path, "-L", _OUTPUT / "native",
                 "-l", "static=trnm_worker_proc_identity_hia", "-o", cls.binary])
        fault = _OUTPUT / "proc_faults.o"
        command([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-DTRNM_PROC_IDENTITY_FAULT_PROVIDER", "-I", HERE, "-c", C_SOURCE, "-o", fault])
        cls.fault_binary = _OUTPUT / "rust-fault-caller"
        command([cls.rustc, "--edition=2021", "-Dwarnings", path,
                 "-C", "link-arg=" + str(fault), "-o", cls.fault_binary])

    def compare(self, frames, name):
        original = rust_rows(self.binary, "original", frames)
        actual = rust_rows(self.binary, "native", frames)
        native = native_rows([(raw, 37, 19) for raw in frames])
        wire = b"".join(struct.pack("<I", len(raw)) + raw for raw in frames)
        (_OUTPUT / (name + ".frames.bin")).write_bytes(wire)
        observations = {
            "original": [{**row, "identity": row["identity"].hex()} for row in original],
            "native_rust": [{**row, "identity": row["identity"].hex()} for row in actual],
            "native_c": [{"code": code, "output": output.hex(), "scratch": scratch.hex()}
                         for code, output, scratch in native],
        }
        observation_bytes = (json.dumps(observations, indent=2, sort_keys=True) + "\n").encode()
        (_OUTPUT / (name + ".observations.json")).write_bytes(observation_bytes)
        self.assertEqual(actual, original)
        for row, (code, output, scratch) in zip(original, native, strict=True):
            self.assertEqual(code, row["code"])
            self.assertEqual(output, (row["identity"] + b"\xa5" * 17) if code == 0 else b"\xa5" * 37)
            self.assertEqual(scratch, b"\x6c" * 19)
        receipt = {"cases": len(frames), "statuses": sorted({row["code"] for row in original}),
                   "input_sha256": hashlib.sha256(wire).hexdigest(),
                   "observations_sha256": hashlib.sha256(observation_bytes).hexdigest(),
                   "original_and_native_exact": True, "actual_standard_error_details": True,
                   "ordinary_worker_selected": False}
        (_OUTPUT / (name + ".json")).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        return original

    def test_complete_retained_corpus_and_exact_standard_errors(self):
        frames = retained.scripted_frames()
        # Complete and incomplete UTF-8 errors expose different error_len values.
        frames += [b"abc\xff", b"abc\xc2", b"abc\xe2\x82", b"abc\xf0\x90\x80", b"\xed\xa0\x80"]
        rows = self.compare(frames, "retained-original-differential")
        self.assertEqual({row["code"] for row in rows}, set(range(8)))
        self.assertTrue(any(row["code"] == 1 and row["utf8"][1] == (1 << 64) - 1 for row in rows))

    def test_real_owned_process_and_unreaped_zombie_records(self):
        frames, expected_process = retained.live_child_frames(self)
        self.assertEqual(len(frames), 3)
        rows = self.compare(frames, "real-proc-differential")
        self.assertEqual([row["code"] for row in rows], [1, 0, 0])
        for row in rows[1:]:
            self.assertEqual(struct.unpack_from("<III", row["identity"]), expected_process)
        self.assertEqual(rows[1]["identity"], rows[2]["identity"])

    def test_native_bridge_rejects_inconsistent_and_corrupt_return_frames(self):
        rows = rust_rows(self.fault_binary, "native", [b"\x80", b"\x81", b"\x82", b"valid-ascii"])
        self.assertEqual([row["code"] for row in rows], [255] * 4)
        self.assertTrue(all(row["display"] == "native proc identity ABI integrity failure" for row in rows))


if __name__ == "__main__":
    unittest.main()
