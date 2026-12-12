"""Actual unchanged automatic new-record branch and explicit timestamp values.

The real-clock mode retains the original now_ms and the exact new-record and
late-capacity source fragments. An observational statement between those
fragments preserves the produced timestamp/bytes even when capacity refuses.
The fixed-value mode replaces only that record field's clock expression and
is labeled a timestamp value boundary, never complete original clock parity.
Neither mode claims the surrounding replay or filesystem transaction tail.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import shutil
import tomllib

from hia.tests import worker_original_current_graph as current_graph
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests.test_worker_commitment_hash import registry_inputs, run_retained, save
from hia.tests.worker_automatic_submission_replay_original import PINS, PACKAGES, LOCK_SHA256
from hia.tools.ml_dsa_original import check_environment

ROOT = Path(__file__).resolve().parents[2]
NAME = "trnm-worker-automatic-record-original"
# Reuse only the identical dependency projection; this record has its own namespace and source roster.
CURRENT_PROFILE = "automatic-replay"
CURRENT_READERS = (Path(__file__).resolve(), ROOT / "hia/tests/test_worker_automatic_submission_record.py",
                   ROOT / "hia/tests/worker_automatic_submission_replay_original.py",
                   ROOT / "hia/tests/test_worker_commitment_hash.py",
                   ROOT / "hia/tests/test_worker_audit_active_scope.py", ROOT / "rust-toolchain.toml",
                   *(ROOT / name for name in PINS))
MANIFEST = '''[package]
name="trnm-worker-automatic-record-original"
version="0.0.0"
edition="2021"
publish=false
[workspace]
[dependencies]
anyhow="=1.0.103"
hex="=0.4.3"
serde={version="=1.0.230",features=["derive","alloc"]}
serde_json="=1.0.157"
sha2={version="=0.10.9",features=["asm"]}
'''
FRAGMENTS = {
    "argument_guards": (388, "2d70f4e7b3b7018533ddd2e2638954b45b7a104d0883b99b7dd3dca900c0a92e"),
    "new_record_construction": (594, "4468bf7be4436806ad608fb61aab90988d8a93924ae4ac88b28dbb4a1181a112"),
    "late_capacity": (201, "3fb8d19c3beb16ca1e3b1db7bfc47bfb16ef29001199260f0ec70712c18db0b9"),
    "now_ms": (147, "51e3cd4aa82c750f98dee2f37147a0fc847fcd5adc76c26a2f4cbfd419883805"),
}


def digest(raw):
    return sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def fixture_source(root=ROOT):
    sources = {}
    for name, expected in PINS.items():
        path = root / name
        require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
                "Missing or linked original source: " + name)
        raw = path.read_bytes()
        require(digest(raw) == expected, "Exact original source differs: " + name)
        sources[Path(name).name] = raw
    journal, main, workflow = (sources[name] for name in ("commit_salt.rs", "main.rs", "workflow_ops.rs"))
    complete = active_block(journal, b"pub(crate) fn journal_automatic_submission(")
    start = b"    let commit_hash = commitment(task_id, result_hash, proposed_salt, worker);"
    serialized = b"    let encoded = serde_json::to_vec(&record)?;\n"
    tail = b"    file.seek(SeekFrom::End(0))?;"
    require(all(complete.count(marker) == 1 for marker in (start, serialized, tail)),
            "Ambiguous original new-record branch")
    first, end = complete.index(start), complete.index(serialized) + len(serialized)
    arguments = complete[complete.index(b"    ensure!(\n        worker.len() <= 4096 && !worker.is_empty(),"):
                         complete.index(b"    if let Some(parent) = path.parent() {")]
    construction, capacity = complete[first:end], complete[end:complete.index(tail)]
    now = active_block(main, b"pub(crate) fn now_ms()")
    declarations = {"original_complete_function": complete, "argument_guards": arguments,
                    "new_record_construction": construction, "late_capacity": capacity, "now_ms": now}
    for name, (size, expected) in FRAGMENTS.items():
        raw = declarations[name]
        require((len(raw), digest(raw)) == (size, expected), "Original fragment differs: " + name)
    constants = re.findall(rb"(?m)^const MAX_LOG_BYTES: u64 = .*;\n", journal)
    types = re.findall(rb"(?ms)^#\[derive\(Debug, Serialize, Deserialize\)\]\n"
                       rb"pub\(crate\) struct SubmissionRecord \{.*?^\}\n", main)
    require(len(constants) == len(types) == 1, "Original constant or DTO is ambiguous")
    commitment = active_block(main, b"pub(crate) fn commitment(")
    templates = b"\n".join(active_block(workflow, signature) for signature in (
        b"fn command_shell_token(", b"pub(crate) fn commit_template(", b"pub(crate) fn reveal_template("))
    declarations.update(MAX_LOG_BYTES=constants[0], SubmissionRecord_with_derive=types[0],
                        commitment=commitment, workflow_templates=templates)
    source = (b"use anyhow::{ensure, Result};\nuse serde::{Serialize, Deserialize};\n"
              b"use sha2::{Digest, Sha256};\nuse std::time::{SystemTime, UNIX_EPOCH};\n"
              + constants[0] + types[0] + commitment + now
              + b"mod workflow_ops {\n" + templates + b"}\n")
    observation = (b"    observed.extend_from_slice(&record.ts_unix_ms.to_le_bytes());\n"
                   b"    observed.extend_from_slice(commit_hash.as_bytes());\n"
                   b"    observed.extend_from_slice(&encoded);\n")
    for name, fragment, extra in (("observe_real", construction, b""),
                                  ("observe_value", construction.replace(b"ts_unix_ms: now_ms(),",
                                   b"ts_unix_ms: timestamp,", 1), b", timestamp: u128")):
        source += (b"fn " + name.encode() + b"(task_id: u64, worker: &str, result_hash: &str, "
                   b"proposed_salt: &str, metadata: &std::fs::Metadata, observed: &mut Vec<u8>"
                   + extra + b") -> Result<()> {\n" + arguments + fragment + observation
                   + capacity + b"    Ok(())\n}\n")
    require(construction.count(b"ts_unix_ms: now_ms(),") == 1,
            "Explicit timestamp value boundary differs")
    return source + DRIVER, declarations


DRIVER = br'''
use std::io::{self, Read, Write};
fn word(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn code(error: &anyhow::Error) -> u64 {
    match error.to_string().as_str() {
        "invalid worker identity" => 1,
        "invalid result digest" => 2,
        "invalid proposed salt" => 3,
        "submission log capacity" => 4,
        _ => panic!("unclassified original refusal: {error:?}"),
    }
}
fn main() -> io::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    assert!(args[1] == "--real-clock" || args[1] == "--timestamp-value");
    let file = std::fs::OpenOptions::new().read(true).write(true).create_new(true).open(&args[2])?;
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert_eq!(&rest[..8], b"WANSUB01");
        let task = word(rest, 8);
        let timestamp = u128::from_le_bytes(rest[16..32].try_into().unwrap());
        let initial = word(rest, 32);
        assert!(initial <= MAX_LOG_BYTES);
        let worker_len = usize::try_from(word(rest, 40)).unwrap();
        let result_len = usize::try_from(word(rest, 48)).unwrap();
        let salt_len = usize::try_from(word(rest, 56)).unwrap();
        let result_at = 128_usize.checked_add(worker_len).unwrap();
        let salt_at = result_at.checked_add(result_len).unwrap();
        let end = salt_at.checked_add(salt_len).unwrap();
        let worker = std::str::from_utf8(&rest[128..result_at]).unwrap();
        let result = std::str::from_utf8(&rest[result_at..salt_at]).unwrap();
        let salt = std::str::from_utf8(&rest[salt_at..end]).unwrap();
        file.set_len(initial)?;
        let metadata = file.metadata()?;
        assert_eq!(metadata.len(), initial);
        let mut observed = Vec::new();
        let observation = if args[1] == "--real-clock" {
            observe_real(task, worker, result, salt, &metadata, &mut observed)
        } else {
            observe_value(task, worker, result, salt, &metadata, &mut observed, timestamp)
        };
        let status = match observation { Ok(()) => 0, Err(error) => code(&error) };
        output.write_all(b"WANOBS01")?;
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&initial.to_le_bytes())?;
        if observed.is_empty() {
            output.write_all(&[0_u8; 88])?;
        } else {
            assert!(observed.len() >= 80);
            output.write_all(&observed[..16])?;
            output.write_all(&u64::try_from(observed.len() - 80).unwrap().to_le_bytes())?;
            output.write_all(&observed[16..])?;
        }
        rest = &rest[end..];
    }
    output.flush()
}
'''


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    current = current_graph.capture(ROOT, CURRENT_PROFILE, CURRENT_READERS)
    current_graph.retain_sources(directory, ROOT, current)
    driver, declarations = fixture_source()
    project = directory / "project"
    (project / "src").mkdir(parents=True)
    (project / "src/main.rs").write_bytes(driver)
    (project / "Cargo.toml").write_text(MANIFEST)
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        require(digest(raw) == expected, "Original changed before capture")
        (directory / ("original-" + Path(name).name)).write_bytes(raw)
    for name, raw in declarations.items():
        (directory / (name + ".rs.raw")).write_bytes(raw)
    require(PACKAGES == current_graph.PROFILES[CURRENT_PROFILE]["roots"],
            "Exact record dependency package roots differ")
    lock = current_graph.projected_lock(ROOT, NAME, CURRENT_PROFILE)
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    require(tools["rustc"].parent == tools["cargo"].parent, "Original toolchain families differ")
    versions, _ = run_retained(directory, "rustc-version", [tools["rustc"], "--version", "--verbose"], timeout=15)
    require(versions.startswith(b"rustc 1.95.0 ") and b"host: x86_64-unknown-linux-gnu\n" in versions,
            "Actual pinned Rust 1.95 GNU compiler required")
    tool_hashes = {name: digest(path.read_bytes()) for name, path in tools.items()}
    tool_inputs = current_graph.retain_tools(directory, tools)
    environment = {**os.environ, "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true"}
    raw, _ = run_retained(directory, "metadata", [tools["cargo"], "metadata", "--offline", "--locked",
                         "--format-version=1", "--manifest-path", project / "Cargo.toml"], env=environment)
    metadata = json.loads(raw)
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    packages = {row["id"]: row for row in metadata["packages"]}
    features = {packages[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    require(features["serde_json"] == ["default", "std"]
            and features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
            and features["sha2"] == ["asm", "default", "sha2-asm", "std"]
            and features["hex"] == ["alloc", "default", "std"]
            and {(row["name"], row["version"]) for row in packages.values()} == set(locked)
            and all(row["source"] == locked[(row["name"], row["version"])].get("source") for row in packages.values())
            and len(metadata["resolve"]["nodes"]) == len(packages)
            and all(set(row["dependencies"]) <= set(packages) for row in metadata["resolve"]["nodes"]),
            "Exact original dependency graph/features differ")
    registry = directory / "registry"
    registry.mkdir()
    before = registry_inputs(metadata, lock, registry)
    run_retained(directory, "build", [tools["cargo"], "rustc", "--offline", "--locked", "--release",
                 "--manifest-path", project / "Cargo.toml", "--", "-Dwarnings"], timeout=120, env=environment)
    artifact = project / "target/release" / NAME
    require(registry_inputs(metadata, lock, registry) == before
            and fixture_source() == (driver, declarations)
            and (project / "Cargo.lock").read_bytes() == lock
            and (project / "Cargo.toml").read_text() == MANIFEST
            and (project / "src/main.rs").read_bytes() == driver
            and all(digest(path.read_bytes()) == tool_hashes[name] for name, path in tools.items())
            and artifact.read_bytes().startswith(b"\x7fELF\x02\x01"), "Original compilation source/tool interval changed")
    require(current_graph.capture(ROOT, CURRENT_PROFILE, CURRENT_READERS) == current,
            "Current new-record reference sources changed")
    save(directory / "receipt.json", {"schema": "trnm.worker-automatic-record-original.v2", "status": "PASS",
         "current_reference": current, "tools": tool_inputs,
         "manifest": current_graph.identity(project / "Cargo.toml"),
         "projected_lock": current_graph.identity(project / "Cargo.lock"),
         "commands": current_graph.command_records(directory),
         "source_sha256": PINS, "declarations": {name: {"bytes": len(raw), "sha256": digest(raw)}
                                                  for name, raw in declarations.items()},
         "driver_sha256": digest(driver), "full_lock_sha256": LOCK_SHA256,
         "projected_lock_sha256": digest(lock), "tool_sha256": tool_hashes, "environment_guard": guard,
         "features": features, "registry": before, "artifact_sha256": digest(artifact.read_bytes()),
         "unchanged_real_clock_new_record_fragments": True, "complete_original_function_qualified": False,
         "real_now_ms_body_unchanged": True, "fixed_timestamp_mode_is_explicit_value_boundary": True,
         "replay_append_or_named_inode_qualified": False, "clock_failure_or_platform_owner_qualified": False, "whole_original_workspace_tested": False})
    return artifact


def verify_original_current(directory, *, override=None):
    """Read retained current-source evidence without executing the native artifact."""
    directory = Path(directory)
    proof = json.loads((directory / "receipt.json").read_bytes()) if override is None else override
    driver, declarations = fixture_source()
    require(proof["source_sha256"] == PINS and proof["declarations"] == {
            name: {"bytes": len(raw), "sha256": digest(raw)} for name, raw in declarations.items()},
            "Exact record source/declaration identities differ")
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        require(digest(raw) == expected and (directory / ("original-" + Path(name).name)).read_bytes() == raw,
                "Retained complete original source differs")
    for name, raw in declarations.items():
        require((directory / (name + ".rs.raw")).read_bytes() == raw, "Retained original declaration differs")
    require(proof["unchanged_real_clock_new_record_fragments"] is True
            and proof["real_now_ms_body_unchanged"] is True
            and proof["fixed_timestamp_mode_is_explicit_value_boundary"] is True
            and proof["complete_original_function_qualified"] is False
            and proof["replay_append_or_named_inode_qualified"] is False
            and proof["clock_failure_or_platform_owner_qualified"] is False
            and proof["whole_original_workspace_tested"] is False, "Original record scope expanded")
    return current_graph.verify_build(directory, proof, root=ROOT, profile=CURRENT_PROFILE, readers=CURRENT_READERS,
        schema="trnm.worker-automatic-record-original.v2", manifest=MANIFEST, driver=driver, name=NAME)
