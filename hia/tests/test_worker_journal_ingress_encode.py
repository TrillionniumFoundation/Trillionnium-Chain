"""Complete typed ingress JSONL encoding against the unchanged Rust encoder.

The observer receives typed wire values and runs the exact extracted Rust
MessageIngressRecord, LlmProvenanceRecord, and encode declarations. HIA owns
the complete serialization and both limits. No JSON result comes from a host
serializer. The two large-input transport processes use live private buffers.
"""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/journal_ingress_encode.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
ORIGINAL_SHA = "7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08"
MAIN_SHA = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
LOCK_SHA = "3de92e6457a227f016af38f6141873c8da314477a74df9c99945e40a5cebc949"
REFERENCE_SCHEMA = "trnm.worker-ingress-encode-original-current.v1"
PROJECT_NAME = "trnm-worker-ingress-encode-original"
ORIGINAL_MANIFEST = (
    '[package]\nname="' + PROJECT_NAME + '"\nversion="0.0.0"\nedition="2021"\n'
    '[workspace]\n[dependencies]\nanyhow="=1.0.103"\n'
    'serde={version="=1.0.230",features=["derive","alloc"]}\nserde_json="=1.0.157"\n')
CURRENT_READERS = (Path(__file__).resolve(), ROOT / "hia/tests/original_locked_graph.py",
                   ROOT / "hia/tools/ml_dsa_original.py", ORIGINAL,
                   ORIGINAL.with_name("main.rs"), ROOT / "rust-toolchain.toml")
