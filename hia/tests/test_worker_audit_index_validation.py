"""Complete generic index validation against the byte-exact ordinary Rust validator."""
from hashlib import sha256
import collections
import json
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "trillionnium/crates/trnm-worker-agent/src/audit.rs"
LOCK = ROOT / "trillionnium/Cargo.lock"
HIA = ROOT / "hia/src/worker_agent/audit_index_validation.hepta"
PACKAGE = "trnm-worker-audit-index-validation-original-oracle"
LABELS = ("by_task_id", "by_status", "by_status_phase", "by_provider",
          "by_model", "by_agent_protocol", "by_compliance_profile",
          "by_provenance_fingerprint")
INVALID, CAPACITY = 0xffffffff, 0xfffffffe
MAX = (1 << 64) - 1
FILL, SCRATCH = b"\xa5", b"\x19\x7e\xa3\x00\xff"
EVIDENCE_ROOT = None
ORACLE_REUSE = None
TYPE_IDENTITY = {"bytes": 659, "sha256": "63e1b95c5dc3d6dfcb51541f214616c4388da954a9c21d114eef018769e4c954"}
VALIDATOR_IDENTITY = {"bytes": 1442, "sha256": "87f4c67ba745d9a13509ecd42982da1a43aaf05c65a07af878f5e6aefb54a8c3"}
RUNNER = r'''
use std::io::{self, BufRead, Write};

#[derive(Deserialize)]
struct OracleRequest {
    index: AuditExportIndex,
    exports_len: usize,
}

fn main() -> Result<()> {
    let mut sink = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let request: OracleRequest = serde_json::from_str(&line?)?;
        match validate_audit_export_index(&request.index, request.exports_len) {
            Ok(()) => {
                sink.write_all(&[0])?;
                sink.write_all(&0_u64.to_le_bytes())?;
            }
            Err(error) => {
                let text = error.to_string();
                sink.write_all(&[1])?;
                sink.write_all(&(text.len() as u64).to_le_bytes())?;
                sink.write_all(text.as_bytes())?;
            }
        }
    }
    Ok(())
}
'''


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def original_sources(raw=None):
    raw = AUDIT.read_bytes() if raw is None else raw
    types = re.findall(
        rb"(?ms)^#\[derive\(Debug, Clone, Serialize, Deserialize, PartialEq, Eq\)\]\n"
        rb"pub\(crate\) struct AuditExportIndex \{\n.*?^\}\n", raw)
    if len(types) != 1 or identity(types[0]) != TYPE_IDENTITY:
        raise AssertionError("Actual ordinary AuditExportIndex declaration changed")
    declarations = re.findall(
        rb"(?ms)^(?:pub\(crate\) fn validate_audit_export_index|"
        rb"fn validate_audit_export_index_original)\(\n.*?^\}\n", raw)
    originals = []
    for declaration in declarations:
        if declaration.startswith(b"fn validate_audit_export_index_original("):
            if (b"#[cfg(any(not(worker_decisions_hia), test))]\n"
                    + declaration) not in raw:
                raise AssertionError("Retained original validator cfg changed")
            declaration = declaration.replace(
                b"fn validate_audit_export_index_original(",
                b"pub(crate) fn validate_audit_export_index(", 1)
        if identity(declaration) == VALIDATOR_IDENTITY:
            originals.append(declaration)
    if len(originals) != 1:
        raise AssertionError("Exactly one byte-exact ordinary validator is required")
    return types[0], originals[0]


def dependency_rows():
    workspace = tomllib.loads(LOCK.read_text())
    if workspace["version"] != 4:
        raise AssertionError("Unreviewed Cargo.lock format")
    names = collections.defaultdict(list)
    for row in workspace["package"]:
        names[row["name"]].append(row)
    selected = {}

    def visit(edge):
        name, *version = edge.split()
        matches = [row for row in names[name] if not version or row["version"] == version[0]]
        if len(matches) != 1 or len(version) > 1:
            raise AssertionError("Ambiguous original oracle dependency: " + edge)
        row, = matches
        if name in selected:
            if selected[name] != row:
                raise AssertionError("Multiple original dependency versions: " + name)
            return
        if (row.get("source") != "registry+https://github.com/rust-lang/crates.io-index"
                or re.fullmatch("[0-9a-f]{64}", row.get("checksum", "")) is None):
            raise AssertionError("Original dependency is not registry locked: " + name)
        selected[name] = row
        for dependency in row.get("dependencies", []):
            visit(dependency)

    for name in ("anyhow", "serde", "serde_json"):
        visit(name)
    return selected


