"""Native, build-time BMZE0001 constructor boundary and byte-equivalence tests."""
from __future__ import annotations

import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.platform.bench_packed_v1 import build as packed
from hia.platform.bench import main_build as original
from hia.platform.build import Build, inspect_executable, sealed_executable
from hia.tools.toolchain import checked_source


OBSERVATIONS = "HIA_BENCH_PACKED_CONSTRUCTION_OBSERVATIONS"
METHOD_NAMES = (
    "test_canonical_encoder_bounds",
    "test_current_nine_members_and_native_entry",
    "test_native_noncanonical_and_extent_refusals",
    "test_native_original_small_image_identity",
    "test_native_zero_boundaries_and_maximum",
    "test_source_reader_refuses_aliases_and_mode_changes",
)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class PackedBenchConstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured = os.environ.get(OBSERVATIONS)
        if configured:
            cls.output = Path(configured).absolute()
            if (cls.output.resolve() != cls.output or cls.output.exists()
                    or cls.output.is_relative_to(packed.HIA_ROOT.parent)):
                raise ValueError("Packed constructor observations need a fresh external path")
            cls.output.mkdir(mode=0o700, parents=True)
        else:
            cls.output = Path(cls.enterClassContext(
                tempfile.TemporaryDirectory(prefix="trnm-bench-packed-native-")))
        cls.before = packed.admit_inputs()
        cls.report = {"schema": "trnm.hia.bench-packed-construction-observations.v1",
                      "source_before": cls.before, "cases": [], "checks": {}}
        cls.addClassCleanup(cls.finish_report)
        cls.builder = Build(cls.output / "compiler")
        cls.libraries = {}
        from hepta.hia_agent_assembly import render_assembly
        from hepta.object_symbols import inspect_object_symbols
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        for label, source in (("original", original.EMITTER), ("packed-v1", packed.EMITTER)):
            program = checked_source(packed.HIA_ROOT / source)[0].as_dict()
            program["module"] = "selfhost_elf"
            wire = render_assembly(program).encode()
            (cls.output / (label + ".canonical.hepta")).write_bytes(wire)
            obj = cls.builder.stage(cls.builder.compiler, wire, "compile-" + label)
            symbols = inspect_object_symbols(obj, "ELF64", 62)
            if symbols["defined"] != {"f0"} or symbols["undefined"]:
                raise ValueError("Unexpected native constructor exports")
            object_path = cls.output / (label + ".o")
            object_path.write_bytes(obj)
            library_path = cls.output / (label + ".so")
            argv = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                    "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                    str(object_path), "-o", str(library_path)]
            result = subprocess.run(argv, capture_output=True, timeout=30)
            for stream, raw in (("stdout", result.stdout), ("stderr", result.stderr)):
                (cls.output / (label + ".link." + stream + ".raw")).write_bytes(raw)
            if result.returncode or result.stderr:
                raise ValueError("Native constructor link failed")
            inspect_owned_shared_elf(library_path.read_bytes(), ("f0",))
            library = c.CDLL(str(library_path))
            entry = library.f0
            entry.argtypes = [c.c_void_p, c.c_size_t] * 3
            entry.restype = c.c_uint32
            cls.libraries[label] = (library, entry)

    @classmethod
    def finish_report(cls):
        cls.report["source_after"] = packed.admit_inputs()
        cls.report["source_unchanged"] = cls.report["source_after"] == cls.before
        builder = getattr(cls, "builder", None)
        cls.report["compiler_commands"] = getattr(builder, "stages", [])
        (cls.output / "report.json").write_text(
            json.dumps(cls.report, indent=2, sort_keys=True) + "\n")
        if not cls.report["source_unchanged"]:
            raise ValueError("Packed constructor sources changed during qualification")
        if builder is not None:
            builder.check_pin()

    def invoke(self, name, label, data, capacity=packed.IMAGE_LIMIT, *, refuse=False):
        self.assertTrue(0 <= capacity <= packed.IMAGE_LIMIT)

        def arena(length, value, residue):
            array = c.create_string_buffer(length + 64)
            c.memset(c.addressof(array), value, len(array))
            at = 16 + (residue - c.addressof(array)) % 8
            return array, at, c.addressof(array) + at

        source, output, scratch = (arena(len(data), 0xC1, 1),
                                   arena(packed.IMAGE_LIMIT, 0xA5, 3), arena(1, 0x5A, 5))
        c.memmove(source[2], data, len(data))
        before = tuple(bytes(item[0]) for item in (source, output, scratch))
        status = self.libraries[label][1](source[2], len(data), output[2], capacity, scratch[2], 1)
        after = tuple(bytes(item[0]) for item in (source, output, scratch))
        self.assertEqual(before[0], after[0], name + " immutable input")
        self.assertEqual(before[2], after[2], name + " scratch")
        if refuse:
            self.assertEqual(status, 0xFFFFFFFE, name)
            self.assertEqual(before[1], after[1], name + " refusal changed output")
            result = b""
        else:
            self.assertTrue(packed.PREFIX < status <= capacity, (name, status))
            at = output[1]
            self.assertEqual(before[1][:at], after[1][:at], name + " prefix canary")
            self.assertEqual(before[1][at + status:], after[1][at + status:], name + " suffix canary")
            result = after[1][at:at + status]
            inspect_executable(result)
            self.assertEqual(identity(result[176:packed.PREFIX])["sha256"], original.ADAPTER_SHA256)
        self.report["cases"].append({
            "name": name, "provider": label, "input": identity(data), "capacity": capacity,
            "status": status, "refused": refuse, "output": identity(result),
            "unaligned_pointer_residues": [1, 3, 5], "input_scratch_and_canaries_intact": True})
        return result

    def test_native_original_small_image_identity(self):
        raw = bytes(range(256)) + bytes(4096) + b"example"
        self.assertEqual(self.invoke("old-small", "original", raw),
                         self.invoke("new-small", "packed-v1", packed.encode_payload(raw)))
        self.report["checks"]["original_small_whole_elf_byte_identical"] = True

    def test_native_zero_boundaries_and_maximum(self):
        for length in (1, 254, 255, 256, 510, 511, packed.DECODED_LIMIT):
            raw = bytes(length)
            image = self.invoke("zero-length-" + str(length), "packed-v1", packed.encode_payload(raw))
            self.assertEqual(image[packed.PREFIX:], raw)
            self.assertEqual(len(image), packed.PREFIX + length)
        self.report["checks"]["maximum_decoded_extent_exact"] = True

    def test_native_noncanonical_and_extent_refusals(self):
        def frame(length, body=b""):
            return packed.MAGIC + struct.pack("<Q", length) + body

        raw = bytes(8192) + bytes(range(256))
        valid = packed.encode_payload(raw)
        invalid = {
            "empty": b"", "short-header": packed.MAGIC,
            "unknown-version": b"BMZE0000" + valid[8:], "zero-decoded": frame(0),
            "decoded-over-limit": frame(packed.DECODED_LIMIT + 1),
            "decoded-u64-overflow": frame((1 << 64) - 1), "missing-body": frame(1),
            "truncated-escape": frame(1, b"\0"), "zero-count": frame(1, b"\0\0"),
            "literal-overrun": frame(1, b"ab"), "zero-run-overrun": frame(1, b"\0\2"),
            "noncanonical-one-plus-one": frame(2, b"\0\1\0\1"),
            "noncanonical-254-plus-one": frame(255, b"\0\xfe\0\1"),
            "trailing-byte": valid + b"x", "truncated-frame": valid[:-1],
            "encoded-over-limit": frame(1, b"x" * (packed.FRAME_LIMIT - 15)),
        }
        for name, value in invalid.items():
            self.invoke(name, "packed-v1", value, refuse=True)
        for capacity in (0, packed.PREFIX, packed.PREFIX + len(raw) - 1):
            self.invoke("output-capacity-" + str(capacity), "packed-v1", valid, capacity, refuse=True)
        self.report["checks"]["canonical_extent_and_overflow_refusals"] = len(invalid) + 3

    def test_canonical_encoder_bounds(self):
        expected = {1: b"\0\1", 254: b"\0\xfe", 255: b"\0\xff",
                    256: b"\0\xff\0\1", 510: b"\0\xff\0\xff"}
        for length, body in expected.items():
            self.assertEqual(packed.encode_payload(bytes(length)),
                             packed.MAGIC + struct.pack("<Q", length) + body)
        for raw in (b"", bytearray(b"x"), bytes(packed.DECODED_LIMIT + 1),
                    b"x" * (packed.FRAME_LIMIT - 15)):
            with self.assertRaises(ValueError):
                packed.encode_payload(raw)
        self.report["checks"]["canonical_encoder_bounds"] = True

    def test_source_reader_refuses_aliases_and_mode_changes(self):
        directory = self.output / "source-reader"
        directory.mkdir()
        source = directory / "source"
        source.write_bytes(b"source bytes\n")
        source.chmod(0o644)
        self.assertEqual(packed.read_owned(source), b"source bytes\n")
        alias = directory / "alias"
        for kind in ("hardlink", "symlink", "nonregular", "mode", "size", "ancestor"):
            if kind == "hardlink":
                os.link(source, alias)
                candidate = source
            elif kind == "symlink":
                alias.symlink_to(source)
                candidate = alias
            elif kind == "nonregular":
                os.mkfifo(alias)
                candidate = alias
            elif kind == "mode":
                source.chmod(0o600)
                candidate = source
            elif kind == "size":
                with alias.open("xb") as stream:
                    stream.truncate((4 << 20) + 1)
                alias.chmod(0o644)
                candidate = alias
            else:
                alias.symlink_to(directory, target_is_directory=True)
                candidate = alias / source.name
            try:
                with self.assertRaises(ValueError, msg=kind):
                    packed.read_owned(candidate)
            finally:
                alias.unlink(missing_ok=True)
                source.chmod(0o644)
        self.assertEqual(packed.read_owned(source), b"source bytes\n")
        self.report["checks"]["source_alias_mode_and_extent_refusals"] = 6

    def test_current_nine_members_and_native_entry(self):
        image, receipt = packed.build(self.output / "current-nine")
        (self.output / "current-native.elf").write_bytes(image)
        payload = image[packed.PREFIX:]
        self.assertEqual(len(receipt["contained_parts"]), 9)
        self.assertFalse(receipt["runtime_rust_or_python_fallback"])
        self.assertTrue(receipt["packed_construction"]["decoder_runs_only_during_construction"])
        self.assertEqual(receipt["packed_construction"]["logical_payload"], identity(payload))
        self.assertGreater(len(payload), packed.FRAME_LIMIT)
        self.invoke("original-current-capacity-refused", "original", payload, refuse=True)
        rebuilt = self.invoke("current-nine-members", "packed-v1", packed.encode_payload(payload))
        self.assertEqual(image, rebuilt)
        for part in receipt["contained_parts"]:
            offset = part["entry_address"] - packed.BASE
            self.assertEqual(identity(image[offset:offset + part["bytes"]])["sha256"], part["sha256"])
        descriptor = sealed_executable(image, "bench-packed-v1-help")
        try:
            result = subprocess.run(["trnm-bench", "--help"], executable=f"/proc/self/fd/{descriptor}",
                                    pass_fds=(descriptor,), env={}, cwd=self.output, input=b"",
                                    capture_output=True, timeout=30)
        finally:
            os.close(descriptor)
        for stream, value in (("stdout", result.stdout), ("stderr", result.stderr)):
            (self.output / ("native-help." + stream + ".raw")).write_bytes(value)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        self.assertIn(b"Usage:", result.stdout)
        self.report["checks"]["current_nine_members_byte_identical"] = True
        self.report["checks"]["original_guard_actually_refused"] = True
        self.report["checks"]["actual_native_help_exit"] = result.returncode
        self.report["current_native_elf"] = identity(image)
        self.report["current_build_receipt"] = receipt


if __name__ == "__main__":
    unittest.main()