MAGIC = b"WJINGE01"
MAX_BYTES, MAX_RECORDS = 64 << 20, 100_000
MALFORMED, SHORT, RECORDS, BYTES, WORKSPACE = (0xffffffff, 0xfffffffe, 0xfffffffd, 0xfffffffc, 0xfffffffb)
FILL = b"\xa7"
FIELDS = [
    ("request_id", "string"), ("task_id", "u64"), ("channel", "string"),
    ("user_id", "string"), ("session_id", "string"), ("text", "string"),
    ("idempotency_key", "string"), ("status", "string"),
    ("created_at_unix_ms", "u128"), ("assigned_worker", "option_string"),
    ("assigned_at_unix_ms", "option_u128"), ("model_output", "option_string"),
    ("provider_request_id", "option_string"), ("provenance_schema_version", "option_string"),
    ("llm_provenance", "option_provenance"), ("result_hash", "option_string"),
    ("verifier_status", "option_string"), ("resolution_code", "option_string"),
    ("commit_tx_hash", "option_string"), ("reveal_tx_hash", "option_string"),
    ("adapter_error", "option_string"), ("reputation_delta", "option_i32"),
]
PROVENANCE_FIELDS = ("provider", "model", "adapter", "agent_protocol", "compliance_profile")
RUST_OBSERVER = '//! Observation harness. The original structs, constants, and encode body are\n//! inserted byte-for-byte. Wire reading supplies typed values only.\nuse anyhow::{anyhow, ensure, Result};\nuse serde::{Deserialize, Serialize};\nuse std::io::{Read, Write};\n\ninclude_original_MessageIngressRecord!();\ninclude_original_LlmProvenanceRecord!();\ninclude_original_MAX_LOG_BYTES!();\ninclude_original_MAX_LOG_RECORDS!();\ninclude_original_encode!();\n\nstruct Wire<\'a> { bytes: &\'a [u8], position: usize }\nimpl<\'a> Wire<\'a> {\n    fn take(&mut self, length: usize) -> Result<&\'a [u8]> {\n        let end = self.position.checked_add(length).ok_or_else(|| anyhow!("wire extent"))?;\n        let value = self.bytes.get(self.position..end).ok_or_else(|| anyhow!("wire extent"))?;\n        self.position = end;\n        Ok(value)\n    }\n    fn u64(&mut self) -> Result<u64> { Ok(u64::from_le_bytes(self.take(8)?.try_into()?)) }\n    fn u128(&mut self) -> Result<u128> { Ok(u128::from_le_bytes(self.take(16)?.try_into()?)) }\n    fn i32(&mut self) -> Result<i32> { Ok(i32::from_le_bytes(self.take(4)?.try_into()?)) }\n    fn string(&mut self) -> Result<String> {\n        let size = usize::try_from(self.u64()?)?;\n        Ok(std::str::from_utf8(self.take(size)?)?.to_owned())\n    }\n    fn option<T>(&mut self, read: fn(&mut Self) -> Result<T>) -> Result<Option<T>> {\n        match self.take(1)?[0] {\n            0 => Ok(None), 1 => Ok(Some(read(self)?)), _ => Err(anyhow!("wire option tag")),\n        }\n    }\n    fn provenance(&mut self) -> Result<LlmProvenanceRecord> {\n        Ok(LlmProvenanceRecord {\n            provider: self.option(Self::string)?,\n            model: self.option(Self::string)?,\n            adapter: self.option(Self::string)?,\n            agent_protocol: self.option(Self::string)?,\n            compliance_profile: self.option(Self::string)?,\n        })\n    }\n    fn record(&mut self) -> Result<MessageIngressRecord> {\n        Ok(MessageIngressRecord {\n            request_id: self.string()?, task_id: self.u64()?,\n            channel: self.string()?, user_id: self.string()?, session_id: self.string()?,\n            text: self.string()?, idempotency_key: self.string()?, status: self.string()?,\n            created_at_unix_ms: self.u128()?, assigned_worker: self.option(Self::string)?,\n            assigned_at_unix_ms: self.option(Self::u128)?, model_output: self.option(Self::string)?,\n            provider_request_id: self.option(Self::string)?,\n            provenance_schema_version: self.option(Self::string)?,\n            llm_provenance: self.option(Self::provenance)?, result_hash: self.option(Self::string)?,\n            verifier_status: self.option(Self::string)?, resolution_code: self.option(Self::string)?,\n            commit_tx_hash: self.option(Self::string)?, reveal_tx_hash: self.option(Self::string)?,\n            adapter_error: self.option(Self::string)?, reputation_delta: self.option(Self::i32)?,\n        })\n    }\n}\n\nfn main() -> Result<()> {\n    let mut input = std::io::stdin().lock();\n    let mut output = std::io::stdout().lock();\n    let mut word = [0; 8];\n    input.read_exact(&mut word)?;\n    let count = u64::from_le_bytes(word);\n    for _ in 0..count {\n        input.read_exact(&mut word)?;\n        let mut bytes = vec![0; usize::try_from(u64::from_le_bytes(word))?];\n        input.read_exact(&mut bytes)?;\n        let mut wire = Wire { bytes: &bytes, position: 0 };\n        ensure!(wire.take(8)? == b"WJINGE01", "wire magic");\n        let count = wire.u64()?;\n        let mut records = Vec::new();\n        for _ in 0..count { records.push(wire.record()?); }\n        ensure!(wire.position == wire.bytes.len(), "wire trailing bytes");\n        let (status, encoded) = match encode(&records) {\n            Ok(bytes) => (0_u64, bytes),\n            Err(error) => {\n                let code = match error.to_string().as_str() {\n                    "worker journal record capacity" => 0xffff_fffd,\n                    "worker journal byte capacity" => 0xffff_fffc,\n                    other => return Err(anyhow!("unexpected unchanged encode refusal: {other}")),\n                };\n                (code, Vec::new())\n            }\n        };\n        output.write_all(&status.to_le_bytes())?;\n        output.write_all(&(encoded.len() as u64).to_le_bytes())?;\n        output.write_all(&encoded)?;\n    }\n    output.flush()?;\n    Ok(())\n}\n'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def base_record():
    return {name: None if kind.startswith("option_") else "" if kind == "string" else 0
            for name, kind in FIELDS}


def encode_field(kind, value):
    if kind.startswith("option_"):
        return b"\0" if value is None else b"\1" + encode_field(kind[7:], value)
    if kind == "string":
        raw = value.encode("utf-8")
        return struct.pack("<Q", len(raw)) + raw
    if kind == "provenance":
        return b"".join(encode_field("option_string", value[name]) for name in PROVENANCE_FIELDS)
    if kind == "i32":
        return struct.pack("<i", value)
    return value.to_bytes(8 if kind == "u64" else 16, "little")


def wire(records):
    return MAGIC + struct.pack("<Q", len(records)) + b"".join(
        encode_field(kind, row[name]) for row in records for name, kind in FIELDS)


