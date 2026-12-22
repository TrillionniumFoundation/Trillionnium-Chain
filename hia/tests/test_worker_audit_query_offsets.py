"""Full-domain native offset selection paired with the actual borrowed Rust helpers."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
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
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
HIA = ROOT / "hia/src/worker_agent/audit_query_offsets.hepta"
INVALID, CAPACITY, MAX = 0xffffffff, 0xfffffffe, (1 << 64) - 1
FILL, SCRATCH = b"\xa5", b"\x19\x7e\xa3\x00\xff"
EVIDENCE_ROOT = None
ORACLE_REUSE_DIRECTORY = None
ORIGINALS = {
    "is_invisible_filler": (1205, "1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c"),
    "normalized_optional_field": (184, "c59e5a45832adb590e0455eb5ad2e93fbfe32db927fa7fc7b2b2879033c11070"),
    "trim_boundary_audit_fillers": (163, "9aee024c4e24f5f1df7fdb8b55e70aabb6b24fa4228f9e5af037e82e4cdda32c"),
    "normalized_provenance_label": (436, "e7e038b694df17f7cb74d469549356d816e4fc4b6d790b2f7071a3d8afbc14be"),
    "normalize_provenance_fingerprint_lookup": (1472, "e6a0e61a6f38c7c12fd8ad48a4cd475c45d1cea2f0601be8d1cefe236334f049"),
    "query_audit_export_by_task_id": (370, "34d3daf2ffc2dd71f789daf034123a0440f4e40d11281e83864327f718f6cd42"),
    "query_audit_export_by_provenance_fingerprint": (539, "09ab304007cc0b85afc6609758eec43fa7a5c7c5323a2f274634f91948592f46"),
}
TYPE_IDENTITIES = {
    "EnterpriseAuditExportRecord": (1094, "ce6f7afdc8ae277af66fa2afe9233dfb93b9db59e89051e97aa1f15a54a518e1"),
    "AuditExportIndex": (659, "63e1b95c5dc3d6dfcb51541f214616c4388da954a9c21d114eef018769e4c954"),
}


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def original_sources(audit=None, main=None):
    audit = AUDIT.read_bytes() if audit is None else audit
    main = MAIN.read_bytes() if main is None else main
    found = {}
    for name, (count, digest) in TYPE_IDENTITIES.items():
        pattern = (rb"(?ms)^#\[derive\([^\n]*\)\]\npub\(crate\) struct "
                   + name.encode() + rb" \{\n.*?^\}\n")
        matches = re.findall(pattern, audit)
        if len(matches) != 1 or identity(matches[0]) != {"bytes": count, "sha256": digest}:
            raise AssertionError("Actual original query type changed: " + name)
        found[name] = matches[0]
    for name, (count, digest) in ORIGINALS.items():
        if name.startswith("query_audit_export_") or name == "normalize_provenance_fingerprint_lookup":
            pattern = (rb"(?ms)^(?:pub\(crate\) fn " + name.encode()
                       + rb"|fn " + name.encode() + rb"_original)(?:<'a>)?\([^\n]*\n.*?^\}\n")
            matches = re.findall(pattern, audit)
            exact = []
            for block in matches:
                old = b"fn " + name.encode() + b"_original"
                if block.startswith(old):
                    if b"#[cfg(any(not(worker_decisions_hia), test))]\n" + block not in audit:
                        raise AssertionError("Retained original query helper cfg changed: " + name)
                    block = block.replace(old, b"pub(crate) fn " + name.encode(), 1)
                if identity(block) == {"bytes": count, "sha256": digest}:
                    exact.append(block)
            if len(exact) != 1:
                raise AssertionError("Exactly one byte-exact original query helper is required: " + name)
            found[name] = exact[0]
        else:
            pattern = rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode() + rb"\([^\n]*\n.*?^\}\n"
            matches = re.findall(pattern, main)
            if len(matches) != 1 or identity(matches[0]) != {"bytes": count, "sha256": digest}:
                raise AssertionError("Actual ordinary text helper changed: " + name)
            found[name] = matches[0]
    return found


RUNNER = r'''
use std::io::{self, BufRead, Write};

#[derive(Deserialize)]
struct OracleRequest {
    rows: usize,
    claimed: usize,
    version: u8,
    task: u64,
    kind: u8,
    key: String,
    first_normalize: bool,
    entries: Vec<(String, Vec<usize>)>,
}

fn record(at: usize) -> EnterpriseAuditExportRecord {
    EnterpriseAuditExportRecord {
        request_id: at.to_string(),
        task_id: (at as u64).wrapping_add(1),
        status: "arbitrary generic record".to_owned(),
        provider_request_id: None,
        provenance_schema_version: None,
        provenance_fingerprint: None,
        provider: None,
        model: None,
        adapter: None,
        agent_protocol: None,
        compliance_profile: None,
        reputation_label: None,
        reputation_delta: None,
        reputation_tier: None,
        reputation_weight_bps: None,
        reputation_score_bps: None,
        reputation_rank_ordinal: None,
        reputation_gap_bps_from_best: None,
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(usize::BITS, 64);
    let mut sink = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let request: OracleRequest = serde_json::from_str(&line?)?;
        let exports: Vec<_> = (0..request.rows).map(record).collect();
        let entries: BTreeMap<_, _> = request.entries.into_iter().collect();
        let mut index = AuditExportIndex {
            version: request.version,
            total_records: request.claimed,
            by_task_id: BTreeMap::new(),
            by_status: BTreeMap::new(),
            by_status_phase: BTreeMap::new(),
            by_provider: BTreeMap::new(),
            by_model: BTreeMap::new(),
            by_agent_protocol: BTreeMap::new(),
            by_compliance_profile: BTreeMap::new(),
            by_provenance_fingerprint: BTreeMap::new(),
        };
        // These unrelated fields must remain irrelevant to the generic helpers.
        index.by_status.insert("\0unused\n".to_owned(), vec![usize::MAX]);
        if request.kind == 0 {
            index.by_task_id = entries;
        } else {
            assert_eq!(request.kind, 1);
            index.by_provenance_fingerprint = entries;
        }
        let first_key = if request.first_normalize {
            Some(normalize_provenance_fingerprint_lookup(&request.key)
                 .expect("the fixture requires an admitted first-stage key"))
        } else {
            None
        };
        let argument = first_key.as_deref().unwrap_or(&request.key);
        let effective_key = if request.kind == 0 {
            Some(request.task.to_string())
        } else {
            normalize_provenance_fingerprint_lookup(argument)
        };
        let selected_offsets = effective_key.as_ref()
            .and_then(|key| if request.kind == 0 {
                index.by_task_id.get(key)
            } else {
                index.by_provenance_fingerprint.get(key)
            }).cloned().unwrap_or_default();
        let rows = if request.kind == 0 {
            query_audit_export_by_task_id(&exports, &index, request.task)
        } else {
            query_audit_export_by_provenance_fingerprint(&exports, &index, argument)
        };
        let expected: Vec<usize> = rows.into_iter().map(|row| {
            let ordinal: usize = row.request_id.parse().unwrap();
            assert!(std::ptr::eq(row, &exports[ordinal]));
            ordinal
        }).collect();
        serde_json::to_writer(&mut sink, &serde_json::json!({
            "selected_offsets": selected_offsets,
            "expected": expected,
            "first_key": first_key,
            "effective_key": effective_key,
            "borrowed_identity_checked": true
        }))?;
        sink.write_all(b"\n")?;
    }
    Ok(())
}
'''


def build_oracle(directory, reuse=None):
    parts = original_sources()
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
        if prior["rust_declaration_sha256"] != TYPE_IDENTITIES["EnterpriseAuditExportRecord"][1]:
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
    source = b"use std::collections::BTreeMap;\nuse serde::{Deserialize, Serialize};\n" + b"\n".join(parts.values()) + RUNNER.encode()
    source_path = directory / "offsets_oracle.rs"
    source_path.write_bytes(source)
    binary = directory / "offsets-oracle"
    command = [rustc, "--edition=2021", "--crate-name", "trnm_worker_query_offsets_original_oracle",
               "-C", "opt-level=1", "-C", "debuginfo=0", "-L", "dependency=" + str(deps),
               "--extern", "serde=" + str(selected["serde"]),
               "--extern", "serde_json=" + str(selected["serde_json"]),
               str(source_path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=180)
    (directory / "compile.command.json").write_text(json.dumps(command, indent=2) + "\n")
    (directory / "compile.stdout.raw").write_bytes(result.stdout)
    (directory / "compile.stderr.raw").write_bytes(result.stderr)
    (directory / "compile.result.json").write_text(json.dumps({
        "argv": command, "returncode": result.returncode,
        "stdout": identity(result.stdout), "stderr": identity(result.stderr)},
        indent=2, sort_keys=True) + "\n")
    if result.returncode:
        raise AssertionError("Original borrowed query oracle compilation failed: " + result.stderr.decode(errors="replace"))
    after = {str(path): identity(path.read_bytes()) for path in sorted(deps.iterdir())
             if path.is_file() and path.suffix in {".rlib", ".so"}}
    if inputs != after:
        raise AssertionError("Original oracle dependency objects changed")
    proof = {"originals": {name: identity(raw) for name, raw in parts.items()},
             "source": identity(source), "binary": identity(binary.read_bytes()),
             "rustc": version, "dependency_objects": inputs, "dependency_graph": prior,
             "reused_original_dependency_directory": None if reuse is None else str(dependency_root),
             "command": command, "returncode": result.returncode,
             "stdout": identity(result.stdout), "stderr": identity(result.stderr)}
    (directory / "proof.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return binary, proof


def ask_oracle(binary, cases, evidence=None):
    request = b"".join((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                       for row in cases)
    if evidence is not None:
        evidence.mkdir(parents=True, exist_ok=False)
        (evidence / "request.jsonl").write_bytes(request)
    result = subprocess.run([str(binary)], input=request, capture_output=True, timeout=120)
    if evidence is not None:
        (evidence / "stdout.raw").write_bytes(result.stdout)
        (evidence / "stderr.raw").write_bytes(result.stderr)
        (evidence / "process.json").write_text(json.dumps({
            "argv": [str(binary)], "returncode": result.returncode,
            "request": identity(request), "stdout": identity(result.stdout),
            "stderr": identity(result.stderr), "cases": len(cases)},
            indent=2, sort_keys=True) + "\n")
    if result.returncode or result.stderr:
        raise AssertionError("Actual original borrowed query failed: " + repr(result.stderr))
    answers = [json.loads(row) for row in result.stdout.splitlines()]
    if len(answers) != len(cases) or not all(row["borrowed_identity_checked"] for row in answers):
        raise AssertionError("Actual original borrowed query roster differs")
    return answers


def frame(records, offsets):
    return struct.pack("<4sIQQ", b"WQO1", 0, records, len(offsets)) + b"".join(
        struct.pack("<Q", value) for value in offsets)


def result_bytes(offsets):
    return struct.pack("<Q", len(offsets)) + b"".join(struct.pack("<Q", value) for value in offsets)


def case(rows, offsets, *, kind=0, task=42, key="ABC", entries=None, first_normalize=False,
         claimed=MAX, version=255):
    if entries is None:
        entries = [(str(task) if kind == 0 else "abc", offsets)]
    return {"rows": rows, "claimed": claimed, "version": version, "task": task,
            "kind": kind, "key": key, "first_normalize": first_normalize, "entries": entries}


def semantic_cases():
    found = []
    for rows in (0, 1, 2, 3, 64, 65, 129):
        choices = ([], [0], [MAX], [rows], [0, rows, MAX, 0],
                   [max(rows - 1, 0), 0, max(rows - 1, 0), rows, MAX, 1],
                   list(reversed(range(rows + 3))))
        for offsets in choices:
            for kind in (0, 1):
                found.append(case(rows, offsets, kind=kind))
        for task in (0, 2, 10, MAX):
            found.append(case(rows, [rows, 0, MAX, 0], task=task))
        found.append(case(rows, [], entries=[]))
        found.append(case(rows, [], entries=[("042", [0]), ("arbitrary", [0])]))
        found.append(case(rows, [], kind=1, entries=[]))
    # The key match does not require the referenced record's task_id/labels to agree.
    found.extend([
        case(4, [], task=MAX, entries=[(str(MAX), [3, 0, 3, MAX, 1])], claimed=0, version=0),
        case(4, [], entries=[("42", [0]), ("42", [3, 3, 1, 4])]),
        case(4, [], kind=1, key=" *** ", entries=[("***", [3, 0, 3, 4, MAX])]),
        case(4, [], kind=1, key="invalid", entries=[("invalid", [3, 0, 3])]),
        case(4, [], kind=1, key="非ASCII", entries=[("非ASCII", [3, 0])]),
        case(4, [], kind=1, key="A\0B", entries=[("A\0B", [3, 0])]),
    ])
    for depth in (17, 32, 33, 63):
        first = "'" * (depth - 16) + "abc" + "'" * (depth - 16)
        second_depth = max(0, depth - 32)
        second = "'" * second_depth + "abc" + "'" * second_depth
        found.append(case(4, [], kind=1, key="'" * depth + "ABC" + "'" * depth,
                          first_normalize=True,
                          entries=[(first, [0, 3, MAX]), (second, [2, 2, 4, 1, MAX])]))
    found.append(case(4, [], kind=1, key="'" * 34, first_normalize=True,
                      entries=[("''", [0, 3, 0])]))
    rng = random.Random(0x574f5131)
    for ordinal in range(256):
        rows = rng.randrange(0, 90)
        offsets = [rng.choice([0, rows, MAX, max(0, rows - 1),
                               rng.randrange(0, rows + 5)]) for _ in range(rng.randrange(0, 48))]
        kind = ordinal % 2
        found.append(case(rows, offsets, kind=kind,
                          claimed=rng.choice([0, rows, MAX]), version=rng.choice([0, 1, 2, 255])))
    return found


def malformed_frames():
    valid = frame(3, [2, 3, 0, MAX])
    found = [valid[:n] for n in range(24)]
    found += [b"NOPE" + valid[4:], valid[:-1], valid + b"\0", valid + b"\0" * 8]
    for at in range(4, 8):
        changed = bytearray(valid); changed[at] = 1; found.append(bytes(changed))
    for count in (0, 1, 3, 5, 1 << 32, 1 << 61, (1 << 61) + 4, MAX):
        found.append(valid[:16] + struct.pack("<Q", count) + valid[24:])
    for extra in range(1, 8):
        found.append(frame(MAX, []) + b"\0" * extra)
    return found


class WorkerAuditQueryOffsets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if EVIDENCE_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="worker-audit-query-offsets-")
            cls.addClassCleanup(temporary.cleanup)
            root = Path(temporary.name)
            cls.evidence = None
        else:
            root = Path(EVIDENCE_ROOT)
            cls.evidence = root
        cls.oracle, cls.oracle_proof = build_oracle(root / "oracle", reuse=ORACLE_REUSE_DIRECTORY)
        cls.cases = semantic_cases()
        evidence = None if cls.evidence is None else cls.evidence / "semantic-oracle"
        cls.answers = ask_oracle(cls.oracle, cls.cases, evidence)
        cls.modules, cls.native_calls, cls.process_serial = {}, {}, 0
        for backend in ("selfhost", "direct"):
            native = NativeModule(HIA, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            cls.native_calls[backend] = 0
            if cls.evidence is not None:
                (cls.evidence / (backend + ".so")).write_bytes(native.library.read_bytes())
                (cls.evidence / (backend + ".receipt.json")).write_text(
                    json.dumps(native.receipt, indent=2, sort_keys=True) + "\n")
                (cls.evidence / (backend + ".core.json")).write_text(
                    json.dumps(native.document, sort_keys=True) + "\n")
        print("query offsets original oracle " + json.dumps({
            "functions": cls.oracle_proof["originals"], "binary": cls.oracle_proof["binary"],
            "rustc": cls.oracle_proof["rustc"], "semantic_cases": len(cls.cases)},
            sort_keys=True), flush=True)

    @classmethod
    def tearDownClass(cls):
        if cls.evidence is not None:
            (cls.evidence / "native-call-counts.json").write_text(
                json.dumps(cls.native_calls, indent=2, sort_keys=True) + "\n")
        print("query offsets native calls " + json.dumps(cls.native_calls, sort_keys=True), flush=True)

    def calls(self, backend, plans, batch_size=32):
        native = self.modules[backend]
        returned = []
        for start in range(0, len(plans), batch_size):
            batch = plans[start:start + batch_size]
            actual_run = subprocess.run
            evidence = None
            if self.evidence is not None:
                evidence = self.evidence / "native-processes" / (
                    f"{type(self).process_serial:05d}-{backend}")
                type(self).process_serial += 1
                evidence.mkdir(parents=True, exist_ok=False)

            def record_run(command, **kwargs):
                request = kwargs["input"]
                request = request.encode() if isinstance(request, str) else request
                if evidence is not None:
                    (evidence / "request.raw").write_bytes(request)
                    (evidence / "argv.json").write_text(json.dumps(command) + "\n")
                try:
                    result = actual_run(command, **kwargs)
                except subprocess.TimeoutExpired as error:
                    if evidence is not None:
                        for name, stream in (("stdout", error.stdout), ("stderr", error.stderr)):
                            data = b"" if stream is None else stream.encode() if isinstance(stream, str) else stream
                            (evidence / (name + ".partial.raw")).write_bytes(data)
                        (evidence / "observation.json").write_text(json.dumps({
                            "timed_out": True, "returncode": None, "timeout": error.timeout,
                            "exception": str(error), "request": identity(request),
                            "partial_streams_only": True}, indent=2, sort_keys=True) + "\n")
                    raise

                if evidence is not None:
                    stdout = result.stdout.encode() if isinstance(result.stdout, str) else result.stdout
                    stderr = result.stderr.encode() if isinstance(result.stderr, str) else result.stderr
                    (evidence / "stdout.raw").write_bytes(stdout)
                    (evidence / "stderr.raw").write_bytes(stderr)
                    (evidence / "observation.json").write_text(json.dumps({
                        "timed_out": False, "returncode": result.returncode,
                        "request": identity(request), "stdout": identity(stdout),
                        "stderr": identity(stderr), "artifact_sha256": native.artifact_sha256},
                        indent=2, sort_keys=True) + "\n")
                return result

            with patch("hia.tests.native_support.subprocess.run", new=record_run):
                actual = native.call_many(
                    [("f0", (raw, initial, scratch)) for raw, initial, scratch, _, _ in batch],
                    timeout=60)
            returned.extend(actual)
            self.native_calls[backend] += len(batch)
            self.assertEqual(len(actual), len(batch))
            for observed, (raw, initial, scratch, status, expected) in zip(actual, batch, strict=True):
                observed.require_returned()
                self.assertEqual((observed.value, tuple(observed.arguments)),
                                 (status, (raw, expected, scratch)),
                                 (backend, raw[:120], len(raw), len(initial)))

        return returned

    @staticmethod
    def plan(raw, offsets, capacity=None, scratch=SCRATCH):
        payload = result_bytes(offsets)
        if capacity is None:
            capacity = len(payload) + 13
        initial = FILL * capacity
        if capacity < len(payload):
            return raw, initial, scratch, CAPACITY, initial
        return raw, initial, scratch, 0, payload + initial[len(payload):]

    def test_complete_original_borrowed_helpers_on_both_backends(self):
        self.assertEqual(len(self.cases), 414)
        self.assertEqual(set(row["kind"] for row in self.cases), {0, 1})
        for backend in self.modules:
            plans = []
            for row, answer in zip(self.cases, self.answers, strict=True):
                raw = frame(row["rows"], answer["selected_offsets"])
                needed = len(result_bytes(answer["expected"]))
                plans.extend((self.plan(raw, answer["expected"]),
                              self.plan(raw, answer["expected"], needed),
                              self.plan(raw, answer["expected"], needed - 1)))
            self.calls(backend, plans)

    def test_full_u64_values_order_duplicates_and_zero_kept_results(self):
        values = [MAX, 0, (1 << 63), (1 << 32), (1 << 32) - 1,
                  MAX - 1, 0, 1, (1 << 63) - 1, MAX]
        arithmetic_cases = []
        for records in (0, 1, 2, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
                        (1 << 63) - 1, 1 << 63, (1 << 63) + 1, MAX - 1, MAX):
            # This is actual native u64 arithmetic, not an allocation of such a slice.
            expected = [value for value in values if value < records]
            arithmetic_cases.append((records, expected))
        if self.evidence is not None:
            (self.evidence / "full-u64-arithmetic-cases.json").write_text(json.dumps({
                "actual_native_calls": True, "allocated_export_slice": False,
                "values": values, "cases": arithmetic_cases}, indent=2, sort_keys=True) + "\n")
        for backend in self.modules:
            plans = []
            for records, expected in arithmetic_cases:
                raw = frame(records, values)
                plans.extend((self.plan(raw, expected, scratch=b""),
                              self.plan(raw, expected, len(result_bytes(expected)),
                                        scratch=b"\x00\xff" * 17)))
            for records in (0, MAX):
                empty = frame(records, [])
                for capacity in range(8):
                    plans.append(self.plan(empty, [], capacity, scratch=b""))
                plans.append(self.plan(empty, [], 8, scratch=b"\xff" * 31))
            self.calls(backend, plans)

    def test_complete_frame_precedes_capacity_and_refusals_are_atomic(self):
        corrupt = malformed_frames()
        for backend in self.modules:
            plans = []
            for raw in corrupt:
                for capacity in (0, 7, 64):
                    for scratch in (b"", b"\x91" * 37):
                        initial = FILL * capacity
                        plans.append((raw, initial, scratch, INVALID, initial))
            self.calls(backend, plans)

    def test_100001_offsets_full_borrow_identity_and_original_source_guards(self):
        count = 100_001
        mixed = ([count - 1, 0, count, MAX, count - 2, count - 1] * (count // 6 + 1))[:count]
        duplicates = [count - 1 if at % 2 else count - at - 1 for at in range(count)]
        excluded = ([count, MAX] * (count // 2 + 1))[:count]
        cases = [case(count, mixed, claimed=0, version=0),
                 case(count, duplicates, kind=1, claimed=1, version=255),
                 case(count, excluded, task=MAX, claimed=MAX, version=2)]
        evidence = None if self.evidence is None else self.evidence / "large-original-oracle"
        answers = ask_oracle(self.oracle, cases, evidence)
        self.assertEqual(len(answers[1]["expected"]), count)
        self.assertEqual(answers[2]["expected"], [])
        for backend in self.modules:
            for row, answer in zip(cases, answers, strict=True):
                raw = frame(row["rows"], answer["selected_offsets"])
                self.assertEqual(len(raw), 800032)
                self.assertGreater(len(raw), 65536)
                payload = result_bytes(answer["expected"])
                self.calls(backend, [
                    self.plan(raw, answer["expected"]),
                    self.plan(raw, answer["expected"], len(payload)),
                    self.plan(raw, answer["expected"], len(payload) - 1)], batch_size=1)
        audit, main = AUDIT.read_bytes(), MAIN.read_bytes()
        self.assertEqual(len(original_sources(audit, main)), 9)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, (before, after) in enumerate((
                    (b"exports.get(*idx)", b"exports.get(0)"),
                    (b"for _ in 0..16", b"for _ in 0..15"),
                    (b"pub(crate) total_records: usize,", b"pub(crate) total_records: u32,"))):
                self.assertIn(before, audit)
                path = root / ("changed-" + str(index) + ".rs")
                path.write_bytes(audit.replace(before, after, 1))
                with patch(__name__ + ".AUDIT", path), patch.object(subprocess, "run") as compiler:
                    with self.assertRaisesRegex(AssertionError, "original|Original|byte-exact"):
                        build_oracle(root / ("rejected-" + str(index)), reuse=ORACLE_REUSE_DIRECTORY)
                    compiler.assert_not_called()
            source = original_sources(audit, main)["normalized_optional_field"]
            changed = source.replace(b".map(str::trim)", b".map(str::trim_start)", 1)
            self.assertNotEqual(changed, source)
            with self.assertRaisesRegex(AssertionError, "ordinary text helper"):
                original_sources(audit, main.replace(source, changed, 1))
        self.assertEqual(AUDIT.read_bytes(), audit)
        self.assertEqual(MAIN.read_bytes(), main)


if __name__ == "__main__":
    unittest.main()