def checked_tool(command, name):
    result = subprocess.run([command, "--version"], capture_output=True, timeout=15)
    if result.returncode or result.stderr:
        raise AssertionError("Cannot verify pinned " + name)
    observed = result.stdout.decode().strip()
    if observed.split()[:2] != [name, "1.95.0"]:
        raise AssertionError("Pinned " + name + " 1.95.0 required")
    return observed


def build_oracle(directory, reuse=None):
    index_type, validator = original_sources()
    dependencies = dependency_rows()
    directory.mkdir(exist_ok=False)
    source = (b"use std::collections::BTreeMap;\nuse anyhow::Result;\n"
              b"use serde::{Deserialize, Serialize};\n"
              + index_type + b"\n" + validator + RUNNER.encode())
    (directory / "original-index-type.rs").write_bytes(index_type)
    (directory / "original-validator.rs").write_bytes(validator)
    source_path = directory / "oracle.rs"
    source_path.write_bytes(source)
    rustc = os.environ.get("RUSTC", "rustc")
    tools = {"rustc": checked_tool(rustc, "rustc")}
    library_inputs, prior = {}, None
    if reuse is not None:
        serde_root = Path(reuse["serde_directory"])
        prior = json.loads((serde_root / "proof.json").read_text())
        wanted = sorted((name, row["version"]) for name, row in dependencies.items()
                        if name != "anyhow")
        if (prior["cargo_lock_sha256"] != sha256(LOCK.read_bytes()).hexdigest()
                or prior["projected_lock_sha256"] != sha256((serde_root / "Cargo.lock").read_bytes()).hexdigest()
                or prior["actual_locked_packages"] != [list(row) for row in wanted]):
            raise AssertionError("Reused original Serde dependency graph differs")
        deps = serde_root / "target/debug/deps"
        library_inputs = {str(path): identity(path.read_bytes()) for path in sorted(deps.iterdir())
                          if path.is_file() and path.suffix in {".rlib", ".so"}}
        selected = {}
        for name in ("serde", "serde_json"):
            matches = list(deps.glob("lib" + name + "-*.rlib"))
            if len(matches) != 1:
                raise AssertionError("Ambiguous reused original dependency: " + name)
            selected[name] = matches[0]
        selected["anyhow"] = Path(reuse["anyhow_path"])
        actual = identity(selected["anyhow"].read_bytes())
        if actual != reuse["anyhow_identity"] or dependencies["anyhow"]["version"] != reuse["anyhow_version"]:
            raise AssertionError("Reused actual anyhow library or version differs")
        library_inputs[str(selected["anyhow"])] = actual
        binary = directory / "original-oracle"
        command = [rustc, "--edition=2021", "--crate-name",
                   "trnm_worker_index_validation_original_oracle", "-C", "opt-level=1",
                   "-C", "debuginfo=0", "-L", "dependency=" + str(deps),
                   "-L", "dependency=" + str(selected["anyhow"].parent)]
        for name, path in selected.items():
            command += ["--extern", name + "=" + str(path)]
        command += [str(source_path), "-o", str(binary)]
        environment = dict(os.environ)
        projected_lock = None
    else:
        cargo = os.environ.get("CARGO", "cargo")
        tools["cargo"] = checked_tool(cargo, "cargo")
        manifest = f'''[package]
name = "{PACKAGE}"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
anyhow = "={dependencies["anyhow"]["version"]}"
serde = {{ version = "={dependencies["serde"]["version"]}", features = ["derive"] }}
serde_json = "={dependencies["serde_json"]["version"]}"
'''
        (directory / "Cargo.toml").write_text(manifest)
        rows = {**dependencies, PACKAGE: {"name": PACKAGE, "version": "0.0.0",
                                         "dependencies": ["anyhow", "serde", "serde_json"]}}
        lock = ["version = 4", ""]
        for _, row in sorted(rows.items()):
            lock.append("[[package]]")
            lock.extend(key + " = " + json.dumps(row[key])
                        for key in ("name", "version", "source", "checksum") if key in row)
            if row.get("dependencies"):
                lock.append("dependencies = [")
                for edge in row["dependencies"]:
                    name = edge.split()[0]
                    if name not in dependencies:
                        raise AssertionError("Missing projected dependency: " + edge)
                    lock.append(" " + json.dumps(name) + ",")
                lock.append("]")
            lock.append("")
        projected_lock = "\n".join(lock).encode()
        (directory / "Cargo.lock").write_bytes(projected_lock)
        (directory / "src").mkdir()
        (directory / "src/main.rs").write_bytes(source)
        command = [cargo, "build", "--offline", "--locked", "--message-format=json",
                   "--manifest-path", str(directory / "Cargo.toml")]
        environment = dict(os.environ, RUSTC=rustc, CARGO_TARGET_DIR=str(directory / "target"),
                           CARGO_INCREMENTAL="0", CARGO_PROFILE_DEV_DEBUG="0", CARGO_BUILD_JOBS="1")
    result = subprocess.run(command, cwd=directory, env=environment, capture_output=True, timeout=180)
    (directory / "compile.command.json").write_text(json.dumps(command, indent=2) + "\n")
    (directory / "compile.stdout.raw").write_bytes(result.stdout)
    (directory / "compile.stderr.raw").write_bytes(result.stderr)
    if result.returncode:
        raise AssertionError("Actual original validator compilation failed: " + result.stderr.decode(errors="replace"))
    if reuse is None:
        built, observed = [], {}
        for line in result.stdout.splitlines():
            row = json.loads(line)
            if row.get("reason") != "compiler-artifact":
                continue
            if row.get("executable") and row["target"]["name"] == PACKAGE:
                built.append(Path(row["executable"]))
            for name, dependency in dependencies.items():
                if row.get("package_id", "").endswith("#" + name + "@" + dependency["version"]):
                    observed[name] = dependency["version"]
        if len(built) != 1 or observed != {name: row["version"] for name, row in dependencies.items()}:
            raise AssertionError("Build did not observe the complete original dependency closure")
        if (directory / "Cargo.lock").read_bytes() != projected_lock:
            raise AssertionError("Build modified projected original lock")
        binary, = built
        deps = directory / "target/debug/deps"
        library_inputs = {str(path): identity(path.read_bytes()) for path in sorted(deps.iterdir())
                          if path.is_file() and path.suffix in {".rlib", ".so"}}
    for name, expected in library_inputs.items():
        if identity(Path(name).read_bytes()) != expected:
            raise AssertionError("Actual original oracle library changed: " + name)
    proof = {"index_type": identity(index_type), "validator": identity(validator),
             "source": identity(source), "binary": identity(binary.read_bytes()),
             "cargo_lock": identity(LOCK.read_bytes()), "dependencies": dependencies,
             "tools": tools, "dependency_objects": library_inputs, "reused_dependency_graph": prior,
             "reuse": reuse, "command": command, "returncode": result.returncode,
             "stdout": identity(result.stdout), "stderr": identity(result.stderr),
             "projected_lock": None if projected_lock is None else identity(projected_lock)}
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
        (evidence / "process.json").write_text(json.dumps({
            "argv": [str(binary)], "returncode": result.returncode,
            "request": identity(request), "stdout": identity(result.stdout),
            "stderr": identity(result.stderr)}, indent=2, sort_keys=True) + "\n")
    if result.returncode or result.stderr:
        raise AssertionError("Original typed validator oracle refused its input")
    cursor, answers = 0, []
    for _ in cases:
        if cursor + 9 > len(result.stdout):
            raise AssertionError("Original validator oracle response is truncated")
        status = result.stdout[cursor]
        length = int.from_bytes(result.stdout[cursor + 1:cursor + 9], "little")
        cursor += 9
        if (status not in (0, 1) or cursor + length > len(result.stdout)
                or (status == 0) != (length == 0)):
            raise AssertionError("Original validator oracle response is malformed")
        text = result.stdout[cursor:cursor + length]
        text.decode("utf-8")
        answers.append(None if status == 0 else text)
        cursor += length
    if cursor != len(result.stdout):
        raise AssertionError("Original validator oracle returned extra bytes")
    return answers


