"""Qualify the exact argument guards and replay prefix of the active Rust owner.

The filesystem middle and append/named-inode tail are deliberately not in this
value fixture. The selected Rust ranges and all dependent function/type bodies
are inserted byte-for-byte; only an observational wrapper exposes prior salt.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import shutil
import tomllib

from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests.test_worker_commitment_hash import registry_inputs, run_retained, save
from hia.tests import worker_original_current_graph as current_graph
from hia.tools.ml_dsa_original import check_environment

ROOT = Path(__file__).resolve().parents[2]
NAME = "trnm-worker-automatic-replay-prefix-original"
LOCK_SHA256 = current_graph.LOCK_SHA256
PINS = {
    "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs":
        "843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08",
    "trillionnium/crates/trnm-worker-agent/src/main.rs":
        "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d",
    "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs":
        "4f77f09be956af006e3d240297b34dabdf2a0a5131f22c72bc0e2bfb47cda2e5",
}
PACKAGES = ("anyhow 1.0.103", "hex 0.4.3", "serde 1.0.230", "serde_json 1.0.157", "sha2 0.10.9")
CURRENT_READERS = (Path(__file__).resolve(), ROOT / "hia/tests/test_worker_commitment_hash.py",
                   ROOT / "hia/tests/test_worker_automatic_submission_replay.py",
                   ROOT / "hia/tests/test_worker_audit_active_scope.py", ROOT / "rust-toolchain.toml",
                   *(ROOT / name for name in PINS))
MANIFEST = '''[package]
name="trnm-worker-automatic-replay-prefix-original"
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


def digest(raw):
    return sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def fixture_source(root=ROOT):
    captured = {}
    for name, expected in PINS.items():
        path = root / name
        require(path.is_file() and not any(part.is_symlink() for part in (path, *path.parents)),
                "Original source is missing or linked: " + name)
        raw = path.read_bytes()
        require(digest(raw) == expected, "Exact active original source changed: " + name)
        captured[Path(name).name] = raw
    journal, main, workflow = (captured[name] for name in ("commit_salt.rs", "main.rs", "workflow_ops.rs"))
    complete = active_block(journal, b"pub(crate) fn journal_automatic_submission(")
    arguments_start = b"    ensure!(\n        worker.len() <= 4096 && !worker.is_empty(),"
    arguments_end = b"    if let Some(parent) = path.parent() {"
    replay_start = b"    ensure!(\n        bytes.len() as u64 <= MAX_LOG_BYTES,"
    replay_end = b"    if let Some(retained) = prior {"
    for marker in (arguments_start, replay_start, replay_end):
        require(complete.count(marker) == 1, "Original prefix marker is ambiguous")
    first = complete.index(arguments_start)
    end = complete.index(arguments_end, first)
    arguments = complete[first:end]
    replay = complete[complete.index(replay_start):complete.index(replay_end)]
    require(arguments.count(b"    ensure!(") == 3 and replay.count(b"for line in contents.lines()") == 1
            and b"file." not in replay and b"fs::" not in replay,
            "Original selected prefix boundaries differ")
    constants = re.findall(rb"(?m)^const MAX_LOG_BYTES: u64 = .*;\n", journal)
    types = re.findall(rb"(?ms)^#\[derive\(Debug, Serialize, Deserialize\)\]\n"
                       rb"pub\(crate\) struct SubmissionRecord \{.*?^\}\n", main)
    require(len(constants) == len(types) == 1, "Original constant or complete DTO is ambiguous")
    commitment = active_block(main, b"pub(crate) fn commitment(")
    templates = b"\n".join(active_block(workflow, signature) for signature in (
        b"fn command_shell_token(", b"pub(crate) fn commit_template(", b"pub(crate) fn reveal_template("))
    declarations = {"original_complete_function": complete, "argument_guards": arguments,
                    "retained_replay_prefix": replay, "MAX_LOG_BYTES": constants[0],
                    "SubmissionRecord_with_derive": types[0], "commitment": commitment,
                    "workflow_templates": templates}
    source = (b"use anyhow::{ensure, Context, Result};\nuse serde::{Serialize, Deserialize};\n"
              b"use sha2::{Digest, Sha256};\n" + constants[0] + types[0] + commitment
              + b"mod workflow_ops {\n" + templates + b"}\n"
              + b"fn observe_prefix(task_id: u64, worker: &str, result_hash: &str, "
              b"proposed_salt: &str, bytes: Vec<u8>) -> Result<Option<String>> {\n"
              + arguments + replay + b"    Ok(prior.map(|record| record.salt_hex))\n}\n" + DRIVER)
    return source, declarations


DRIVER = br'''
use std::io::{self, Read, Write};
fn word(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn code(error: &anyhow::Error) -> u64 {
    if error.downcast_ref::<std::str::Utf8Error>().is_some() { return 6; }
    match error.to_string().as_str() {
        "invalid worker identity" => 1,
        "invalid result digest" => 2,
        "invalid proposed salt" => 3,
        "submission log capacity" => 4,
        "incomplete submission log; refuse replay" => 5,
        "empty submission log row" => 7,
        "invalid submission log row" => 8,
        "conflicting task submission identity" => 9,
        "tampered retained commitment" => 10,
        "conflicting duplicate submission records" => 11,
        _ => panic!("unclassified original refusal: {error:?}"),
    }
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert_eq!(&rest[..8], b"WARPQ001");
        let task = word(rest, 8);
        let worker_len = usize::try_from(word(rest, 16)).unwrap();
        let result_len = usize::try_from(word(rest, 24)).unwrap();
        let salt_len = usize::try_from(word(rest, 32)).unwrap();
        let history_len = usize::try_from(word(rest, 40)).unwrap();
        let result_at = 48_usize.checked_add(worker_len).unwrap();
        let salt_at = result_at.checked_add(result_len).unwrap();
        let history_at = salt_at.checked_add(salt_len).unwrap();
        let end = history_at.checked_add(history_len).unwrap();
        let worker = std::str::from_utf8(&rest[48..result_at]).unwrap();
        let result = std::str::from_utf8(&rest[result_at..salt_at]).unwrap();
        let salt = std::str::from_utf8(&rest[salt_at..history_at]).unwrap();
        let observation = observe_prefix(task, worker, result, salt, rest[history_at..end].to_vec());
        let mut bytes = [0xa7_u8; 80];
        let status = match observation {
            Ok(prior) => {
                bytes.fill(0);
                bytes[..8].copy_from_slice(b"WARPD001");
                if let Some(retained) = prior {
                    assert_eq!(retained.len(), 64);
                    bytes[8..16].copy_from_slice(&1_u64.to_le_bytes());
                    bytes[16..80].copy_from_slice(retained.as_bytes());
                }
                0
            }
            Err(error) => code(&error),
        };
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&bytes)?;
        rest = &rest[end..];
    }
    output.flush()
}
'''


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    current = current_graph.capture(ROOT, "automatic-replay", CURRENT_READERS)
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
    require(PACKAGES == current_graph.PROFILES["automatic-replay"]["roots"], "Exact replay package roots differ")
    lock = current_graph.projected_lock(ROOT, NAME, "automatic-replay")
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
    require(current_graph.capture(ROOT, "automatic-replay", CURRENT_READERS) == current,
            "Current replay reference sources changed")
    save(directory / "receipt.json", {"schema": "trnm.worker-automatic-replay-prefix-original.v2", "status": "PASS",
         "current_reference": current, "tools": tool_inputs,
         "manifest": current_graph.identity(project / "Cargo.toml"),
         "projected_lock": current_graph.identity(project / "Cargo.lock"),
         "commands": current_graph.command_records(directory),
         "source_sha256": PINS, "declarations": {name: {"bytes": len(raw), "sha256": digest(raw)}
                                                  for name, raw in declarations.items()},
         "driver_sha256": digest(driver), "full_lock_sha256": LOCK_SHA256,
         "projected_lock_sha256": digest(lock), "tool_sha256": tool_hashes, "environment_guard": guard,
         "features": features, "registry": before, "artifact_sha256": digest(artifact.read_bytes()),
         "unchanged_argument_guards_and_replay_prefix": True, "complete_original_function_qualified": False,
         "filesystem_clock_append_or_named_inode_qualified": False, "whole_original_workspace_tested": False})
    return artifact


def verify_original_current(directory, *, override=None):
    directory = Path(directory)
    proof = json.loads((directory / "receipt.json").read_bytes()) if override is None else override
    driver, declarations = fixture_source()
    require(proof["source_sha256"] == PINS and proof["declarations"] == {
            name: {"bytes": len(raw), "sha256": digest(raw)} for name, raw in declarations.items()},
            "Exact replay source/declaration identities differ")
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        require(digest(raw) == expected and (directory / ("original-" + Path(name).name)).read_bytes() == raw,
                "Retained complete original source differs")
    for name, raw in declarations.items():
        require((directory / (name + ".rs.raw")).read_bytes() == raw, "Retained original declaration differs")
    require(proof["unchanged_argument_guards_and_replay_prefix"] is True
            and proof["complete_original_function_qualified"] is False
            and proof["filesystem_clock_append_or_named_inode_qualified"] is False
            and proof["whole_original_workspace_tested"] is False, "Original replay scope expanded")
    return current_graph.verify_build(directory, proof, root=ROOT, profile="automatic-replay", readers=CURRENT_READERS,
        schema="trnm.worker-automatic-replay-prefix-original.v2", manifest=MANIFEST, driver=driver, name=NAME)
