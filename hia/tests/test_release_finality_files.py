"""Actual bounded file owners, private raw HIA leaf, and original Rust bytes API."""
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.release_finality_files.build import ENTRY, HERE, LinkedFiles
from hia.platform.release_finality_files.link_readback import verify_linked
from hia.platform.task_kernel.readback_provider import elf_object
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT, MAX_NUMBER, REFERENCE as SIGNER
from hia.tests.test_release_finality_bundle_wire import canonical
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, ORIGINAL, LOCK, WORKSPACE, build_original, run, sha,
)

LIMIT = 2097152
ORACLE = HERE / "original_files.rs"


def paths_frame(paths):
    encoded = [os.fsencode(path) for path in paths]
    return b"RLFP0001" + struct.pack("<3Q", *map(len, encoded)) + b"".join(encoded)


def material(directory, documents):
    directory.mkdir()
    paths = tuple(directory / name for name in ("committee.json", "context.json", "bundle.json"))
    for path, raw in zip(paths, documents, strict=True):
        path.write_bytes(raw)
    return paths


def invoke_files(executable, paths, env=None):
    completed = subprocess.run([str(executable), *map(str, paths)], capture_output=True,
                               timeout=40, env=env, check=False)
    if completed.stderr or len(completed.stdout) not in (8, 128):
        raise AssertionError((completed.returncode, completed.stdout[:256], completed.stderr[:1024]))
    status = struct.unpack_from("<Q", completed.stdout)[0]
    if (completed.returncode, len(completed.stdout)) != ((0, 128) if status == 0 else (1, 8)):
        raise AssertionError("Incomplete file result record")
    return status, completed.stdout[8:]


class ReleaseFinalityFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-finality-file-tests-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.documents = tuple(path.read_bytes() for path in (COMMITTEE, CONTEXT, FIXTURE))
        original_dir = cls.root / "original"
        original_dir.mkdir()
        cls.oracle, cls.env, cls.combined, cls.dependencies = build_original(original_dir, reference=ORACLE)
        cls.baseline_paths = material(cls.root / "baseline", cls.documents)
        cls.baseline = invoke_files(cls.oracle, cls.baseline_paths, cls.env)
        if cls.baseline[0] != 0:
            raise AssertionError("Original fixture refused")
        cls.native, cls.observed = {}, {}
        for backend in ("selfhost", "direct"):
            cls.native[backend] = LinkedFiles(backend)
            cls.addClassCleanup(cls.native[backend].close)
            cls.observed[backend] = LinkedFiles(backend, observed=True)
            cls.addClassCleanup(cls.observed[backend].close)

    def test_actual_files_match_original_public_verifier(self):
        pins = (ORIGINAL, ORACLE, LOCK, WORKSPACE, COMMITTEE, CONTEXT, FIXTURE, SIGNER)
        frozen = tuple(map(sha, pins))
        directory = self.root / "file-cases"
        directory.mkdir()
        cases = [("retained real files", self.baseline_paths)]
        signing = self.root / "signing"
        signing.mkdir()
        signer, env, _, _ = build_original(signing, reference=SIGNER)
        generated = run([str(signer), "--signed-bundle"], env=env, timeout=30,
                        stdin=f"32 22 10 {MAX_NUMBER} {MAX_NUMBER} {MAX_NUMBER} 32 32 1\n")
        self.assertFalse(generated.stderr)
        item = json.loads(generated.stdout)
        largest = tuple(canonical(item[key]) for key in ("committee", "context", "bundle"))
        self.assertEqual(len(largest[2]), 28278)
        cases.append(("original signed maximum", material(directory / "maximum", largest)))
        for index, raw in enumerate(self.documents):
            for label, changed in (("empty", b""), ("truncated", raw[:-1]),
                                   ("exact original limit", raw+b" "*(LIMIT-len(raw))),
                                   ("original limit plus one", b"x"*(LIMIT+1))):
                values = list(self.documents)
                values[index] = changed
                cases.append(((index, label), material(directory / f"bytes-{index}-{len(cases)}", values)))
            for kind in ("missing", "directory", "symlink", "fifo"):
                paths = material(directory / f"path-{index}-{kind}", self.documents)
                target = paths[index]
                target.unlink()
                if kind == "directory":
                    target.mkdir()
                elif kind == "symlink":
                    actual = target.with_name("actual.json")
                    actual.write_bytes(raw)
                    target.symlink_to(actual)
                elif kind == "fifo":
                    os.mkfifo(target, 0o600)
                cases.append(((index, kind), paths))
        cases.append(("three actual maximum files", material(directory / "three-maxima",
                                                             (b"x"*LIMIT, b"y"*LIMIT, b"z"*LIMIT))))
        paths = list(material(directory / "device", self.documents))
        paths[0] = Path("/dev/null")
        cases.append(("character device refused", tuple(paths)))
        cases.append(("empty last path refused before open", (*self.baseline_paths[:2], "")))
        cases.append(("oversized last path refused before open", (*self.baseline_paths[:2], "x"*4096)))
        paths = material(directory / "non-utf8", self.documents)
        special = paths[0].with_name("committee-\udcff.json")
        paths[0].rename(special)
        cases.append(("actual non-UTF8 Unix path", (special, *paths[1:])))
        invalid = copy.deepcopy(json.loads(self.documents[2]))
        signature = bytearray.fromhex(invalid["commit"]["votes"][-1]["signature"])
        signature[-1] ^= 1
        invalid["commit"]["votes"][-1]["signature"] = signature.hex()
        cases.append(("late signature failure", material(directory / "signature",
                      (*self.documents[:2], canonical(invalid)))))
        expected = [invoke_files(self.oracle, paths, self.env) for _, paths in cases]
        self.assertEqual(expected[1][0], 0)
        out = b"O"*137
        for backend, native in self.native.items():
            for (label, paths), (code, value) in zip(cases, expected, strict=True):
                data = paths_frame(paths)
                got = native.call(ENTRY, [data, out], timeout=45).require_returned()
                with self.subTest(backend=backend, case=label):
                    self.assertEqual(got.value == 0, code == 0)
                    self.assertIn(got.value, (code,) if code == 0 or code >= 32 else (1, code))
                    self.assertEqual(got.arguments, [data, value+out[len(value):]])
            for at in (0, 1, 3, len(cases)-2, len(cases)-1):
                actual = invoke_files(native.executable, cases[at][1])
                original = expected[at]
                self.assertEqual(actual[0] == 0, original[0] == 0)
                self.assertEqual(actual[1], original[1])
            print(json.dumps({"owner_backend": backend, "raw_backend": "selfhost",
                "artifact_sha256": native.artifact_sha256,
                "executable_sha256": native.receipt["executable_sha256"],
                "actual_file_comparisons": len(cases), "actual_cli_comparisons": 5,
                "maximum_original_bundle_bytes": len(largest[2]),
                "largest_actual_aggregate_raw_bytes": 3*LIMIT+32,
                "retained_rust_bytes_source": frozen[0], "file_adapter_source": frozen[1],
                "combined_source": self.combined, "dependencies": self.dependencies,
                "retained_file_cli_exists": False}, sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, pins)))

    def test_io_failures_release_descriptors_and_preserve_full_abi_status(self):
        faults = {"none": 0, "short": 0, "eintr-once": 0, "eintr-eight": 0,
                  "eintr-exhausted": 37, "stat-ebadf": 34, "post-stat-ebadf": 34,
                  "read-ebadf": 37, "truncate": 37, "grow": 40, "mtime": 40, "close-eio": 38}
        for backend, native in self.observed.items():
            for fault, expected in faults.items():
                folder = self.root / f"observed-{backend}-{fault}"
                paths = material(folder, self.documents)
                trace = folder / "trace.jsonl"
                data, out = paths_frame(paths), b"Q"*137
                with patch.dict(os.environ, {"TRNM_FINALITY_FILE_FAULT": fault,
                                             "TRNM_FINALITY_FILE_TRACE": str(trace)}):
                    got = native.call(ENTRY, [data, out], timeout=45).require_returned()
                observed = json.loads(trace.read_text())
                with self.subTest(backend=backend, fault=fault):
                    self.assertEqual(got.value, expected)
                    value = self.baseline[1] if expected == 0 else b""
                    self.assertEqual(got.arguments, [data, value+out[len(value):]])
                    self.assertEqual((observed["live"], observed["residual_fds"]), (0, 0))
                    self.assertEqual(observed["status"], expected)
                    self.assertEqual(observed["leaf_calls"], int(expected == 0))
                    if expected == 0:
                        self.assertEqual(observed["bytes"], sum(map(len, self.documents)))
                        self.assertEqual(observed["leaf_size"], 32+observed["bytes"])
                        self.assertEqual((observed["opens"], observed["close_requests"], observed["eof"]), (3, 3, 3))
                    if fault == "short":
                        self.assertGreater(observed["reads"], 20)
                    if fault == "eintr-eight":
                        self.assertEqual(observed["interrupts"], 8)
                    if fault == "close-eio":
                        self.assertEqual((observed["opens"], observed["close_requests"], observed["actual_closes"]), (1, 1, 1))
            data, out = paths_frame(self.baseline_paths), b"B"*137
            invalid = [b"", data[:31], b"X"+data[1:], data[:-1], data+b"x",
                       data[:8]+struct.pack("<Q", (1 << 64)-1)+data[16:],
                       data[:32]+b"\0"+data[33:]]
            for value in invalid:
                got = native.call(ENTRY, [value, out]).require_returned()
                self.assertEqual((got.value, got.arguments), (32, [value, out]))
            for capacity in (0, 119):
                got = native.call(ENTRY, [data, out[:capacity]]).require_returned()
                self.assertEqual((got.value, got.arguments), (2, [data, out[:capacity]]))
            if backend == "direct":
                trace = self.root / "actual-owner-abi.jsonl"
                with patch.dict(os.environ, {"TRNM_FINALITY_FILE_FAULT": "owner-abi",
                                             "TRNM_FINALITY_FILE_TRACE": str(trace)}):
                    got = native.call(ENTRY, [data, out])
                self.assertEqual((got.status, got.abi_status, got.value), ("returned", 1, 0))
                self.assertEqual(got.arguments, [data, out])
                report = json.loads(trace.read_text())
                self.assertEqual(report["status"], 1 << 32)
                self.assertEqual((report["opens"], report["leaf_calls"], report["live"]), (0, 0, 0))
            print(json.dumps({"owner_backend": backend, "observer_artifact": native.artifact_sha256,
                "actual_io_controls": len(faults), "local_frame_capacity_controls": 9,
                "live_descriptors_after_each": 0, "late_close_error_is_explicit_injection": True,
                "full_direct_abi_refusal_exercised": backend == "direct"}, sort_keys=True), flush=True)

    def test_final_link_rejects_changed_native_bytes_and_call_target(self):
        from hia.tools import qualify
        source_inputs = qualify.sources()
        compiler_binding = json.loads((qualify.ROOT / "hia/qualification/compiler-binding.json").read_text())
        for backend, native in self.native.items():
            evidence = qualify.linked_build_record(native, source_inputs)
            self.assertNotIn("__snprintf_chk", native.receipt["dynamic"]["imports"])
            observed_imports = set(self.observed[backend].receipt["dynamic"]["imports"])
            self.assertTrue({"snprintf", "__snprintf_chk"} & observed_imports)
            self.assertEqual(qualify.validate_linked_build(evidence, source_inputs), (
                "mixed" if backend == "direct" else "selfhost", {compiler_binding["compiler_sha256"]}))
            wrong = copy.deepcopy(evidence)
            wrong["units"]["raw"]["chain_migration"]["backend"] = "direct"
            with self.assertRaisesRegex(ValueError, "phase emitter"):
                qualify.validate_linked_build(wrong, source_inputs)
            wrong = copy.deepcopy(evidence)
            wrong["backend"] = "direct"
            with self.assertRaisesRegex(ValueError, "emitter classification"):
                qualify.validate_linked_build(wrong, source_inputs)
            wrong = copy.deepcopy(evidence)
            del wrong["units"]["raw"]
            with self.assertRaisesRegex(ValueError, "phase roster"):
                qualify.validate_linked_build(wrong, source_inputs)
            wrong = copy.deepcopy(evidence)
            wrong["link_sources"]["hia/platform/release_finality_files/carrier.c"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "source map"):
                qualify.validate_linked_build(wrong, source_inputs)
            objects = [(native.library.parent/name).read_bytes()
                       for name in ("step-private.o", "raw-private.o")]
            raw = native.library.read_bytes()
            valid = verify_linked(raw, objects)
            self.assertTrue(valid["exact_native_instructions"])
            symbols = subprocess.run(["nm", "-S", "--defined-only", str(native.library)],
                                     check=True, capture_output=True, text=True).stdout.splitlines()
            symbol = next(row.split() for row in symbols if row.split()[-1] == "trnm_finality_files_raw")
            address = int(symbol[0], 16)
            header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
            sections = [struct.unpack_from("<IIQQQQIIQQ", raw, header[6]+64*i)
                        for i in range(header[12])]
            section = next(s for s in sections if s[1] == 1 and s[2] & 4 and
                           s[3] <= address < s[3]+s[5])
            first = section[4]+address-section[3]
            module = elf_object(objects[1])
            relocation = module["relocations"][0][0]
            for at in (first, first+relocation):
                changed = bytearray(raw)
                changed[at] ^= 1
                with self.subTest(backend=backend, offset=at), self.assertRaises(ValueError):
                    verify_linked(bytes(changed), objects)