def case(version=1, total=0, exports=None, maps=None):
    index = {"version": version, "total_records": total,
             **{label: {} for label in LABELS}}
    for label, mapping in (maps or {}).items():
        index[label] = {key: list(offsets) for key, offsets in mapping.items()}
    return {"index": index, "exports_len": total if exports is None else exports}


def raw_frame(version, total, exports, maps):
    result = bytearray(struct.pack("<4sB3xQQ", b"WIV1", version, total, exports))
    for entries in maps:
        result += struct.pack("<Q", len(entries))
        for key, offsets in entries:
            result += struct.pack("<QQ", len(key), len(offsets)) + key
            for value in offsets:
                result += struct.pack("<Q", value)
    return bytes(result)


def frame(value):
    index = value["index"]
    maps = [[(key.encode("utf-8"), offsets)
             for key, offsets in sorted(index[label].items(), key=lambda item: item[0].encode("utf-8"))]
            for label in LABELS]
    return raw_frame(index["version"], index["total_records"], value["exports_len"], maps)


def semantic_cases():
    full = (0, 1, 9, 10, (1 << 32) - 1, 1 << 32, 1 << 63, MAX)
    values = [case(), case(total=MAX), case(total=7)]
    values += [case(version=version, total=MAX, exports=3,
                    maps={LABELS[0]: {"": [MAX]}}) for version in range(256)]
    values += [case(total=left, exports=right) for left in full for right in full]
    keys = ("", "0", "1", "10", "2", "***", "漢😀", "e\u0301", "\x00",
            "\n", "x\x00\n\"\\|\r", "".join(chr(i) for i in range(256)))
    for label in LABELS:
        for key in keys:
            for total in (0, 1, 1 << 32, MAX):
                offsets = [0, MAX] if total == 0 else [0, total - 1, 0, MAX]
                values.append(case(total=total, maps={label: {key: offsets}}))
        values.append(case(total=3, maps={label: {"z": [9], "a": [7, 4, 9], "": []}}))
        values.append(case(total=3, maps={label: {"arbitrary": [2, 0, 2, 1], "empty": []}}))
        values.append(case(total=MAX, maps={label: {"no coverage required": [MAX - 1, 0, 0]}}))
    for first in range(8):
        maps = {label: {"later": [999]} for label in LABELS[first:]}
        maps[LABELS[first]] = {"z": [9], "a": [7, 4], "": []}
        values.append(case(total=3, maps=maps))
    rng = random.Random(0x57495631)
    for _ in range(64):
        total = rng.choice(full)
        maps = {}
        for label in LABELS:
            mapping = {}
            for _ in range(rng.randrange(4)):
                key = "".join(rng.choice("ab0|漢😀\x00\n") for _ in range(rng.randrange(8)))
                mapping[key] = [rng.choice(full) for _ in range(rng.randrange(4))]
            maps[label] = mapping
        values.append(case(total=total, maps=maps))
    return values


