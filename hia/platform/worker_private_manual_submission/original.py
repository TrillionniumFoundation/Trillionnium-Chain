"""Fresh Rust1.95 oracle containing both unchanged complete private operations."""
from pathlib import Path
import json
import os
import shutil
import tomllib
from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests.test_worker_commitment_hash import registry_inputs, run_retained
from hia.tests.worker_automatic_submission_replay_original import PINS, PACKAGES, LOCK_SHA256
from hia.tools.ml_dsa_original import check_environment
from hia.platform.worker_private_automatic_submission import original as automatic_original
from .build import ROOT, HERE, identity, save
from .contract import digest, require

NAME = "trnm-worker-private-manual-submission-original"
MANIFEST = '''[package]
name="trnm-worker-private-manual-submission-original"
version="0.0.0"
edition="2021"
publish=false
[workspace]
[lib]
crate-type=["cdylib"]
[dependencies]
anyhow="=1.0.103"
hex="=0.4.3"
serde={version="=1.0.229",features=["derive","alloc"]}
serde_json="=1.0.149"
sha2={version="=0.10.9",features=["asm"]}
rustix={version="=1.1.6",features=["fs","process"]}
'''


def fixture_source(root=ROOT):
    root = Path(root)
    source, declarations = automatic_original.fixture_source(root)
    main = (root / "trillionnium/crates/trnm-worker-agent/src/main.rs").read_bytes()
    function = active_block(main, b"pub(crate) fn append_submission(")
    require(b"let commit_cmd = workflow_ops::commit_template(" in function
            and function.index(b"let reveal_cmd") < function.index(b"ts_unix_ms: now_ms()")
            and function.count(b"commit_salt::append_private_manual_submission") == 1,
            "Complete original typed manual boundary changed")
    declarations["append_submission"] = function
    # Resolve the original module name to the same unchanged private owner.
    source += b"\nmod commit_salt { pub(crate) use super::append_private_manual_submission; }\n"
    source += function + (HERE / "rust_reference.rs").read_bytes()
    return source, declarations


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    source, declarations = fixture_source()
    project = directory / "project"
    (project / "src").mkdir(parents=True)
    (project / "src/lib.rs").write_bytes(source)
    (project / "Cargo.toml").write_text(MANIFEST)
    (directory / "reference.rs").write_bytes(source)
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        require(digest(raw) == expected, "Original changed before complete capture")
        (directory / ("original-" + Path(name).name)).write_bytes(raw)
    for name, raw in declarations.items():
        (directory / (name + ".rs.raw")).write_bytes(raw)
    packages = (*PACKAGES, "rustix 1.1.6")
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), LOCK_SHA256, NAME, packages)
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    require(tools["rustc"].parent == tools["cargo"].parent, "Original Rust/Cargo tool families differ")
    versions, _ = run_retained(directory, "rustc-version", [tools["rustc"], "--version", "--verbose"], timeout=15)
    require(versions.startswith(b"rustc 1.95.0 ") and b"release: 1.95.0\n" in versions
            and b"host: x86_64-unknown-linux-gnu\n" in versions, "Actual pinned Rust1.95 GNU compiler required")
    tool_before = {name: {"path": str(path), **identity(path)} for name, path in tools.items()}
    environment = {**os.environ, "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true"}
    metadata_raw, _ = run_retained(directory, "metadata", [tools["cargo"], "metadata", "--offline", "--locked",
                                  "--format-version=1", "--manifest-path", project / "Cargo.toml"], env=environment)
    metadata = json.loads(metadata_raw)
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    nodes = {row["id"]: row for row in metadata["packages"]}
    features = {nodes[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    require(features["serde_json"] == ["default", "std"]
            and features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
            and features["sha2"] == ["asm", "default", "sha2-asm", "std"]
            and features["hex"] == ["alloc", "default", "std"]
            and features["rustix"] == ["alloc", "default", "fs", "process", "std"]
            and features["anyhow"] == ["default", "std"]
            and {(row["name"], row["version"]) for row in nodes.values()} == set(locked)
            and all(row["source"] == locked[(row["name"], row["version"])].get("source") for row in nodes.values())
            and len(metadata["resolve"]["nodes"]) == len(nodes)
            and all(set(row["dependencies"]) <= set(nodes) for row in metadata["resolve"]["nodes"]),
            "Exact complete original dependency graph/features differ")
    registry = directory / "registry"
    registry.mkdir()
    before = registry_inputs(metadata, lock, registry)
    run_retained(directory, "build", [tools["cargo"], "rustc", "--offline", "--locked", "--release", "--lib",
                 "--manifest-path", project / "Cargo.toml", "--", "-Dwarnings"], timeout=120, env=environment)
    built = project / "target/release/libtrnm_worker_private_manual_submission_original.so"
    target = directory / "private-manual-submission-reference.so"
    shutil.copy2(built, target)
    require(registry_inputs(metadata, lock, registry) == before
            and fixture_source() == (source, declarations)
            and (project / "Cargo.lock").read_bytes() == lock
            and (project / "Cargo.toml").read_text() == MANIFEST
            and (project / "src/lib.rs").read_bytes() == source
            and {name: {"path": str(path), **identity(path)} for name, path in tools.items()} == tool_before
            and target.read_bytes().startswith(b"\x7fELF\x02\x01"), "Complete original source/tool interval changed")
    proof = {"schema": "trnm.original-worker-private-manual-submission.v1", "status": "PASS",
             "source_sha256": PINS, "declarations": {name: {"bytes": len(raw), "sha256": digest(raw)}
                                                      for name, raw in declarations.items()},
             "driver": identity(directory / "reference.rs"), "full_lock_sha256": LOCK_SHA256,
             "projected_lock_sha256": digest(lock), "tools": tool_before, "environment_guard": guard,
             "features": features, "registry": before, "artifact": identity(target),
             "complete_original_automatic_function_compiled": True,
             "complete_original_append_submission_compiled": True,
             "complete_original_manual_function_compiled": True, "one_unchanged_original_mutex": True,
             "real_now_ms_body_unchanged": True, "original_body_instrumented": False,
             "whole_worker_native": False}
    save(directory / "original-build.json", proof)
    return target, proof
