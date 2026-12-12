"""Fresh locked execution of unchanged active load_ingress_snapshot bodies."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import time
import tomllib

from hia.platform.worker_journal_typed_read import original as typed
from hia.platform.worker_journal_replace import original as graph
from hia.tests.original_locked_graph import project_original_lock
from hia.tools.ml_dsa_original import check_environment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NAME = "trnm-worker-journal-ingress-snapshot-original"
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
MAGIC = int.from_bytes(b"WJISR01\0", "little")
identity, save, require, digest = graph.identity, graph.save, graph.require, graph.digest


def fixture_source():
    driver, journal, types, declarations = typed.fixture_source()
    raw = MAIN.read_bytes()
    require(digest(raw) == graph.MAIN_SHA256, "Active original snapshot source changed")
    selected = {}
    patterns = {
        "IngressSnapshot": rb"(?ms)^pub\(crate\) struct IngressSnapshot \{.*?^\}\n",
        "load_ingress_snapshot": rb"(?ms)^pub\(crate\) fn load_ingress_snapshot\(.*?^\}\n",
    }
    for name, pattern in patterns.items():
        found = re.findall(pattern, raw)
        require(len(found) == 1, "Ambiguous original snapshot declaration: " + name)
        selected[name] = found[0]
    # Only this observational driver is changed. All original operation and DTO
    # bodies are the exact bytes selected above and by typed.fixture_source().
    def replace(old, new):
        nonlocal driver
        require(driver.count(old) == 1, "Ambiguous snapshot observation anchor")
        driver = driver.replace(old, new)
    replace(b"mod worker_journal;", b"use anyhow::Result;\nuse sha2::{Digest, Sha256};\n"
            b"use std::path::Path;\n" + selected["IngressSnapshot"] + b"\n"
            + selected["load_ingress_snapshot"] + b"\nmod worker_journal;")
    replace(b"!matches!(words[0], 1 | 2)", b"words[0] != 2")
    begin = driver.index(b"        let (phase, payload) = if words[0] == 1 {")
    end = driver.index(b"        for word in [", begin)
    replace(driver[begin:end], b"""        let (phase, payload) = match load_ingress_snapshot(&path) {
            Ok(snapshot) => {
                let mut value = snapshot.digest.to_vec();
                value.extend_from_slice(&success(snapshot.records, ingress_wire));
                (0, value)
            },
            Err(error) => failure(error),
        };
