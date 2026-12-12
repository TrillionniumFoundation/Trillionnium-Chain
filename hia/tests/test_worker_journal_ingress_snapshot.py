"""Complete raw-read/typed-decode/digest snapshots and ordinary public callers."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.worker_journal_ingress_snapshot import build, contract, original
from hia.platform.worker_journal_typed_read import fixtures, observe as typed_observe
from hia.platform.worker_journal_ingress_decode.qualification import cases as ingress_cases
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/worker_journal_ingress_snapshot"
PACK_SOURCE = ROOT / "hia/src/worker_agent/journal_ingress_pack.hepta"
PRODUCTS = {}


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def setUpModule():
    selected = os.environ.get("TRNM_JOURNAL_INGRESS_SNAPSHOT_EVIDENCE")
    if selected:
        directory = Path(selected)
        directory.mkdir(parents=True, exist_ok=False)
    else:
        temporary = tempfile.TemporaryDirectory(prefix="trnm-ingress-snapshot-")
        PRODUCTS["temporary"] = temporary
        directory = Path(temporary.name)
    PRODUCTS.update(directory=directory, methods=[], cases=[], consumers=[], original_parity_executed=False)
    (directory / "cases").mkdir()
    library, receipt = build.build(directory / "native")
    PRODUCTS.update(library=library, build=receipt)
    with NativeModule(PACK_SOURCE, backend="selfhost", byte_exports=("f0",)) as packer:
        shutil.copyfile(packer.library, directory / "ingress-pack.so")
        save(directory / "ingress-pack-receipt.json", packer.receipt)
    PRODUCTS["pack"] = directory / "ingress-pack.so"
    sources = dict(receipt["source_inputs"])
    for name in ("hia/src/worker_agent/journal_ingress_pack.hepta", "hia/src/worker_agent/journal_ingress_pack.md",
                 "hia/tools/generate_worker_journal_ingress_pack.py", "hia/platform/worker_journal_ingress_snapshot/original.py"):
        sources[name] = identity(ROOT / name)
    PRODUCTS["sources"] = sources
    save(directory / "qualification-source-before.json", sources)


def tearDownModule():
    if "sources" in PRODUCTS:
        after = {name: identity(ROOT / name) for name in PRODUCTS["sources"]}
        save(PRODUCTS["directory"] / "qualification-source-after.json", after)
        contract.require(after == PRODUCTS["sources"], "Snapshot qualification source changed during execution")
        save(PRODUCTS["directory"] / "observations.json", {
            "schema": "trnm.worker-journal-ingress-snapshot-qualification.v2",
            "dependency_profile": original.graph.dependency_profile(),
            "original_input_readback": PRODUCTS.get("original_readback"),
            "executed_methods": PRODUCTS["methods"], "cases": PRODUCTS["cases"],
            "consumers": PRODUCTS["consumers"], "source_inputs": after,
            "original_parity_executed": PRODUCTS["original_parity_executed"],
            "whole_worker_native": False, "production_activation": False,
            "historical_loader_hold_resolved": False, "retirement_accepted": False,
        })
    if "temporary" in PRODUCTS:
        PRODUCTS["temporary"].cleanup()


def valid_cases():
    full = {**ingress_cases.FULL, "task_id": (1 << 64) - 1,
            "created_at_unix_ms": (1 << 128) - 1, "assigned_at_unix_ms": (1 << 128) - 1,
            "reputation_delta": -(1 << 31), "text": "all fields 中文\n\0", "model_output": ""}
    encoded = ingress_cases.encoded(full)
    for name, raw, mode in (
        ("empty", b"", "regular"), ("missing", b"", "missing"),
        ("unicode-blank", fixtures.WHITE.encode() + b"\n", "regular"),
        ("base", fixtures.INGRESS + b"\n", "regular"),
        ("complete", encoded + b"\n", "regular"),
        ("complete-crlf", encoded + b"\r\n", "regular"),
        ("same-values-whitespace", b" \t" + encoded + b"  \r\n", "regular"),
        ("mixed", b" \r\n" + encoded + b"\r\n" + fixtures.INGRESS + b"\n", "regular"),
    ):
        yield {"name": name, "kind": 2, "raw": raw, "mode": mode}
    for mask in range(32):
        nested = {name: ("" if mask >> index & 1 else None)
                  for index, name in enumerate(ingress_cases.PROVENANCE)}
        raw = ingress_cases.encoded({**full, "llm_provenance": nested, "reputation_delta": (1 << 31) - 1}) + b"\n"
        yield {"name": "nested-options-" + str(mask), "kind": 2, "raw": raw}


def refusal_cases():
    for name, raw in (
        ("later-record", fixtures.INGRESS + b"\n{}\n"),
        ("later-record-physical", b"\n" + fixtures.INGRESS + b"\r\n\n[]\n"),
        ("raw-utf8-before-typed", b"{}\n\xff\n"),
        ("incomplete-before-utf8", b"{}\n\xff"),
        ("incomplete-after-valid", fixtures.INGRESS),
        ("non-json-unicode", b"\xc2\xa0" + fixtures.INGRESS + b"\n"),
        ("record-capacity-before-json", b"{}\n" * 100001),
    ):
        yield {"name": name, "kind": 2, "raw": raw}


def full_case():
    for case in fixtures.full_domain_cases():
        if case["name"] == "ingress-exact64mib-100000-records":
            return case
    raise AssertionError("Complete original journal fixture is absent")


def native_case(prefix, case, *, packing=True, lifetime=False):
    directory = PRODUCTS["directory"] / "cases" / (prefix + "-" + case["name"])
    supplied, path, before = fixtures.create(directory, case)
    request = {"directory": str(directory / "native"), "path_hex": supplied.hex(),
               "library": {"path": str(PRODUCTS["library"]), "identity": identity(PRODUCTS["library"])},
               "lifetime": lifetime}
    if packing:
        request["pack"] = {"path": str(PRODUCTS["pack"]), "identity": identity(PRODUCTS["pack"])}
    save(directory / "request.json", request)
    started = time.monotonic()
    argv = [sys.executable, "-B", str(HERE / "native.py")]
    try:
        completed = subprocess.run(argv, input=json.dumps(request).encode(),
                                   capture_output=True, timeout=60, check=False)
        stdout, stderr, code, timed_out = completed.stdout, completed.stderr, completed.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    (directory / "native.stdout.raw").write_bytes(stdout)
    (directory / "native.stderr.raw").write_bytes(stderr)
    save(directory / "native.command.json", {"argv": [sys.executable, "-B", str(HERE / "native.py")],
         "exit_code": code, "timed_out": timed_out, "timeout_seconds": 60, "seconds": time.monotonic() - started,
         "binary": request["library"]["identity"], "stdout": identity(directory / "native.stdout.raw"),
         "stderr": identity(directory / "native.stderr.raw")})
    contract.require(code == 0 and not timed_out and not stderr,
                     "Complete native snapshot observer failed: " + stderr.decode(errors="replace"))
    observed = json.loads(stdout)
    contract.require(observed == json.loads((directory / "native/observation.json").read_bytes()),
                     "Retained native snapshot observation differs")
    if not lifetime:
        contract.require(fixtures.snapshot(path) == before, "Snapshot read changed source file")
    if observed["status"] == 0:
        raw = b"" if case.get("mode") == "missing" else case["raw"]
        contract.require(observed["digest_hex"] == hashlib.sha256(raw).hexdigest(), "Actual raw journal digest differs")
        contract.require(observed["metadata"][4] == len(raw), "Observed raw extent differs")
    PRODUCTS["cases"].append({"name": prefix + "-" + case["name"], **observed})
    return directory, observed, supplied


def original_case(directory, supplied):
    raw, stderr, receipt = typed_observe.execute(directory, "original", PRODUCTS["original"],
                                                typed_observe.request(2, supplied))
    contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"] and not stderr,
                     "Complete original snapshot execution failed")
    contract.require(len(raw) >= 32, "Short original snapshot frame")
    magic, kind, phase, length = struct.unpack_from("<4Q", raw)
    contract.require(magic == original.MAGIC and kind == 2 and phase in (0, 1, 2)
                     and len(raw) == 32 + length, "Original snapshot observation frame differs")
    return phase, raw[32:]


def compare_original(directory, case, observed, reference):
    phase, payload = reference
    blob = (directory / "native/view.bin").read_bytes() if observed["status"] == 0 else b""
    error = (directory / "native/error.bin").read_bytes()
    if phase == 0:
        contract.require(len(payload) >= 40 and payload[:32].hex() == observed["digest_hex"],
                         "Complete original/native snapshot digest differs")
        semantic = payload[32:]
    else:
        semantic = payload
    comparison = typed_observe.compare(case, (phase, semantic), (observed["status"], error, blob), case["raw"])
    if phase == 0:
        packed = (directory / "native/packed.bin").read_bytes()
        count, = struct.unpack_from("<Q", semantic)
        contract.require(packed[:16] == b"WJINGE01" + struct.pack("<Q", count), "Original packed header differs")
        at, output_at = 8, 16
        for _ in range(count):
            length, = struct.unpack_from("<Q", semantic, at)
            at += 8
            wire = semantic[at:at + length]
            contract.require(wire[:16] == b"WJINGE01" + struct.pack("<Q", 1), "Original record wire differs")
            contract.require(packed[output_at:output_at + length - 16] == wire[16:],
                             "Complete HIA pack differs from an original typed field")
            at += length
            output_at += length - 16
        contract.require(at == len(semantic) and output_at == len(packed), "Original/native packed extent differs")
    save(directory / "comparison.json", comparison)
    return comparison


class NativeSnapshot(unittest.TestCase):
    def test_exact_native_source_and_component_objects(self):
        proof = PRODUCTS["build"]
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["owner_object"]["sha256"], contract.OWNER_OBJECT_SHA256)
        self.assertEqual(proof["digest_object"]["sha256"], contract.DIGEST_OBJECT_SHA256)
        self.assertTrue(proof["same_raw_owner_held_through_decode_and_hash"])
        self.assertTrue(proof["genuine_hia_digest_and_record_business_code"])
        self.assertFalse(proof["runtime_host_business_proxy"])
        self.assertEqual(len(proof["constructor_calls"]), 5)
        PRODUCTS["methods"].append(self._testMethodName)

    def test_raw_digest_and_complete_typed_field_observations(self):
        digests = {}
        for case in valid_cases():
            _, observed, _ = native_case("native", case)
            self.assertEqual(observed["status"], 0)
            self.assertTrue(observed["readonly"]["complete_allocation_in_mapping"])
            self.assertEqual(observed["record_calls"], observed["metadata"][3])
            self.assertEqual(observed["packing"]["record_count"], observed["metadata"][3])
            digests[case["name"]] = observed["digest_hex"]
        self.assertEqual(digests["empty"], digests["missing"])
        self.assertEqual(len({digests[name] for name in ("complete", "complete-crlf", "same-values-whitespace")}), 3)
        PRODUCTS["methods"].append(self._testMethodName)

    def test_raw_admission_and_later_typed_refusal_publish_no_owner(self):
        observed = {}
        for case in refusal_cases():
            _, row, _ = native_case("refusal", case)
            self.assertNotEqual(row["status"], 0)
            self.assertTrue(row["owner_output_unchanged"])
            self.assertFalse(row["owner_published"])
            observed[case["name"]] = row["status"]
        self.assertEqual(observed["raw-utf8-before-typed"], 6 << 32)
        self.assertEqual(observed["incomplete-before-utf8"], (3 << 32) | 9)
        self.assertEqual(observed["record-capacity-before-json"], (3 << 32) | 10)
        self.assertEqual(observed["later-record"] >> 32, 9)
        PRODUCTS["methods"].append(self._testMethodName)

    def test_immutable_snapshot_outlives_path_and_file(self):
        case = next(row for row in valid_cases() if row["name"] == "mixed")
        _, observed, _ = native_case("lifetime", case, lifetime=True)
        self.assertTrue(observed["lifetime"]["source_lock_released"])
        self.assertTrue(observed["lifetime"]["original_digest_and_full_view_unchanged"])
        self.assertTrue(observed["packing"]["direct_borrow_of_actual_snapshot"])
        PRODUCTS["methods"].append(self._testMethodName)

    def test_actual_64mib_100000_decodes_and_native_pack(self):
        _, observed, _ = native_case("full", full_case())
        self.assertEqual(observed["status"], 0)
        self.assertEqual(observed["metadata"][3:5], [100000, 64 << 20])
        self.assertEqual(observed["record_calls"], 100000)
        # The complete typed view includes a diagnostic/header for every row.
        # This map-form JSON fixture expands that view above the raw limit;
        # its compact packed wire can be smaller than the original JSON.
        self.assertGreater(observed["metadata"][1], 64 << 20)
        self.assertEqual(observed["packing"]["record_count"], 100000)
        self.assertTrue(observed["packing"]["all_fields_and_owned_suffixes_equal"])
        PRODUCTS["methods"].append(self._testMethodName)


class OriginalSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        PRODUCTS["original"], PRODUCTS["original_build"] = original.compile_original(PRODUCTS["directory"] / "original")
        PRODUCTS["original_readback"] = original.verify_original(PRODUCTS["directory"] / "original")

    def test_unchanged_original_snapshot_parity_including_full_domain(self):
        for field, value in (("schema", "trnm.worker-journal-ingress-snapshot-original.v1"),
                             ("dependency_profile", {}),
                             ("manifest", {"bytes": 0, "sha256": "0" * 64})):
            with self.subTest(current_reference_field=field), self.assertRaises(ValueError):
                original.verify_original(PRODUCTS["directory"] / "original",
                    override={**PRODUCTS["original_build"], field: value})
        boolean_exit = json.loads(json.dumps(PRODUCTS["original_build"]))
        boolean_exit["commands"][0]["exit_code"] = False
        with self.assertRaises(ValueError):
            original.verify_original(PRODUCTS["directory"] / "original", override=boolean_exit)
        for case in [*valid_cases(), *refusal_cases(), full_case()]:
            directory, observed, supplied = native_case("paired", case)
            reference = original_case(directory, supplied)
            compare_original(directory, case, observed, reference)
        PRODUCTS["original_parity_executed"] = True
        PRODUCTS["methods"].append(self._testMethodName)

    def test_c11_cpp17_public_owned_consumers(self):
        case = next(row for row in valid_cases() if row["name"] == "mixed")
        consumers = PRODUCTS["directory"] / "consumers"
        consumers.mkdir()
        source_identity = identity(HERE / "caller.c")
        for language, compiler, standard in (("c11", "gcc", "c11"), ("cpp17", "g++", "c++17")):
            tool = Path(shutil.which(compiler)).resolve(strict=True)
            tool_identity = identity(tool)
            for level in ("O0", "O2"):
                directory = consumers / (language + "-" + level)
                supplied, path, _ = fixtures.create(directory, case)
                phase, payload = original_case(directory, supplied)
                self.assertEqual(phase, 0)
                expected = directory / "expected.bin"
                expected.write_bytes(payload)
                executable = directory / "consumer"
                argv = [str(tool), "-x", "c" if language == "c11" else "c++", "-std=" + standard,
                        "-" + level, "-Wall", "-Wextra", "-Werror", str(HERE / "caller.c"),
                        "-x", "none", str(PRODUCTS["library"]), "-Wl,-rpath," + str(PRODUCTS["library"].parent),
                        "-o", str(executable)]
                completed = subprocess.run(argv, capture_output=True, timeout=30, check=False)
                (directory / "build.stdout.raw").write_bytes(completed.stdout)
                (directory / "build.stderr.raw").write_bytes(completed.stderr)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertFalse(completed.stdout or completed.stderr)
                run = subprocess.run([str(executable), os.fsdecode(path), str(expected)], capture_output=True, timeout=60, check=False)
                (directory / "consumer.stdout.raw").write_bytes(run.stdout)
                (directory / "consumer.stderr.raw").write_bytes(run.stderr)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertFalse(run.stderr)
                observed = json.loads(run.stdout)
                self.assertEqual(observed, {"status": "PASS", "ordinary_public_calls": 10, "complete_records": 2})
                self.assertEqual(identity(tool), tool_identity)
                self.assertEqual(identity(HERE / "caller.c"), source_identity)
                proof = {"language": language, "optimization": level, "compiler": {"path": str(tool), **tool_identity},
                         "compile_argv": argv, "source": source_identity, "product": identity(PRODUCTS["library"]),
                         "expected_original_payload": identity(expected), "executable": identity(executable), **observed}
                save(directory / "receipt.json", proof)
                PRODUCTS["consumers"].append(proof)
        PRODUCTS["methods"].append(self._testMethodName)


if __name__ == "__main__":
    unittest.main()
