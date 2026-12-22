"""Complete query formatting against the byte-exact ordinary Rust/Serde types."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_worker_audit_jsonl_row as original
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "trillionnium/crates/trnm-worker-agent/src/audit.rs"
HIA = ROOT / "hia/src/worker_agent"
INVALID, CAPACITY = 0xffffffff, 0xfffffffe
PAD = b"\xa5" * 257
SCRATCH = b"\x19\x7e\xa3"
EVIDENCE_ROOT = None
ORACLE_REUSE_DIRECTORY = None
QUERY_TYPES_BYTES = 867
QUERY_TYPES_SHA256 = "f4b36231d719b9f51ed2fabd8a62c27dab97b3ffaddf65680e8f4216ded71857"
RECORD_SHA256 = "ce6f7afdc8ae277af66fa2afe9233dfb93b9db59e89051e97aa1f15a54a518e1"
SOURCES = {name: HIA / ("audit_query_" + name + ".hepta")
           for name in ("row", "row_measure", "layout", "layout_measure")}
QUERY_RUNNER = r'''
use std::io::{self, BufRead, Write};

#[derive(Deserialize)]
struct OracleRequest {
    hit_indexes: Vec<usize>,
    records: Vec<EnterpriseAuditExportRecord>,
    provenance_fingerprint: Option<String>,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut sink = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let request: OracleRequest = serde_json::from_str(&line?)?;
        let out = QueryAuditOutput {
            hit_indexes: request.hit_indexes,
            records: request.records.into_iter().map(QueryAuditRecord::from).collect(),
            provenance_fingerprint: request.provenance_fingerprint,
        };
        let text = serde_json::to_string_pretty(&out)?;
        sink.write_all(&(text.len() as u64).to_le_bytes())?;
        sink.write_all(text.as_bytes())?;
    }
    Ok(())
}
'''


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def original_types(raw=None):
    raw = AUDIT.read_bytes() if raw is None else raw
    record = re.findall(
        rb"(?ms)^#\[derive\(Debug, Clone, Serialize, Deserialize, PartialEq, Eq\)\]\n"
        rb"pub\(crate\) struct EnterpriseAuditExportRecord \{\n.*?^\}\n", raw)
    query = re.findall(
        rb"(?ms)^#\[derive\(Debug, Serialize\)\]\npub\(crate\) struct QueryAuditRecord \{\n"
        rb".*?^pub\(crate\) struct QueryAuditOutput \{\n.*?^\}\n\n", raw)
    if len(record) != 1 or sha256(record[0]).hexdigest() != RECORD_SHA256:
        raise AssertionError("Actual ordinary export record changed")
    if len(query) != 1 or identity(query[0]) != {
            "bytes": QUERY_TYPES_BYTES, "sha256": QUERY_TYPES_SHA256}:
        raise AssertionError("Actual ordinary query types or From changed")
    return record[0], query[0]


def build_query_oracle(directory, reuse=None):
    record, query = original_types()
    directory.mkdir(exist_ok=False)
    if reuse is None:
        dependency_root = directory / "original-dependencies"
        dependency_root.mkdir()
        _, prior = original.build_rust_oracle(dependency_root)
    else:
        dependency_root = Path(reuse)
        prior = json.loads((dependency_root / "proof.json").read_text())
        if prior["cargo_lock_sha256"] != sha256(original.LOCK.read_bytes()).hexdigest():
            raise AssertionError("Reused oracle workspace lock differs")
        if prior["projected_lock_sha256"] != sha256((dependency_root / "Cargo.lock").read_bytes()).hexdigest():
            raise AssertionError("Reused projected dependency lock differs")
        wanted = sorted((name, row["version"]) for name, row in original.locked_dependencies().items())
        if [list(row) for row in wanted] != prior["actual_locked_packages"]:
            raise AssertionError("Reused exact dependency graph differs")
        if prior["rust_declaration_sha256"] != RECORD_SHA256:
            raise AssertionError("Reused original record identity differs")
    deps = dependency_root / "target/debug/deps"
    inputs = {str(path): identity(path.read_bytes()) for path in sorted(deps.iterdir())
              if path.is_file() and path.suffix in {".rlib", ".so"}}
    selected = {}
    for name in ("serde", "serde_json"):
        matches = list(deps.glob("lib" + name + "-*.rlib"))
        if len(matches) != 1:
            raise AssertionError("Original exact Rust dependency is ambiguous: " + name)
        selected[name] = matches[0]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             timeout=15).stdout.decode().strip()
    if version.split()[:2] != ["rustc", "1.95.0"]:
        raise AssertionError("Pinned Rust 1.95.0 is required")
    source = b"use serde::{Deserialize, Serialize};\n" + record + b"\n" + query + QUERY_RUNNER.encode()
    source_path = directory / "query_oracle.rs"
    source_path.write_bytes(source)
    binary = directory / "query-oracle"
    command = [rustc, "--edition=2021", "--crate-name", "trnm_worker_query_original_oracle",
               "-C", "opt-level=1", "-C", "debuginfo=0", "-L", "dependency=" + str(deps),
               "--extern", "serde=" + str(selected["serde"]),
               "--extern", "serde_json=" + str(selected["serde_json"]),
               str(source_path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (directory / "compile.command.json").write_text(json.dumps(command, indent=2) + "\n")
    (directory / "compile.stdout.raw").write_bytes(result.stdout)
    (directory / "compile.stderr.raw").write_bytes(result.stderr)
    if result.returncode:
        raise AssertionError("Original query oracle compilation failed: " + result.stderr.decode(errors="replace"))
    after = {str(path): identity(path.read_bytes()) for path in sorted(deps.iterdir())
             if path.is_file() and path.suffix in {".rlib", ".so"}}
    if inputs != after:
        raise AssertionError("Original oracle dependency objects changed")
    proof = {"record": identity(record), "query_types_and_from": identity(query),
             "source": identity(source), "binary": identity(binary.read_bytes()),
             "rustc": version, "dependency_objects": inputs, "dependency_graph": prior,
             "reused_original_dependency_directory": None if reuse is None else str(dependency_root),
             "command": command, "returncode": result.returncode,
             "stdout": identity(result.stdout), "stderr": identity(result.stderr)}
    (directory / "proof.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return binary, proof


def ask_oracle(binary, cases, evidence=None):
    request = b"".join(json.dumps(case, ensure_ascii=False, separators=(",", ":")).encode()
                       + b"\n" for case in cases)
    result = subprocess.run([str(binary)], input=request, capture_output=True, timeout=180)
    if evidence is not None:
        evidence.mkdir(exist_ok=False)
        (evidence / "request.jsonl").write_bytes(request)
        (evidence / "stdout.raw").write_bytes(result.stdout)
        (evidence / "stderr.raw").write_bytes(result.stderr)
        (evidence / "command.json").write_text(json.dumps({
            "argv": [str(binary)], "returncode": result.returncode,
            "request": identity(request), "stdout": identity(result.stdout),
            "stderr": identity(result.stderr)}, indent=2, sort_keys=True) + "\n")
    if result.returncode or result.stderr:
        raise AssertionError("Original query oracle refused its typed input")
    cursor, values = 0, []
    for _ in cases:
        if cursor + 8 > len(result.stdout):
            raise AssertionError("Original query oracle truncated its length")
        length = int.from_bytes(result.stdout[cursor:cursor + 8], "little")
        cursor += 8
        if cursor + length > len(result.stdout):
            raise AssertionError("Original query oracle truncated its output")
        values.append(result.stdout[cursor:cursor + length])
        cursor += length
    if cursor != len(result.stdout):
        raise AssertionError("Original query oracle returned extra bytes")
    return values


def query(hits, records, fingerprint=None):
    return {"hit_indexes": list(hits),
            "records": [dict(zip(original.FIELDS, row, strict=True)) for row in records],
            "provenance_fingerprint": fingerprint}


def layout_frame(kind, arg0=0, arg1=0, fingerprint=None):
    payload = b"" if fingerprint is None else fingerprint.encode("utf-8")
    return struct.pack("<4sBBQQ", b"WQF1", kind, int(fingerprint is not None), arg0, arg1) + payload


def layout_expected(kind, arg0=0, arg1=0, fingerprint=None):
    if kind == 0:
        return b'{\n  "hit_indexes": ['
    if kind == 1:
        return (b"\n    " if arg0 == 0 else b",\n    ") + str(arg1).encode()
    if kind == 2:
        return (b"\n  " if arg0 else b"") + b'],\n  "records": ['
    if kind == 3:
        return b"\n" if arg0 == 0 else b",\n"
    if kind != 4:
        raise AssertionError("Invalid fixture kind")
    result = (b"\n  " if arg0 else b"") + b"]"
    if fingerprint is not None:
        result += b',\n  "provenance_fingerprint": ' + json.dumps(fingerprint, ensure_ascii=False).encode()
    return result + b"\n}"


def row_cases():
    cases = list(original.records())
    base = list(cases[0])
    controls = "".join(chr(code) for code in range(128))
    for value in ("", controls, "請求|😀e\u0301\u2028\u2029\x00\"\\/", "X" * 4097):
        for slot in original.TEXT:
            row = base.copy()
            row[slot] = value
            cases.append(tuple(row))
    return cases


def layout_cases():
    full = (0, 1, 9, 10, (1 << 32) - 1, 1 << 32, 1 << 63, (1 << 64) - 1)
    cases = [(0, 0, 0, None)]
    cases += [(1, position, value, None) for position in full for value in full]
    cases += [(kind, value, 0, None) for kind in (2, 3) for value in full]
    texts = (None, "", "MixedCase-OPAQUE", "FP|請求😀\x00\n\"\\", "\x01" * 1000, "z" * 4097)
    cases += [(4, count, 0, text) for count in full for text in texts]
    return cases


class WorkerAuditQueryNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if EVIDENCE_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="worker-audit-query-")
            cls.addClassCleanup(temporary.cleanup)
            root = Path(temporary.name)
            cls.evidence = None
        else:
            root = Path(EVIDENCE_ROOT)
            cls.evidence = root
        cls.oracle, cls.oracle_proof = build_query_oracle(root / "oracle", ORACLE_REUSE_DIRECTORY)
        cls.rows = row_cases()
        requests = [query([], [row]) for row in cls.rows]
        evidence = None if cls.evidence is None else cls.evidence / "rows-oracle"
        outputs = ask_oracle(cls.oracle, requests, evidence)
        prefix = b'{\n  "hit_indexes": [],\n  "records": [\n'
        suffix = b"\n  ]\n}"
        cls.expected_rows = []
        for output in outputs:
            if not output.startswith(prefix) or not output.endswith(suffix):
                raise AssertionError("Original nested query row extent differs")
            cls.expected_rows.append(output[len(prefix):-len(suffix)])
        cls.modules = {}
        cls.native_calls = {}
        for backend in ("selfhost", "direct"):
            for name, source in SOURCES.items():
                native = NativeModule(source, backend=backend, byte_exports=("f0",))
                cls.addClassCleanup(native.close)
                cls.modules[backend, name] = native
                cls.native_calls[backend, name] = 0
                if cls.evidence is not None:
                    label = name + "-" + backend
                    (cls.evidence / (label + ".so")).write_bytes(native.library.read_bytes())
                    (cls.evidence / (label + ".receipt.json")).write_text(
                        json.dumps(native.receipt, indent=2, sort_keys=True) + "\n")
                    (cls.evidence / (label + ".core.json")).write_text(
                        json.dumps(native.document, sort_keys=True) + "\n")
        print("query original oracle " + json.dumps({
            "record": cls.oracle_proof["record"],
            "types": cls.oracle_proof["query_types_and_from"],
            "binary": cls.oracle_proof["binary"], "rustc": cls.oracle_proof["rustc"]},
            sort_keys=True), flush=True)

    @classmethod
    def tearDownClass(cls):
        coverage = {backend + "/" + name: count for (backend, name), count in cls.native_calls.items()}
        if cls.evidence is not None:
            (cls.evidence / "native-call-counts.json").write_text(
                json.dumps(coverage, indent=2, sort_keys=True) + "\n")
        print("query native call counts " + json.dumps(coverage, sort_keys=True), flush=True)

    def calls(self, backend, name, plans):
        native = self.modules[backend, name]
        returned = []
        for start in range(0, len(plans), 64):
            batch = plans[start:start + 64]
            observed = native.call_many([("f0", (raw, initial, scratch))
                                         for raw, initial, scratch, _, _ in batch])
            self.native_calls[backend, name] += len(batch)
            self.assertEqual(len(observed), len(batch))
            for actual, (raw, initial, scratch, value, expected) in zip(observed, batch, strict=True):
                actual.require_returned()
                self.assertEqual((actual.value, tuple(actual.arguments)),
                                 (value, (raw, expected, scratch)),
                                 (backend, name, raw[:120], len(initial)))
                returned.append(actual.arguments[1][:value] if value < CAPACITY else None)
        return returned

    def test_pretty_rows_match_original_serde_on_both_backends(self):
        field_names = (*original.FIELDS, "proof_type", "settlement_status", "timestamp_unix_ms")
        self.assertEqual(len(field_names), 21)
        for row, expected in zip(self.rows, self.expected_rows, strict=True):
            decoded = json.loads(expected)
            self.assertEqual(tuple(decoded), field_names)
            self.assertIsNone(decoded["proof_type"])
            self.assertIsNone(decoded["timestamp_unix_ms"])
            self.assertEqual(decoded["settlement_status"], row[2])
            self.assertTrue(expected.startswith(b"    {\n      "))
            self.assertTrue(expected.endswith(b"\n    }"))
        for backend in ("selfhost", "direct"):
            measure, emit = [], []
            for row, expected in zip(self.rows, self.expected_rows, strict=True):
                raw = original.frame(row)
                measure.append((raw, b"", SCRATCH, len(expected), b""))
                initial = b"\xa5" * (len(expected) + 11)
                emit.append((raw, initial, SCRATCH, len(expected), expected + initial[len(expected):]))
            self.calls(backend, "row_measure", measure)
            self.calls(backend, "row", emit)

    def test_layout_and_complete_assembled_output_match_original_serde(self):
        vectors = layout_cases()
        for backend in ("selfhost", "direct"):
            for name, measuring in (("layout_measure", True), ("layout", False)):
                plans = []
                for kind, arg0, arg1, fingerprint in vectors:
                    raw = layout_frame(kind, arg0, arg1, fingerprint)
                    expected = layout_expected(kind, arg0, arg1, fingerprint)
                    initial = b"\xa5" * (len(expected) + 7)
                    want = initial if measuring else expected + initial[len(expected):]
                    plans.append((raw, initial, SCRATCH, len(expected), want))
                self.calls(backend, name, plans)
        scenarios = [
            ([], [], None), ([], [], ""), ([], [0], None),
            ([(1 << 64) - 1, 0, (1 << 64) - 1], [], "Opaque|FP\x00\n"),
            ([9, 1, 9, 0], [2, 0, 2], None),
            ([7], [i % len(self.rows) for i in range(129)], "MiXeDCase"),
            ([], [len(self.rows) - 1, len(self.rows) - 2], "請求😀\\\""),
            ([2, 0], [1], "\x01" * 1000),
        ]
        requests = [query(hits, [self.rows[i] for i in indexes], fp)
                    for hits, indexes, fp in scenarios]
        evidence = None if self.evidence is None else self.evidence / "assembled-oracle"
        expected_outputs = ask_oracle(self.oracle, requests, evidence)
        observations = []
        for case, ((hits, indexes, fp), expected) in enumerate(zip(scenarios, expected_outputs, strict=True)):
            fragments = [("layout", layout_frame(0), layout_expected(0))]
            fragments.extend(("layout", layout_frame(1, i, value), layout_expected(1, i, value))
                             for i, value in enumerate(hits))
            fragments.append(("layout", layout_frame(2, len(hits)), layout_expected(2, len(hits))))
            for position, index in enumerate(indexes):
                fragments.append(("layout", layout_frame(3, position), layout_expected(3, position)))
                fragments.append(("row", original.frame(self.rows[index]), self.expected_rows[index]))
            fragments.append(("layout", layout_frame(4, len(indexes), fingerprint=fp),
                              layout_expected(4, len(indexes), fingerprint=fp)))
            for backend in ("selfhost", "direct"):
                actual_parts = [None] * len(fragments)
                for name in ("row", "layout"):
                    owned = [(i, raw, value) for i, (kind, raw, value) in enumerate(fragments) if kind == name]
                    measurements = [(raw, b"", SCRATCH, len(value), b"") for _, raw, value in owned]
                    self.calls(backend, name + "_measure", measurements)
                    emissions = [(raw, b"\xa5" * (len(value) + 3), SCRATCH, len(value), value + b"\xa5" * 3)
                                 for _, raw, value in owned]
                    emitted = self.calls(backend, name, emissions)
                    for (index, _, _), value in zip(owned, emitted, strict=True):
                        actual_parts[index] = value
                self.assertTrue(all(part is not None for part in actual_parts))
                actual = b"".join(actual_parts)
                self.assertEqual(actual, expected, (backend, case))
                self.assertFalse(actual.endswith(b"\n"))
                if self.evidence is not None:
                    (self.evidence / ("assembled-" + backend + "-" + str(case) + ".json")).write_bytes(actual)
                observations.append({"backend": backend, "case": case, "hits": len(hits),
                                     "rows": len(indexes), "output": identity(actual)})
        if self.evidence is not None:
            (self.evidence / "assembled-coverage.json").write_text(
                json.dumps(observations, indent=2, sort_keys=True) + "\n")

    def test_validation_capacity_and_every_mutable_span_remain_atomic(self):
        valid_row = original.frame(self.rows[0])
        invalid_rows = [valid_row[:n] for n in range(108)]
        invalid_rows += [b"BAD!" + valid_row[4:], valid_row + b"x"]
        for mask in (1 << 15, 1 << 16, 0xffffffff):
            changed = bytearray(valid_row)
            struct.pack_into("<I", changed, 4, mask)
            invalid_rows.append(bytes(changed))
        for slot, maximum in ((1, 0xffffffff), (2, 255), (3, 65535),
                              (4, 0xffffffff), (5, 255), (6, 0xffffffff)):
            absent = bytearray(valid_row)
            struct.pack_into("<Q", absent, 8 + slot * 8, 1)
            invalid_rows.append(bytes(absent))
            present = bytearray(valid_row)
            struct.pack_into("<I", present, 4, 1 << (slot + 8))
            struct.pack_into("<Q", present, 8 + slot * 8, maximum + 1)
            invalid_rows.append(bytes(present))
        absent_text = bytearray(valid_row)
        struct.pack_into("<I", absent_text, 104, 1)
        invalid_rows.append(bytes(absent_text) + b"x")
        bad_utf8 = (b"\xff", b"\x80", b"\xc0\xa0", b"\xe0\x80\x80",
                    b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x80",
                    b"\xf0\x9f\x98", b" " * 25000 + b"\xff")
        for value in bad_utf8:
            changed = bytearray(valid_row)
            struct.pack_into("<I", changed, 4, 1 << 8)
            struct.pack_into("<I", changed, 104, len(value))
            invalid_rows.append(bytes(changed) + value)
        split = bytearray(valid_row)
        struct.pack_into("<I", split, 64, 1)
        struct.pack_into("<I", split, 68, 2)
        invalid_rows.append(bytes(split) + b"\xe2\x82\xac")
        wrong_extent = bytearray(valid_row)
        struct.pack_into("<I", wrong_extent, 64, 0xffffffff)
        invalid_rows.append(bytes(wrong_extent))
        valid_layout = layout_frame(0)
        invalid_layouts = [valid_layout[:n] for n in range(22)]
        invalid_layouts += [b"BAD!" + valid_layout[4:],
                           layout_frame(5), layout_frame(255),
                           layout_frame(0, 1), layout_frame(0, 0, 1)]
        for kind in range(5):
            if kind != 1:
                invalid_layouts.append(layout_frame(kind, 0, 1))
            if kind != 4:
                invalid_layouts.append(layout_frame(kind, fingerprint=""))
                invalid_layouts.append(layout_frame(kind) + b"x")
        invalid_layouts += [layout_frame(4) + b"x"]
        for flag in (2, 255):
            raw = bytearray(layout_frame(4))
            raw[5] = flag
            invalid_layouts.append(bytes(raw))
        invalid_layouts += [layout_frame(4, fingerprint="") + value for value in bad_utf8]
        for backend in ("selfhost", "direct"):
            for prefix, malformed in (("row", invalid_rows), ("layout", invalid_layouts)):
                plans = [(raw, initial, scratch, INVALID, initial)
                         for raw in malformed for initial in (b"", PAD[:1], PAD)
                         for scratch in (b"", SCRATCH)]
                self.calls(backend, prefix, plans)
                self.calls(backend, prefix + "_measure", plans)
            valid = [("row", original.frame(self.rows[i]), self.expected_rows[i])
                     for i in (0, 1, len(self.rows) - 1)]
            valid += [("layout", layout_frame(*args), layout_expected(*args))
                      for args in ((0, 0, 0, None), (1, (1 << 64) - 1, (1 << 64) - 1, None),
                                   (4, 0, 0, None), (4, 1, 0, "\x01" * 1000))]
            for prefix in ("row", "layout"):
                measurements, emissions = [], []
                for kind, raw, value in valid:
                    if kind != prefix:
                        continue
                    for count in (0, 1, len(value) - 1, len(value), len(value) + 13):
                        initial = b"\xa5" * count
                        measurements.append((raw, initial, SCRATCH, len(value), initial))
                        if count < len(value):
                            emissions.append((raw, initial, SCRATCH, CAPACITY, initial))
                        else:
                            emissions.append((raw, initial, SCRATCH, len(value),
                                              value + initial[len(value):]))
                self.calls(backend, prefix + "_measure", measurements)
                self.calls(backend, prefix, emissions)
        if self.evidence is not None:
            (self.evidence / "refusal-coverage.json").write_text(json.dumps({
                "invalid_row_frames": len(invalid_rows), "invalid_layout_frames": len(invalid_layouts),
                "backends": 2, "entries": 4, "output_capacities_per_invalid": 3,
                "scratch_spans_per_invalid": 2, "full_validation_precedes_emit_capacity": True,
                "measure_ignores_output_capacity": True}, indent=2, sort_keys=True) + "\n")

    def test_original_helpers_and_oracle_source_guards_remain_exact(self):
        expected_sources = {
            "audit_task_query_pretty.hepta": (35234, "9ad6726e8c271e143f268ea0b539c312e849c462561dbf76024157ff93004aa6"),
            "audit_jsonl_line.hepta": (14384, "aaa6a7d24c76f16503e4939f8d8a1db733a260b28cf57431e5e9f2ebf8bc6121"),
            "audit_jsonl_line_measure.hepta": (2423, "1bef9562cb5043d137c040d104fe8801bd59629229aee179182c9716d0279543"),
        }
        for name, (count, digest) in expected_sources.items():
            self.assertEqual(identity((HIA / name).read_bytes()),
                             {"bytes": count, "sha256": digest})
        def entry(raw):
            matches = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", raw)
            self.assertEqual(len(matches), 1)
            return matches[0]
        for suffix in ("", "_measure"):
            prior = entry((HIA / ("audit_jsonl_line" + suffix + ".hepta")).read_bytes())
            current = entry(SOURCES["row" + suffix].read_bytes())
            self.assertEqual(current, prior.replace(b'"wj_json_row"', b'"wqf_query_row"'))
        emitter = entry(SOURCES["layout"].read_bytes())
        measure = entry(SOURCES["layout_measure"].read_bytes())
        self.assertEqual(measure, emitter.replace(b'{"value":true}', b'{"value":false}'))
        current_audit = AUDIT.read_bytes()
        _, original_query = original_types(current_audit)
        mutations = (
            (b"let settlement_status = record.status.clone();",
             b"let settlement_status = record.request_id.clone();"),
            (b"proof_type: None,", b'proof_type: Some("changed".into()),'),
            (b"timestamp_unix_ms: None,", b"timestamp_unix_ms: Some(0),"),
            (b'    #[serde(skip_serializing_if = "Option::is_none")]\n', b""),
            (b"    #[serde(flatten)]\n", b""),
        )
        for before, after in mutations:
            self.assertEqual(original_query.count(before), 1)
            with self.assertRaisesRegex(AssertionError, "Actual ordinary query types or From changed"):
                original_types(current_audit.replace(original_query, original_query.replace(before, after, 1), 1))
        with tempfile.TemporaryDirectory(prefix="query-original-refusal-") as name:
            root = Path(name)
            changed = root / "audit.rs"
            changed.write_bytes(current_audit.replace(original_query, original_query.replace(*mutations[0], 1), 1))
            destination = root / "must-not-exist"
            with patch.dict(globals(), {"AUDIT": changed}), patch.object(subprocess, "run") as compiler:
                with self.assertRaisesRegex(AssertionError, "Actual ordinary query types or From changed"):
                    build_query_oracle(destination)
                compiler.assert_not_called()
                self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