""")
    replace(b'WJTOR01\\0', b'WJISR01\\0')
    declaration_proof = {name: {"bytes": len(value), "sha256": digest(value)} for name, value in selected.items()}
    declaration_proof.update({"journal/" + name: {"sha256": value} for name, value in declarations.items()})
    return driver, journal, types, declaration_proof


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    current_profile = graph.require_current_locks(ROOT)
    driver, journal, types, declarations = fixture_source()
    project = directory / "project"
    (project / "src").mkdir(parents=True)
    (project / "src/main.rs").write_bytes(driver)
    (project / "src/worker_journal.rs").write_bytes(journal)
    (directory / "OriginalTypes.rs").write_bytes(types)
    (directory / "original-main.rs").write_bytes(MAIN.read_bytes())
    (directory / "original-worker_journal.rs").write_bytes(graph.ORIGINAL.read_bytes())
    manifest = graph.MANIFEST.replace(graph.NAME, NAME)
    require(manifest != graph.MANIFEST and manifest.count(NAME) == 1, "Original fixture identity differs")
    (project / "Cargo.toml").write_text(manifest)
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), graph.LOCK_SHA256,
                                 NAME, graph.PACKAGES,
                                 inactive_edges=(("hashbrown 0.16.1", "foldhash 0.2.0"),))
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    require(tools["rustc"].parent == tools["cargo"].parent, "Original compiler tool families differ")
    versions = subprocess.check_output([tools["rustc"], "--version", "--verbose"], timeout=15)
    require(versions.startswith(b"rustc 1.95.0 ") and b"host: x86_64-unknown-linux-gnu\n" in versions,
            "Pinned original GNU Rust 1.95 required")
    (directory / "rustc-version.raw").write_bytes(versions)
    tool_inputs = {name: {"path": str(path), **identity(path)} for name, path in tools.items()}
    commands = []
    environment = {**os.environ, "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true"}
    for label, argv in (
        ("metadata", [tools["cargo"], "metadata", "--offline", "--locked", "--format-version=1", "--manifest-path", project / "Cargo.toml"]),
        ("build", [tools["cargo"], "rustc", "--offline", "--locked", "--release", "--manifest-path", project / "Cargo.toml", "--", "-Dwarnings"]),
    ):
        started = time.monotonic()
        completed = subprocess.run(argv, capture_output=True, timeout=120, env=environment)
        (directory / (label + ".stdout.raw")).write_bytes(completed.stdout)
        (directory / (label + ".stderr.raw")).write_bytes(completed.stderr)
        row = {"argv": list(map(str, argv)), "exit_code": completed.returncode,
               "seconds": time.monotonic() - started, "timeout_seconds": 120,
               "stdout_sha256": digest(completed.stdout), "stderr_sha256": digest(completed.stderr)}
        commands.append(row)
        save(directory / (label + ".command.json"), row)
        require(completed.returncode == 0 and (project / "Cargo.lock").read_bytes() == lock,
                "Original locked compilation refused: " + completed.stderr.decode(errors="replace"))
        if label == "metadata":
            metadata = json.loads(completed.stdout)
            packages = {item["id"]: item for item in metadata["packages"]}
            features = {packages[item["id"]]["name"]: item["features"] for item in metadata["resolve"]["nodes"]}
            require(features["serde_json"] == ["default", "std"]
                    and features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
                    and features["sha2"] == ["asm", "default", "sha2-asm", "std"],
                    "Original serializer/digest feature selection differs")
            locked = {(item["name"], item["version"]): item for item in tomllib.loads(lock.decode())["package"]}
            require({(item["name"], item["version"]) for item in metadata["packages"]} == set(locked),
                    "Complete projected original package roster differs")
            require(all(item["source"] == locked[(item["name"], item["version"])].get("source")
                        for item in metadata["packages"]), "Original pinned package source differs")
            require(len(metadata["resolve"]["nodes"]) == len(packages)
                    and all(set(item["dependencies"]) <= set(packages) for item in metadata["resolve"]["nodes"]),
                    "Original complete resolve graph differs")
    executable = project / "target/release" / NAME
    require(executable.read_bytes().startswith(b"\x7fELF\x02\x01"), "Original fixture is not native ELF64")
    require(fixture_source() == (driver, journal, types, declarations), "Original source changed during build")
    require(all(identity(path) == {key: tool_inputs[name][key] for key in ("bytes", "sha256")}
                for name, path in tools.items()), "Original compiler changed during execution")
    require(graph.require_current_locks(ROOT) == current_profile, "Current snapshot dependency profile changed")
    proof = {"schema": "trnm.worker-journal-ingress-snapshot-original.v2", "status": "PASS",
             "dependency_profile": current_profile, "manifest": identity(project / "Cargo.toml"),
             "project_sources": {name: identity(project / name)
                                 for name in ("src/main.rs", "src/worker_journal.rs")},
             "original_journal_sha256": graph.ORIGINAL_SHA256, "original_main_sha256": graph.MAIN_SHA256,
             "declarations": declarations, "original_operation_bodies_unchanged": True,
             "driver": identity(project / "src/main.rs"), "projected_journal": identity(project / "src/worker_journal.rs"),
             "full_lock_sha256": graph.LOCK_SHA256, "projected_lock_sha256": digest(lock),
             "tools": tool_inputs, "commands": commands, "features": features,
             "sha2_profile_origin": graph.SHA2_ORIGIN, "environment_guard": guard,
             "artifact": identity(executable), "whole_original_workspace_tested": False,
             "whole_worker_replaced": False}
    save(directory / "receipt.json", proof)
    save(directory / "readback.json", verify_original(directory))
    return executable, proof


def verify_original(directory, *, override=None):
    """Read the actual current original inputs; this does not execute native code."""
    directory = Path(directory)
    proof = json.loads((directory / "receipt.json").read_bytes()) if override is None else override
    driver, journal, types, declarations = fixture_source()
    require(proof["original_journal_sha256"] == graph.ORIGINAL_SHA256
            and proof["original_main_sha256"] == graph.MAIN_SHA256
            and proof["declarations"] == declarations
            and proof["driver"] == identity(directory / "project/src/main.rs")
            and proof["projected_journal"] == identity(directory / "project/src/worker_journal.rs")
            and (directory / "OriginalTypes.rs").read_bytes() == types
            and (directory / "original-main.rs").read_bytes() == MAIN.read_bytes()
            and (directory / "original-worker_journal.rs").read_bytes() == graph.ORIGINAL.read_bytes(),
            "Current original snapshot source/declaration differs")
    return graph.verify_project_receipt(directory, proof,
        schema="trnm.worker-journal-ingress-snapshot-original.v2", name=NAME,
        manifest=graph.MANIFEST.replace(graph.NAME, NAME),
        sources={"src/main.rs": driver, "src/worker_journal.rs": journal})