def large_fixture(spec):
    row = base_record()
    if spec["kind"] == "count":
        raw = wire([row])[16:]
        return MAGIC + struct.pack("<Q", spec["count"]) + raw * spec["count"]
    count = spec.get("count", 1)
    size = spec["target"] - spec["empty_jsonl_bytes"] * count
    assert size >= 0
    row["text"] = "x" * size
    return wire([base_record()] * (count - 1) + [row])


def original_source():
    journal, main = ORIGINAL.read_bytes(), ORIGINAL.with_name("main.rs").read_bytes()
    if sha(journal) != ORIGINAL_SHA or sha(main) != MAIN_SHA:
        raise AssertionError("Exact original journal/record source changed")
    driver = RUST_OBSERVER.encode()
    patterns = {
        "MessageIngressRecord": (main, rb"(?ms)^#\[derive\(Debug, Clone, Serialize, Deserialize\)\]\npub\(crate\) struct MessageIngressRecord \{.*?^\}\n"),
        "LlmProvenanceRecord": (main, rb"(?ms)^#\[derive\(Debug, Clone, Serialize, Deserialize\)\]\npub\(crate\) struct LlmProvenanceRecord \{.*?^\}\n"),
        "MAX_LOG_BYTES": (journal, rb"(?m)^pub\(crate\) const MAX_LOG_BYTES:.*?;\n"),
        "MAX_LOG_RECORDS": (journal, rb"(?m)^pub\(crate\) const MAX_LOG_RECORDS:.*?;\n"),
        "encode": (journal, rb"(?ms)^fn encode<T: Serialize>\(.*?^\}\n"),
    }
    declarations = {}
    for name, (raw, pattern) in patterns.items():
        matches = re.findall(pattern, raw)
        marker = ("include_original_" + name + "!();").encode()
        if len(matches) != 1 or driver.count(marker) != 1:
            raise AssertionError("Ambiguous complete original declaration: " + name)
        driver = driver.replace(marker, matches[0])
        declarations[name] = {"bytes": len(matches[0]), "sha256": sha(matches[0])}
    return driver, declarations