def malformed_frames():
    empty = frame(case())
    invalid = [empty[:n] for n in range(len(empty))]
    invalid += [b"BAD!" + empty[4:], empty + b"x"]
    for at in (5, 6, 7):
        for value in (1, 255):
            changed = bytearray(empty)
            changed[at] = value
            invalid.append(bytes(changed))
    for map_index in range(8):
        for count in (1, 1 << 32, 1 << 63, MAX):
            changed = bytearray(empty)
            struct.pack_into("<Q", changed, 24 + 8 * map_index, count)
            invalid.append(bytes(changed))
    base_maps = [[] for _ in LABELS]
    base_maps[-1] = [(b"x", [0])]
    late = raw_frame(1, 0, 0, base_maps)
    for at in (88, 96):
        for value in (1 << 32, 1 << 63, MAX):
            changed = bytearray(late)
            struct.pack_into("<Q", changed, at, value)
            invalid.append(bytes(changed))
    invalid += [late[:-n] for n in range(1, 10)]
    bad_utf8 = (b"\xff", b"\x80", b"\xc0\xa0", b"\xe0\x80\x80",
                b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x80", b"\xf0\x9f\x98",
                b"a" * 4097 + b"\xff")
    for key in bad_utf8:
        maps = [[] for _ in LABELS]
        maps[-1] = [(key, [])]
        invalid.append(raw_frame(1, 0, 0, maps))
    for entries in ([(b"b", []), (b"a", [])], [(b"a", []), (b"a", [])],
                    [(b"", []), (b"", [])], [(b"\xc3", []), (b"\xa9", [])]):
        maps = [[] for _ in LABELS]
        maps[-1] = entries
        invalid.append(raw_frame(1, 0, 0, maps))
    result = []
    for value in invalid:
        result.append(value)
        if len(value) > 4:
            result.append(value[:4] + b"\xff" + value[5:])
    return list(dict.fromkeys(result))


class WorkerAuditIndexValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if EVIDENCE_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="worker-audit-index-validation-")
            cls.addClassCleanup(temporary.cleanup)
            root = Path(temporary.name)
            cls.evidence = None
        else:
            root = Path(EVIDENCE_ROOT)
            cls.evidence = root
        cls.oracle, cls.oracle_proof = build_oracle(root / "oracle", ORACLE_REUSE)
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
        print("index original oracle " + json.dumps({
            "type": cls.oracle_proof["index_type"], "validator": cls.oracle_proof["validator"],
            "binary": cls.oracle_proof["binary"], "tools": cls.oracle_proof["tools"]},
            sort_keys=True), flush=True)

    @classmethod
    def tearDownClass(cls):
        if cls.evidence is not None:
            (cls.evidence / "native-call-counts.json").write_text(
                json.dumps(cls.native_calls, indent=2, sort_keys=True) + "\n")
        print("index native calls " + json.dumps(cls.native_calls, sort_keys=True), flush=True)

    def calls(self, backend, plans, batch_size=32):
        native = self.modules[backend]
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
            self.native_calls[backend] += len(batch)
            self.assertEqual(len(actual), len(batch))
            for observed, (raw, initial, scratch, status, expected) in zip(actual, batch, strict=True):
                observed.require_returned()
                self.assertEqual((observed.value, tuple(observed.arguments)),
                                 (status, (raw, expected, scratch)),
                                 (backend, raw[:120], len(raw), len(initial)))

    @staticmethod
    def plan(raw, answer, capacity=None, scratch=SCRATCH):
        payload = b"" if answer is None else struct.pack("<Q", len(answer)) + answer
        if capacity is None:
            capacity = len(payload) + 13
        initial = FILL * capacity
        if answer is None:
            return raw, initial, scratch, 0, initial
        if capacity < len(payload):
            return raw, initial, scratch, CAPACITY, initial
        return raw, initial, scratch, 1, payload + initial[len(payload):]

    def test_original_validator_semantics_full_u64_on_both_backends(self):
        self.assertEqual(self.answers[0], None)
        self.assertEqual(self.answers[1], None)
        self.assertEqual(self.answers[2], None)
        plans = [self.plan(frame(value), answer)
                 for value, answer in zip(self.cases, self.answers, strict=True)]
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans)

    def test_complete_frame_validation_precedes_every_semantic_error_and_capacity(self):
        malformed = malformed_frames()
        plans = [(raw, initial, scratch, INVALID, initial)
                 for raw in malformed for initial in (b"", FILL, FILL * 257)
                 for scratch in (b"", SCRATCH)]
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans)
        if self.evidence is not None:
            (self.evidence / "malformed-coverage.json").write_text(json.dumps({
                "frames": len(malformed), "output_capacities": [0, 1, 257],
                "scratch_spans": [0, len(SCRATCH)], "backends": 2,
                "complete_validation_precedes_semantic_and_capacity": True},
                indent=2, sort_keys=True) + "\n")


    def test_atomic_capacity_exact_display_and_unchanged_scratch(self):
        keys = ("", "\x00\n東京😀", "A" * 65536 + "\x00😀\n")
        values = [case(version=255), case(total=MAX, exports=0)]
        values += [case(total=MAX, maps={LABELS[-1]: {key: [MAX]}}) for key in keys]
        evidence = None if self.evidence is None else self.evidence / "capacity-oracle"
        answers = ask_oracle(self.oracle, values, evidence)
        self.assertEqual(answers[0], b"unsupported audit index version=255 (expected=1)")
        self.assertEqual(len(answers[0]), 48)
        self.assertEqual(len(answers[2]) + 8, 136)
        self.assertIn(b" key=" + keys[1].encode() + b" idx=", answers[3])
        plans = []
        for value, answer in zip(values, answers, strict=True):
            needed = 8 + len(answer)
            for capacity in (0, 1, 7, 8, needed - 1, needed, needed + 257):
                for scratch in (b"", SCRATCH * 97):
                    plans.append(self.plan(frame(value), answer, capacity, scratch))
        for value in (case(), case(total=MAX),
                      case(maps={label: {"": [], "\x00\n漢": []} for label in LABELS})):
            for capacity in (0, 1, 257):
                for scratch in (b"", SCRATCH * 97):
                    plans.append(self.plan(frame(value), None, capacity, scratch))
        for backend in ("selfhost", "direct"):
            self.calls(backend, plans, batch_size=4)

    def test_unrestricted_maps_offsets_and_original_oracle_source_guards(self):
        values = [
            case(maps={label: {str(i) + "\x00\n漢": [] for i in range(101)}
                       for label in LABELS}),
            case(total=1, maps={LABELS[0]: {"repeated": [0] * 100001}}),
            case(total=1, maps={LABELS[-1]: {"late": [0] * 100000 + [1]}}),
            case(total=3, maps={label: {"無順序": [2, 0, 2, 1], "***": []}
                               for label in LABELS}),
        ]
        evidence = None if self.evidence is None else self.evidence / "unrestricted-oracle"
        answers = ask_oracle(self.oracle, values, evidence)
        self.assertEqual(answers[:2], [None, None])
        self.assertIsNotNone(answers[2])
        self.assertIsNone(answers[3])
        for backend in ("selfhost", "direct"):
            self.calls(backend, [self.plan(frame(value), answer)
                                for value, answer in zip(values, answers, strict=True)],
                       batch_size=1)
        helpers = {
            "src/codec/json_primitives.hepta": (8258, "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f"),
            "src/worker_agent/audit_report.hepta": (26240, "04ff32f4e00ec61591ee428ddd030ba0828f42ac7c6372e162a9e116c5dbfdd1"),
        }
        for path, (count, digest) in helpers.items():
            self.assertEqual(identity((ROOT / "hia" / path).read_bytes()),
                             {"bytes": count, "sha256": digest})
        raw = AUDIT.read_bytes()
        index_type, validator = original_sources(raw)
        retained = validator if validator in raw else validator.replace(
            b"pub(crate) fn validate_audit_export_index(",
            b"fn validate_audit_export_index_original(", 1)
        self.assertEqual(raw.count(retained), 1)
        mutations = (
            (b"if index.version != 1 {", b"if index.version != 2 {"),
            (b"if index.total_records != exports_len {", b"if index.total_records < exports_len {"),
            (b"if *idx >= index.total_records {", b"if *idx > index.total_records {"),
            (b'("by_task_id", &index.by_task_id),', b'("by_task_id", &index.by_status),'),
            (b' key={} idx={}', b' key={:?} idx={}'),
        )
        for before, after in mutations:
            self.assertEqual(retained.count(before), 1)
            changed = raw.replace(retained, retained.replace(before, after, 1), 1)
            with self.assertRaisesRegex(AssertionError, "byte-exact ordinary validator"):
                original_sources(changed)
        with self.assertRaisesRegex(AssertionError, "AuditExportIndex declaration changed"):
            original_sources(raw.replace(index_type, index_type.replace(
                b"total_records: usize", b"total_records: u64", 1), 1))
        with tempfile.TemporaryDirectory(prefix="index-original-refusal-") as name:
            root = Path(name)
            modified = root / "audit.rs"
            modified.write_bytes(raw.replace(retained, retained.replace(*mutations[0], 1), 1))
            destination = root / "must-not-exist"
            with patch.dict(globals(), {"AUDIT": modified}), patch.object(subprocess, "run") as compiler:
                with self.assertRaisesRegex(AssertionError, "byte-exact ordinary validator"):
                    build_oracle(destination)
                compiler.assert_not_called()
                self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
