"""Compile complete original append/helper bodies under the retained worker graph."""
from pathlib import Path
import json
import os
import re
import shutil
from hia.platform.worker_journal_file.original import execute, identity, require, save, digest
from hia.platform.worker_journal_next_task.original import (
    MANIFEST, projected_lock, check_metadata, FEATURES, ORIGINAL_SHA256, LOCK_SHA256)
from hia.tools.ml_dsa_original import check_environment
from hia.platform.worker_journal_next_task import dependency_profile as current_graph

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
DECLARATIONS = ("parent", "open_regular", "try_lock", "lock_for_io",
                "check_named_file", "read_locked", "decode", "append")

def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, "Complete original journal source changed")
    prefix = raw[:raw.index(b"\nfn parent(")]
    found = []
    declarations = {}
    for name in DECLARATIONS:
        matches = re.findall(rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode()
                             + rb"(?:<[^\n]*>)?\(.*?^\}\n", raw)
        require(len(matches) == 1, "Ambiguous complete original declaration: "+name)
        found.append(matches[0])
        declarations[name] = digest(matches[0])
    journal = prefix + b"\n\n" + b"\n".join(found)
    driver = (HERE / "rust_reference.rs").read_bytes()
    require(driver.count(b"// WORKER_STATE_DECLARATION") == 1,
            "Original append reference template changed")
    driver = driver.replace(b"// WORKER_STATE_DECLARATION", b"")
    driver = driver.replace(b"#![allow(dead_code, unexpected_cfgs)]",
                            b"#![allow(dead_code, unexpected_cfgs, unused_imports)]")
    return driver, journal, declarations

def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    current_profile = current_graph.require_current_locks(ROOT)
    driver, journal, declarations = fixture_source()
    (directory / "reference.rs").write_bytes(driver)
    (directory / "worker_journal.rs").write_bytes(journal)
    names = {name: os.environ.get(name.upper(), name) for name in ("rustc", "cargo")}
    tools = {name: Path(shutil.which(value) or value).resolve(strict=True)
             for name, value in names.items()}
    require(tools["rustc"].parent == tools["cargo"].parent, "Rust and Cargo tool families differ")
    row, stdout, stderr = execute([tools["rustc"], "--version", "--verbose"],
                                  directory, "rustc-version", timeout=15)
    require(row["exit_code"] == 0 and not stderr and b"release: 1.95.0\n" in stdout
            and b"host: x86_64-unknown-linux-gnu\n" in stdout, "Pinned Rust 1.95 GNU target required")
    version = stdout.decode()
    tool_inputs = {name: {"path": str(path), **identity(path)} for name, path in tools.items()}
    for name, path in tools.items():
        shutil.copy2(path, directory / (name+"-retained"))
    environment = {**os.environ, "RUSTC": str(tools["rustc"]), "CARGO_BUILD_JOBS": "2",
                   "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true"}
    dependency = directory / "dependencies"
    (dependency / "src").mkdir(parents=True)
    # Reuse the exact retained worker library graph, feature union and package
    # root identity. No next_task driver is built or executed by this module.
    (dependency / "Cargo.toml").write_text(MANIFEST)
    lock = projected_lock()
    (dependency / "Cargo.lock").write_bytes(lock)
    (dependency / "src/lib.rs").write_text("#![forbid(unsafe_code)]\n")
    command = [tools["cargo"], "metadata", "--offline", "--locked", "--format-version=1",
               "--filter-platform", "x86_64-unknown-linux-gnu", "--manifest-path",
               dependency / "Cargo.toml"]
    metadata_command, stdout, stderr = execute(command, directory, "cargo-metadata",
                                                timeout=60, env=environment)
    require(metadata_command["exit_code"] == 0 and not metadata_command["timed_out"] and not stderr
            and (dependency / "Cargo.lock").read_bytes() == lock, "Locked Cargo metadata failed")
    metadata = check_metadata(stdout)
    command = [tools["cargo"], "build", "--offline", "--locked", "--lib",
               "--manifest-path", dependency / "Cargo.toml", "--target-dir",
               directory / "dependency-target", "--message-format=json"]
    dependency_command, _, _ = execute(command, directory, "cargo-build", timeout=60, env=environment)
    require(dependency_command["exit_code"] == 0 and not dependency_command["timed_out"]
            and (dependency / "Cargo.lock").read_bytes() == lock, "Exact locked library build failed")
    artifact_events = [json.loads(line) for line in (directory / "cargo-build.stdout.raw").read_bytes().splitlines()
                       if line.startswith(b"{")]
    serde_artifact = current_graph.serde_json_artifact(artifact_events)
    libraries = directory / "dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib"+name+"-*.rlib"))
        require(len(selected) == 1, "Ambiguous exact original library: "+name)
        externs += ["--extern", name+"="+str(selected[0])]
    binary = directory / "append-reference"
    command = [tools["rustc"], "--edition=2021", "-Dwarnings",
               "--check-cfg=cfg(worker_task_state_hia)", str(directory / "reference.rs"),
               "-L", "dependency="+str(libraries), *externs, "-o", str(binary)]
    compiled, stdout, stderr = execute(command, directory, "compile", timeout=60, env=environment)
    require(compiled["exit_code"] == 0 and not compiled["timed_out"] and not stdout and not stderr,
            "Actual original append build failed")
    require(fixture_source() == (driver, journal, declarations), "Original source changed during build")
    for name, path in tools.items():
        require(identity(path) == {key: tool_inputs[name][key] for key in ("bytes", "sha256")},
                "Pinned Rust build tool changed")
    require(current_graph.require_current_locks(ROOT) == current_profile,
            "Current append dependency profile changed")
    proof = {
        "schema": "trnm.original-worker-journal-append.v2",
        "dependency_profile": current_profile, "manifest": identity(dependency / "Cargo.toml"),
        "serde_json_artifact": serde_artifact,
        "status": "PASS", "source_sha256": ORIGINAL_SHA256,
        "driver_sha256": digest(driver), "projected_module_sha256": digest(journal),
        "declarations_sha256": declarations, "original_operation_bodies_unchanged": True,
        "full_lock_sha256": LOCK_SHA256, "projected_lock_sha256": digest(lock),
        "features": FEATURES, "environment_guard": guard, "tools": tool_inputs,
        "rustc_version": version.splitlines()[0], "artifact": identity(binary),
        "metadata_command": metadata_command, "dependency_command": dependency_command,
        "compiler_command": compiled,
        "rlibs": {path.relative_to(directory).as_posix(): identity(path)
                  for path in sorted(libraries.glob("*.rlib"))},
        "original_complete_worker_suite_run": False,
    }
    save(directory / "original-build.json", proof)
    return binary, proof