def compile_original(directory):
    from hia.tests.original_locked_graph import project_original_lock
    from hia.tools.ml_dsa_original import check_environment
    from hia.tools import current_rust_reference
    from hia.platform.worker_journal_next_task import dependency_profile
    guard = check_environment(ROOT, os.environ)
    reference = current_rust_reference.capture(ROOT, readers=CURRENT_READERS)
    project = directory / "original"
    (project / "src").mkdir(parents=True)
    driver, declarations = original_source()
    (project / "src/main.rs").write_bytes(driver)
    name = PROJECT_NAME
    (project / "Cargo.toml").write_text(ORIGINAL_MANIFEST)
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), LOCK_SHA, name,
                                 ("anyhow 1.0.103", "serde 1.0.230", "serde_json 1.0.157"))
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    if tools["rustc"].parent != tools["cargo"].parent:
        raise AssertionError("Original Rust tool families differ")
    versions = subprocess.check_output([tools["rustc"], "--version", "--verbose"], timeout=15)
    if not versions.startswith(b"rustc 1.95.0 ") or b"host: x86_64-unknown-linux-gnu\n" not in versions:
        raise AssertionError("Pinned original Rust 1.95.0 required")
    (directory / "original-rustc-version.raw").write_bytes(versions)
    tool_inputs = {name: {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                   for name, path in tools.items()}
    commands = []
    for label, argv in (
        ("metadata", [tools["cargo"], "metadata", "--offline", "--locked", "--format-version=1",
                      "--manifest-path", project / "Cargo.toml"]),
        ("build", [tools["cargo"], "build", "--offline", "--locked", "--release",
                   "--message-format=json-render-diagnostics", "--manifest-path", project / "Cargo.toml"]),
    ):
        start = time.monotonic()
        result = subprocess.run(argv, capture_output=True, timeout=60)
        (directory / ("original-" + label + ".stdout.raw")).write_bytes(result.stdout)
        (directory / ("original-" + label + ".stderr.raw")).write_bytes(result.stderr)
        row = {"argv": list(map(str, argv)), "exit_code": result.returncode,
               "seconds": time.monotonic() - start, "stdout_sha256": sha(result.stdout),
               "stderr_sha256": sha(result.stderr)}
        commands.append(row)
        if result.returncode or (project / "Cargo.lock").read_bytes() != lock:
            raise AssertionError("Original locked build failed: " + result.stderr.decode(errors="replace"))
        if label == "metadata":
            data = json.loads(result.stdout)
            packages = {row["id"]: row for row in data["packages"]}
            features = {packages[row["id"]]["name"]: row["features"] for row in data["resolve"]["nodes"]}
            if features["serde_json"] != ["default", "std"]:
                raise AssertionError("Original JSON serializer feature profile changed")
            if features["serde"] != ["alloc", "default", "derive", "serde_derive", "std"]:
                raise AssertionError("Original Serde feature profile changed")
            original_packages = {(row["name"], row["version"]): row
                                 for row in tomllib.loads(lock.decode())["package"]}
            if set(original_packages) != {(row["name"], row["version"]) for row in data["packages"]}:
                raise AssertionError("Original complete fixture package graph differs")
            for row in data["packages"]:
                if row["source"] != original_packages[(row["name"], row["version"])].get("source"):
                    raise AssertionError("Original package source differs")
    json_artifact = dependency_profile.serde_json_artifact(
        [json.loads(line) for line in (directory / "original-build.stdout.raw").read_text().splitlines() if line])
    artifact = project / "target/release" / name
    if not artifact.read_bytes().startswith(b"\x7fELF\x02\x01"):
        raise AssertionError("Original observer is not ELF64")
    if original_source() != (driver, declarations):
        raise AssertionError("Original source changed during compilation")
    receipt = {"schema": REFERENCE_SCHEMA, "current_rust_reference": reference,
               "serde_json_artifact": json_artifact,
               "manifest": {"bytes": len(ORIGINAL_MANIFEST.encode()), "sha256": sha(ORIGINAL_MANIFEST.encode())},
               "status": "PASS", "original_journal_sha256": ORIGINAL_SHA,
               "original_main_sha256": MAIN_SHA, "original_declarations": declarations,
               "driver_sha256": sha(driver), "full_lock_sha256": LOCK_SHA,
               "projected_lock_sha256": sha(lock), "tools": tool_inputs, "commands": commands,
               "features": features, "environment_guard": guard,
               "artifact": {"bytes": artifact.stat().st_size, "sha256": sha(artifact.read_bytes())},
               "original_encode_and_types_unchanged": True, "whole_worker_replaced": False}
    (directory / "original-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    verify_original_current(directory)
    return artifact



def verify_original_current(directory, receipt=None):
    from hia.tools import current_rust_reference
    from hia.platform.worker_journal_next_task import dependency_profile
    from hia.tests.original_locked_graph import project_original_lock
    if receipt is None:
        receipt = json.loads((directory / "original-receipt.json").read_text())
    if receipt.get("schema") != REFERENCE_SCHEMA or receipt.get("status") != "PASS":
        raise ValueError("Current ingress encoder reference namespace/status required")
    reference = current_rust_reference.require_record(
        receipt.get("current_rust_reference"), ROOT, readers=CURRENT_READERS)
    project = directory / "original"
    name = PROJECT_NAME
    driver, declarations = original_source()
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), LOCK_SHA, name,
                                 ("anyhow 1.0.103", "serde 1.0.230", "serde_json 1.0.157"))
    if (receipt.get("manifest") != {"bytes": len(ORIGINAL_MANIFEST.encode()), "sha256": sha(ORIGINAL_MANIFEST.encode())}
            or (project / "Cargo.toml").read_bytes() != ORIGINAL_MANIFEST.encode()
            or receipt.get("original_journal_sha256") != ORIGINAL_SHA
            or receipt.get("original_main_sha256") != MAIN_SHA
            or receipt.get("original_declarations") != declarations
            or receipt.get("driver_sha256") != sha(driver)
            or (project / "src/main.rs").read_bytes() != driver
            or receipt.get("full_lock_sha256") != LOCK_SHA
            or receipt.get("projected_lock_sha256") != sha(lock)
            or (project / "Cargo.lock").read_bytes() != lock):
        raise ValueError("Current ingress encoder source or projected lock differs")
    tools = receipt.get("tools", {})
    if set(tools) != {"rustc", "cargo"}:
        raise ValueError("Current ingress encoder exact tool identities required")
    if Path(tools["rustc"]["path"]).parent != Path(tools["cargo"]["path"]).parent:
        raise ValueError("Current ingress encoder tool families differ")
    versions = (directory / "original-rustc-version.raw").read_bytes()
    if not versions.startswith(b"rustc 1.95.0 ") or b"host: x86_64-unknown-linux-gnu\n" not in versions:
        raise ValueError("Current ingress encoder Rust version differs")
    for row in tools.values():
        path = Path(row["path"])
        if path.stat().st_size != row["bytes"] or sha(path.read_bytes()) != row["sha256"]:
            raise ValueError("Current ingress encoder tool bytes differ")
    expected_commands = [
        [tools["cargo"]["path"], "metadata", "--offline", "--locked", "--format-version=1",
         "--manifest-path", str(project / "Cargo.toml")],
        [tools["cargo"]["path"], "build", "--offline", "--locked", "--release",
         "--message-format=json-render-diagnostics", "--manifest-path", str(project / "Cargo.toml")],
    ]
    if len(receipt.get("commands", [])) != 2:
        raise ValueError("Current ingress encoder retained commands required")
    for label, row, argv in zip(("metadata", "build"), receipt["commands"], expected_commands, strict=True):
        if row.get("argv") != argv or type(row.get("exit_code")) is not int or row["exit_code"] != 0:
            raise ValueError("Current ingress encoder retained command differs")
        for stream in ("stdout", "stderr"):
            if sha((directory / ("original-" + label + "." + stream + ".raw")).read_bytes()) != row.get(stream + "_sha256"):
                raise ValueError("Current ingress encoder retained command bytes differ")
    data = json.loads((directory / "original-metadata.stdout.raw").read_bytes())
    packages = {row["id"]: row for row in data["packages"]}
    features = {packages[row["id"]]["name"]: row["features"] for row in data["resolve"]["nodes"]}
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    if (features.get("serde_json") != ["default", "std"]
            or features.get("serde") != ["alloc", "default", "derive", "serde_derive", "std"]
            or receipt.get("features") != features
            or set(locked) != {(row["name"], row["version"]) for row in data["packages"]}
            or any(row["source"] != locked[(row["name"], row["version"])].get("source")
                   for row in data["packages"])):
        raise ValueError("Current ingress encoder complete metadata graph/features differ")
    artifact = project / "target/release" / name
    if receipt.get("artifact") != {"bytes": artifact.stat().st_size, "sha256": sha(artifact.read_bytes())}:
        raise ValueError("Current ingress encoder artifact differs")
    actual = dependency_profile.serde_json_artifact(
        [json.loads(line) for line in (directory / "original-build.stdout.raw").read_text().splitlines() if line])
    if receipt.get("serde_json_artifact") != actual:
        raise ValueError("Current ingress encoder compiled dependency differs")
    return {"schema": "trnm.worker-ingress-encode-original-readback.v1",
            "status": "CURRENT_REFERENCE_INPUTS_VERIFIED",
            "source_set_sha256": reference["source_set_sha256"], "semantic_qualification": False}


