"""Exercise the real child-list HIA archive and exact original typed outcomes."""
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

from hia.platform.worker_proc_children_callable_v1 import static_build as build
from hia.tests import test_worker_proc_children as retained

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/worker_proc_children_callable_v1"
C_SOURCE = ROOT / "hia/tests/c_worker_proc_children_callable.c"
RUST_SOURCE = ROOT / "hia/tests/rust_worker_proc_children_callable.rs"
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
    evidence = os.environ.get("TRNM_PROC_CHILDREN_CALLABLE_EVIDENCE")
    if evidence:
        _OUTPUT = Path(evidence).resolve()
        if _OUTPUT.exists():
            raise FileExistsError("fresh callable evidence required: " + str(_OUTPUT))
        _OUTPUT.mkdir(parents=True)
    else:
        _TEMPORARY = tempfile.TemporaryDirectory(prefix="trnm-proc-children-callable-")
        _OUTPUT = Path(_TEMPORARY.name).resolve()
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
    rows, position = [], 0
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
    rows, position = [], 0
    for _ in frames:
        if len(data) - position < 4:
            raise AssertionError("partial typed observation")
        length, = struct.unpack_from("<I", data, position)
        end = position + 4 + length
        if length < 32 or end > len(data):
            raise AssertionError("invalid typed observation length")
        row = data[position + 4:end]
        code, count, utf8_at, utf8_length = struct.unpack_from("<IIQQ", row)
        offset = 24 + count * 4
        if offset > len(row) - 8:
            raise AssertionError("invalid typed child-list extent")
        values = list(struct.unpack_from("<" + "I" * count, row, 24))
        strings = []
        for _ in range(2):
            if offset + 4 > len(row):
                raise AssertionError("partial typed diagnostic")
            width, = struct.unpack_from("<I", row, offset)
            offset += 4
            if offset + width > len(row):
                raise AssertionError("invalid diagnostic string length")
            strings.append(row[offset:offset + width].decode())
            offset += width
        if offset != len(row):
            raise AssertionError("trailing typed diagnostic")
        rows.append({"code": code, "values": values, "utf8": (utf8_at, utf8_length),
                     "display": strings[0], "debug": strings[1]})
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
        raw = (_OUTPUT / "native" / build.MEMBER).read_bytes()
        self.assertEqual(original, build.elf_object(raw, build.SYMBOL))
        self.assertEqual(raw, build.archive_object((_OUTPUT / "native" / build.ARCHIVE).read_bytes()))

    def test_capacity_error_precedence_and_refusals_are_atomic(self):
        valid = b"4294967295 10000 3 0 +3 0000 9999"
        published = struct.pack("<QIIIII", 5, 0, 3, 9999, 10000, (1 << 32) - 1)
        cases = [(valid, out, work) for out in (0, 1, 7, 8, 35, 36, 37, 64)
                 for work in (0, 1, 1249, 1257, 1258, 1277)]
        expected = [102 if out < 36 else 103 if work < 1258 else 0 for _, out, work in cases]
        for raw, code in ((b"broken 0 \xff", 1), (b"x 4294967296", 5),
                          (b"4294967296 x", 6), (b"0" * 1048577, 100),
                          (b"\xff" * 1048577, 100)):
            for out, work in ((0, 0), (37, 1277)):
                cases.append((raw, out, work))
                expected.append(code)
        for (_, capacity, scratch), wanted, (status, output, workspace) in zip(
                cases, expected, native_rows(cases), strict=True):
            with self.subTest(status=wanted, capacity=capacity, scratch=scratch):
                self.assertEqual(status, wanted)
                if status:
                    self.assertEqual(output, b"\xa5" * capacity)
                    self.assertEqual(workspace, b"\x6c" * scratch)
                else:
                    self.assertEqual(output, published + b"\xa5" * (capacity - len(published)))
                    self.assertEqual(workspace[1258:], b"\x6c" * (scratch - 1258))

    def test_empty_and_full_original_input_extent_publish_the_complete_set(self):
        cases = [
            (b"", [], 8, 0),
            (b"0 " * (1048576 // 2), [0], 1048576, 1048576),
            ((b"10000 " * (1048576 // 6)).ljust(1048576, b" "), [10000], 1048576, 1048576),
            (b"0" * 1048576, [0], 1048576, 1048576),
        ]
        ascending = b" ".join(str(value).encode() for value in range(165669)).ljust(1048576, b" ")
        descending = b" ".join(str(value).encode() for value in range(165668, -1, -1)).ljust(1048576, b" ")
        cases.extend((raw, list(range(165669)), 1048576, 1048576) for raw in (ascending, descending))
        for raw, wanted, capacity, scratch in cases:
            status, output, _ = native_rows([(raw, capacity, scratch)])[0]
            self.assertEqual(status, 0)
            expected = struct.pack("<Q", len(wanted)) + b"".join(struct.pack("<I", value) for value in wanted)
            self.assertEqual(output, expected + b"\xa5" * (capacity - len(expected)))

    def test_readonly_guard_pages_and_concurrent_repeated_calls(self):
        self.assertEqual(command([_OUTPUT / "c-caller", "guard"]),
                         b"guard-pages:pass reentrant-calls:2048\n")

    def test_source_closure_and_original_loop_mutations_refuse(self):
        with tempfile.TemporaryDirectory(prefix="trnm-children-source-refusals-") as temporary:
            clone = Path(temporary).resolve()
            for name in build.ROSTER:
                destination = clone / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(build.source_map(clone), build.source_map())
            for name in (*build.PINS, build.ORIGINAL):
                path = clone / name
                original = path.read_bytes()
                changed = (original.replace(b"children.insert(value.parse()?);", b"children.insert(value.parse::<u64>()?);")
                           if name == build.ORIGINAL else original + b"\n")
                self.assertNotEqual(changed, original)
                path.write_bytes(changed)
                with self.subTest(path=name), self.assertRaises(ValueError):
                    build.source_map(clone)
                path.write_bytes(original)
            manifest = clone / "hia/components.json"
            original = manifest.read_bytes()
            value = json.loads(original)
            value["includes"][build.SOURCE.removeprefix("hia/")][-1]["functions"] = ["wpi_nth"]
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
            os.link(target, clone / "duplicate.hepta")
            with self.assertRaisesRegex(ValueError, "single regular"):
                build.source_map(clone)

    def test_object_and_archive_refusals_use_actual_bytes(self):
        raw = (_OUTPUT / "native" / build.MEMBER).read_bytes()
        with self.assertRaises(ValueError):
            build.elf_object(raw, "unrelated_symbol")
        for mutant in (b"", raw[:63], raw[:18] + b"\xb7\0" + raw[20:], raw[:-48]):
            with self.assertRaises(ValueError):
                build.elf_object(mutant, build.SYMBOL)
        archive = (_OUTPUT / "native" / build.ARCHIVE).read_bytes()
        for mutant in (b"!<thin>\n" + archive[8:], archive[:-1], archive + b"extra",
                       archive.replace(build.SYMBOL.encode(), b"x" * len(build.SYMBOL), 1)):
            with self.assertRaises(ValueError):
                build.archive_object(mutant)
        self.assertEqual(_MANIFEST["archive"]["sha256"], hashlib.sha256(archive).hexdigest())


class CallableOriginalRustTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rustc = os.environ.get("RUSTC", "rustc")
        pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        if command([cls.rustc, "--version"]).decode().split()[:2] != ["rustc", pin]:
            raise AssertionError("exact original Rust toolchain required")
        source = RUST_SOURCE.read_bytes()
        _, original_loop = build.original_declarations()
        for marker, body in ((b"    include_original_children_loop!();\n", original_loop),
                             (b"include_native_binding!();", b"mod binding {\n" + (HERE / "binding.rs").read_bytes().replace(b"//!", b"//") + b"\n}\n")):
            if source.count(marker) != 1:
                raise AssertionError("ambiguous Rust caller template")
            source = source.replace(marker, body)
        path = _OUTPUT / "caller.rs"
        path.write_bytes(source)
        cls.binary = _OUTPUT / "rust-caller"
        command([cls.rustc, "--edition=2021", "-Dwarnings", path, "-L", _OUTPUT / "native",
                 "-l", "static=trnm_worker_proc_children_hia", "-o", cls.binary])
        fault = _OUTPUT / "children_faults.o"
        command([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-DTRNM_PROC_CHILDREN_FAULT_PROVIDER", "-I", HERE, "-c", C_SOURCE, "-o", fault])
        cls.fault_binary = _OUTPUT / "rust-fault-caller"
        command([cls.rustc, "--edition=2021", "-Dwarnings", path,
                 "-C", "link-arg=" + str(fault), "-o", cls.fault_binary])

    def compare(self, frames, name):
        original = rust_rows(self.binary, "original", frames)
        actual = rust_rows(self.binary, "native", frames)
        self.assertEqual(actual, original)
        wire = b"".join(struct.pack("<I", len(raw)) + raw for raw in frames)
        (_OUTPUT / (name + ".frames.bin")).write_bytes(wire)
        observations = (json.dumps({"original": original, "native": actual}, sort_keys=True) + "\n").encode()
        (_OUTPUT / (name + ".observations.json")).write_bytes(observations)
        receipt = {"cases": len(frames), "statuses": sorted({row["code"] for row in original}),
                   "input_sha256": hashlib.sha256(wire).hexdigest(),
                   "observations_sha256": hashlib.sha256(observations).hexdigest(),
                   "original_and_native_exact": True, "actual_standard_error_details": True,
                   "ordinary_worker_selected": False}
        (_OUTPUT / (name + ".json")).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        return original

    def test_complete_original_corpus_and_exact_standard_errors(self):
        frames = [raw for _, raw in retained.scripted_cases()]
        frames += [b"abc\xff", b"abc\xc2", b"abc\xe2\x82", b"abc\xf0\x90\x80", b"\xed\xa0\x80"]
        rows = self.compare(frames, "retained-original-differential")
        self.assertTrue({0, 1, 5, 6}.issubset({row["code"] for row in rows}))
        self.assertTrue(any(row["code"] == 1 and row["utf8"][1] == (1 << 64) - 1 for row in rows))

    def test_live_unreaped_and_reaped_owned_child_records(self):
        physical, child = retained.physical_cases()
        rows = self.compare([raw for _, raw in physical], "real-proc-differential")
        self.assertEqual([row["code"] for row in rows], [0, 0, 0])
        for row in rows[:2]:
            self.assertIn(child, row["values"])
        self.assertNotIn(child, rows[2]["values"])

    def test_input_bound_and_deliberate_abi_faults(self):
        rows = rust_rows(self.binary, "native", [b"0" * 1048577, b"\xff" * 1048577])
        self.assertEqual([row["code"] for row in rows], [100, 100])
        frames = [bytes([value]) + b"fixture" * 2 for value in range(0x80, 0x89)] + [b"valid-ascii"]
        rows = rust_rows(self.fault_binary, "native", frames)
        self.assertEqual([row["code"] for row in rows], [255] * len(frames))
        self.assertTrue(all(row["display"] == "native proc children ABI integrity failure" for row in rows))


if __name__ == "__main__":
    unittest.main()