def current_reference_controls(directory):
    receipt = json.loads((directory / "original-receipt.json").read_text())
    observed = verify_original_current(directory)
    controls = []
    for label in ("legacy-unversioned", "historical-dependency-profile",
                  "boolean-exit-code", "changed-manifest-identity"):
        altered = copy.deepcopy(receipt)
        if label == "legacy-unversioned":
            altered.pop("schema")
        elif label == "historical-dependency-profile":
            altered["current_rust_reference"]["lock_profile"]["id"] = "serde-1.0.229-serde_json-1.0.149"
        elif label == "boolean-exit-code":
            altered["commands"][1]["exit_code"] = False
        else:
            altered["manifest"]["sha256"] = "0" * 64
        try:
            verify_original_current(directory, altered)
        except ValueError:
            controls.append(label)
        else:
            raise AssertionError("Historical ingress encoder reference was admitted: " + label)
    if verify_original_current(directory) != observed:
        raise AssertionError("Ingress encoder reference changed during offline controls")
    (directory / "original-readback.json").write_text(
        json.dumps({**observed, "rejected_profiles": controls}, indent=2) + "\n")


def large_native_worker():
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if sha(library_path.read_bytes()) != request["sha256"]:
        raise AssertionError("Native product changed")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    raw = large_fixture(request["fixture"])
    before = sha(raw)
    source = ctypes.create_string_buffer(raw, max(1, len(raw)))
    capacity = request["capacity"]
    output = ctypes.create_string_buffer(FILL * capacity, max(1, capacity))
    workspace = ctypes.create_string_buffer(FILL * 160, 160)
    start = time.monotonic()
    value = function(source, len(raw), output, capacity, workspace, 160)
    seconds = time.monotonic() - start
    if value >> 32:
        raise AssertionError("Native ABI refused or trapped")
    if sha(source.raw[:len(raw)]) != before or workspace.raw[128:] != FILL * 32:
        raise AssertionError("Caller-owned source or workspace suffix changed")
    status = value & 0xffffffff
    result = {"status": status, "input_sha256": before, "input_bytes": len(raw),
              "seconds": seconds, "capacity": capacity}
    if status <= MAX_BYTES:
        encoded = output.raw[:status]
        if output.raw[status:capacity] != FILL * (capacity - status):
            raise AssertionError("Output suffix changed")
        result.update({"encoded_bytes": len(encoded), "encoded_sha256": sha(encoded)})
        Path(request["output_file"]).write_bytes(encoded)
    elif output.raw[:capacity] != FILL * capacity:
        raise AssertionError("Refused output changed")
    if any(name.startswith("hepta") for name in sys.modules):
        raise AssertionError("Compiler module loaded in the native-only observer")
    print(json.dumps(result, sort_keys=True))


class WorkerJournalIngressEncode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        retained = os.environ.get("TRNM_JOURNAL_INGRESS_ENCODE_EVIDENCE")
        if retained:
            cls.directory = Path(retained).absolute()
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-journal-ingress-encode-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.original = compile_original(cls.directory)
        cls.modules, cls.observations, cls.oracle_count = {}, [], 0
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.modules[backend] = module
            cls.addClassCleanup(module.close)
            shutil.copyfile(module.library, cls.directory / (backend + ".so"))
            (cls.directory / (backend + "-receipt.json")).write_text(json.dumps(module.receipt, indent=2) + "\n")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "observations"):
            (cls.directory / "observations.json").write_text(json.dumps(cls.observations, indent=2) + "\n")
            current_reference_controls(cls.directory)

    def oracle(self, inputs, *, label=None):
        frames = struct.pack("<Q", len(inputs)) + b"".join(struct.pack("<Q", len(raw)) + raw for raw in inputs)
        cls = type(self)
        number = cls.oracle_count
        cls.oracle_count += 1
        name = label or "oracle-" + str(number)
        start = time.monotonic()
        result = subprocess.run([str(self.original)], input=frames, capture_output=True, timeout=60)
        (self.directory / (name + ".stdin.raw")).write_bytes(frames)
        (self.directory / (name + ".stdout.raw")).write_bytes(result.stdout)
        (self.directory / (name + ".stderr.raw")).write_bytes(result.stderr)
        (self.directory / (name + ".command.json")).write_text(json.dumps({
            "argv": [str(self.original)], "exit_code": result.returncode,
            "seconds": time.monotonic() - start, "stdin_sha256": sha(frames),
            "stdout_sha256": sha(result.stdout), "stderr_sha256": sha(result.stderr)}, indent=2) + "\n")
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        rows, position = [], 0
        for _ in inputs:
            self.assertLessEqual(position + 16, len(result.stdout))
            status, size = struct.unpack_from("<QQ", result.stdout, position)
            position += 16
            encoded = result.stdout[position:position + size]
            self.assertEqual(len(encoded), size)
            position += size
            rows.append((status, encoded))
        self.assertEqual(position, len(result.stdout))
        return rows

    def compare(self, records):
        inputs = [wire(rows) for rows in records]
        original = self.oracle(inputs)
        for backend, module in self.modules.items():
            for at in range(0, len(inputs), 32):
                calls = [("f0", [raw, FILL * (len(encoded) + 17), FILL * 160])
                         for raw, (_, encoded) in zip(inputs[at:at + 32], original[at:at + 32], strict=True)]
                results = module.call_many(calls, timeout=60)
                for index, (sent, observed) in enumerate(zip(calls, results, strict=True), at):
                    status, encoded = original[index]
                    with self.subTest(backend=backend, index=index, input_bytes=len(inputs[index])):
                        observed.require_returned()
                        self.assertEqual(observed.value, len(encoded) if status == 0 else status)
                        self.assertEqual(observed.arguments[0], sent[1][0])
                        self.assertEqual(observed.arguments[1], encoded + FILL * (len(sent[1][1]) - len(encoded)))
                        self.assertEqual(observed.arguments[2][128:], FILL * 32)
                        self.observations.append({"test": self._testMethodName, "backend": backend,
                            "input_hex": inputs[index].hex(), "status": observed.value,
                            "encoded_bytes": len(encoded), "encoded_sha256": sha(encoded)})

    def test_complete_fields_unicode_and_full_integer_domains(self):
        rows = [[] , [base_record()]]
        values = {0, 1, (1 << 64) - 1, 1 << 64, (1 << 127), (1 << 128) - 1}
        values.update(10**n + delta for n in range(1, 39) for delta in (-1, 0, 1))
        for at, value in enumerate(sorted(values)):
            row = base_record()
            for name, kind in FIELDS:
                if kind in ("string", "option_string"):
                    row[name] = name + ':"\\/\b\t\n\f\r\0\x01\x1f 雪 𝄞\u2028\u2029'
            row.update(task_id=value & ((1 << 64) - 1), created_at_unix_ms=value,
                       assigned_at_unix_ms=(1 << 128) - 1 - value,
                       reputation_delta=(-2147483648, -1, 0, 1, 2147483647)[at % 5],
                       llm_provenance={name: name + '\0"\\雪' for name in PROVENANCE_FIELDS})
            rows.append([row])
        for code in (0, 1, 7, 8, 9, 10, 11, 12, 13, 31, 32, 34, 47, 92, 127, 128,
                     0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff):
            row = base_record()
            row["text"] = chr(code) * 3
            rows.append([row])
        self.compare(rows)

    def test_options_nested_provenance_and_multi_record_order(self):
        cases = []
        for name, kind in FIELDS:
            if not kind.startswith("option_"):
                continue
            row = base_record()
            row[name] = ({n: None for n in PROVENANCE_FIELDS} if kind == "option_provenance"
                         else "" if kind == "option_string" else 0)
            cases.extend(([row], [row, base_record(), row]))
        for name in PROVENANCE_FIELDS:
            row = base_record()
            row["llm_provenance"] = {n: None for n in PROVENANCE_FIELDS}
            row["llm_provenance"][name] = ""
            cases.append([row])
        rng = random.Random(207119)
        alphabet = ['a', '"', '\\', '/', '\n', '\0', '雪', '🙂', '\u2028']
        for _ in range(180):
            row = base_record()
            for name, kind in FIELDS:
                if kind.startswith("option_") and rng.randrange(3) == 0:
                    continue
                if kind in ("string", "option_string"):
                    row[name] = "".join(rng.choice(alphabet) for _ in range(rng.randrange(30)))
                elif kind == "u64": row[name] = rng.getrandbits(64)
                elif kind in ("u128", "option_u128"): row[name] = rng.getrandbits(128)
                elif kind == "option_i32": row[name] = rng.randrange(-(1 << 31), 1 << 31)
                elif kind == "option_provenance":
                    row[name] = {n: None if rng.randrange(2) else n + '雪\n' for n in PROVENANCE_FIELDS}
            cases.append([row] * rng.randrange(1, 5))
        self.compare(cases)

    def test_atomic_output_and_private_wire_admission(self):
        row = base_record()
        row["request_id"], row["text"] = "q", '\0\n"\\雪'
        raw = wire([row])
        (status, encoded), = self.oracle([raw])
        self.assertEqual(status, 0)
        cases = [(raw, size, 160, SHORT) for size in (0, 1, len(encoded) - 1)]
        cases += [(raw, len(encoded) + 17, size, WORKSPACE) for size in (0, 1, 127)]
        cases += [(raw[:at], len(encoded) + 17, 160, MALFORMED) for at in range(len(raw))]
        cases += [(b"wrongtag" + raw[8:], 17, 160, MALFORMED),
                  (raw + b"trailing", len(encoded) + 17, 160, MALFORMED),
                  (MAGIC + struct.pack("<Q", MAX_RECORDS + 1), 0, 0, RECORDS)]
        wrong_length = bytearray(raw)
        wrong_length[16:24] = b"\xff" * 8
        cases.append((bytes(wrong_length), len(encoded), 160, MALFORMED))
        invalid_utf8 = bytearray(raw)
        invalid_utf8[24] = 0xff
        cases.append((bytes(invalid_utf8), len(encoded), 160, MALFORMED))
        for backend, module in self.modules.items():
            for at in range(0, len(cases), 32):
                chunk = cases[at:at + 32]
                calls = [("f0", [data, FILL * cap, FILL * work]) for data, cap, work, _ in chunk]
                for sent, observed, (_, _, work, expected) in zip(calls, module.call_many(calls), chunk, strict=True):
                    with self.subTest(backend=backend, input_bytes=len(sent[1][0]), expected=expected):
                        observed.require_returned()
                        self.assertEqual(observed.value, expected)
                        self.assertEqual(observed.arguments[:2], sent[1][:2])
                        self.assertEqual(observed.arguments[2][128:], sent[1][2][128:])
                        if work < 128:
                            self.assertEqual(observed.arguments[2], sent[1][2])
                        self.observations.append({"test": self._testMethodName, "backend": backend,
                            "input_hex": sent[1][0].hex(), "capacity": len(sent[1][1]),
                            "workspace": work, "status": observed.value})

    def large_compare(self, specifications):
        (status, empty), = self.oracle([wire([base_record()])])
        self.assertEqual(status, 0)
        for index, spec in enumerate(specifications):
            spec = {**spec, "empty_jsonl_bytes": len(empty)}
            raw = large_fixture(spec)
            name = self._testMethodName + "-" + str(index)
            (status, expected), = self.oracle([raw], label=name + "-original")
            capacity = len(expected) + 17 if status == 0 else 31
            module = self.modules["selfhost"]
            request = {"library": str(module.library), "sha256": module.artifact_sha256,
                       "fixture": spec, "capacity": capacity,
                       "output_file": str(self.directory / (name + "-native.output.raw"))}
            result = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                                     "--native-large-worker"], input=json.dumps(request), text=True,
                                    capture_output=True, timeout=65)
            (self.directory / (name + "-native.request.json")).write_text(json.dumps(request, indent=2) + "\n")
            (self.directory / (name + "-native.stdout.raw")).write_text(result.stdout)
            (self.directory / (name + "-native.stderr.raw")).write_text(result.stderr)
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = json.loads(result.stdout)
            self.assertEqual(actual["input_bytes"], len(raw))
            self.assertEqual(actual["input_sha256"], sha(raw))
            self.assertEqual(actual["status"], len(expected) if status == 0 else status)
            if status == 0:
                self.assertEqual(actual["encoded_bytes"], len(expected))
                self.assertEqual(actual["encoded_sha256"], sha(expected))
                retained = Path(request["output_file"]).read_bytes()
                self.assertEqual(retained, expected)
            else:
                self.assertFalse(Path(request["output_file"]).exists())
            self.observations.append({"test": self._testMethodName, "backend": "selfhost",
                                      "fixture": spec, **actual})

    def test_record_capacity_exact_and_one_over(self):
        self.large_compare([{"kind": "count", "count": MAX_RECORDS},
                            {"kind": "count", "count": MAX_RECORDS + 1}])

    def test_byte_capacity_exact_one_over_and_accumulated(self):
        self.large_compare([{"kind": "bytes", "target": MAX_BYTES, "count": 1},
                            {"kind": "bytes", "target": MAX_BYTES + 1, "count": 1},
                            {"kind": "bytes", "target": MAX_BYTES, "count": 2},
                            {"kind": "bytes", "target": MAX_BYTES + 1, "count": 2}])


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-large-worker"]:
        large_native_worker()
    else:
        unittest.main()
