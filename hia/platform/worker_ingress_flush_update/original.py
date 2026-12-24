"""Build the byte-exact original mutation loop and complete state module."""
from __future__ import annotations
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import tomllib

from hia.tests import test_worker_journal_ingress_encode as encoder
from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.tools.ml_dsa_original import check_environment

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PINNED_BODIES = {
    "loop": "0264b2dce095586cd2dea7c30e107d9a5530844cfcff42627b2f6a5194df6d2d",
    "SubmissionRecord": "9172b80d63fe8edb9c2b0e856f31aa4f653138e843f736eabf501b34fc614f5a",
    "transition_request_status": "0c48a875c2c073e0344632561a3adaa95926f42935d654e2f18c48a0896ebc51",
    "verifier_status_for_ack_status": "8255d1ce2ae04aeb00bb973fd4928ebaa5cf55e1c51d3b092b3d833c3251a292",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def source():
    worker = ROOT / "trillionnium/crates/trnm-worker-agent/src"
    main, flush = (worker / "main.rs").read_bytes(), (worker / "flush_submission.rs").read_bytes()
    whole, declarations = encoder.original_source()
    marker = b"\nfn main() -> Result<()> {\n"
    require(whole.count(marker) == 1, "Original typed observer entry differs")
    prefix = whole.split(marker)[0] + b"\n"
    start, end = b"        let mut changed = false;\n", b"        if changed {\n"
    require(flush.count(start) == flush.count(end) == 1, "Original ingress mutation boundary differs")
    begin = flush.index(start); finish = flush.index(end, begin)
    bodies = {"loop": flush[begin:finish]}
    patterns = {
        "SubmissionRecord": (main, rb"(?ms)^#\[derive\([^\n]*\)\]\npub\(crate\) struct SubmissionRecord \{.*?^\}\n"),
        "transition_request_status": (main, rb"(?ms)^pub\(crate\) fn transition_request_status\(.*?^\}\n"),
        "verifier_status_for_ack_status": (flush, rb"(?ms)^fn verifier_status_for_ack_status\(.*?^\}\n"),
    }
    for name, (raw, pattern) in patterns.items():
        hits = re.findall(pattern, raw); require(len(hits) == 1, "Ambiguous original declaration: " + name)
        bodies[name] = hits[0]
    for name, raw in bodies.items():
        require(sha256(raw).hexdigest() == PINNED_BODIES[name], "Changed original mutation body: " + name)
    driver = (HERE / "rust_reference.rs").read_bytes()
    for name, raw in {"encoder_prefix": prefix, **bodies}.items():
        marker = ("include_original_" + name + "!();").encode()
        require(driver.count(marker) == 1, "Original projection marker differs: " + name)
        driver = driver.replace(marker, raw)
    status_root = ROOT / "trillionnium/crates/trnm-types/src/request_status"
    status = {path.name: path.read_bytes() for path in sorted(status_root.glob("*.rs"))}
    require(set(status) == {"mod.rs", "models.rs", "parsing.rs", "transitions.rs"}, "Original complete state module differs")
    pins = json.loads((HERE / "original-status-pins.json").read_bytes())
    require(pins == {name: identity(raw) for name, raw in status.items()}, "Original request-state source pin differs")
    return driver, status, {"original_encoder": declarations,
                            "mutation_bodies": {name: identity(raw) for name, raw in bodies.items()},
                            "request_status_module": pins}


def command(argv, destination, *, cwd, timeout=60, env=None):
    destination.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    try:
        p = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = p.stdout, p.stderr, p.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    (destination / "stdout.raw").write_bytes(stdout); (destination / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": list(map(str, argv)), "cwd": str(cwd), "timeout_seconds": timeout,
               "exit_code": code, "timed_out": timed_out, "seconds": time.monotonic() - start,
               "stdout": identity(stdout), "stderr": identity(stderr)}
    (destination / "command.json").write_text(json.dumps(receipt, indent=2) + "\n")
    require(code == 0 and not timed_out, "Original command failed: " + str(destination))
    return stdout, receipt


def build(output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    guard = check_environment(ROOT, os.environ)
    driver, modules, proof = source()
    project = output / "project"; (project / "src/trnm_types/request_status").mkdir(parents=True)
    (project / "src/main.rs").write_bytes(driver)
    (project / "src/trnm_types/mod.rs").write_text("mod request_status;\npub use request_status::RequestStatus;\n")
    for name, raw in modules.items(): (project / "src/trnm_types/request_status" / name).write_bytes(raw)
    name = "trnm-worker-ingress-flush-update-original"
    (project / "Cargo.toml").write_text(
        '[package]\nname="' + name + '"\nversion="0.0.0"\nedition="2021"\n'
        '[workspace]\n[dependencies]\nanyhow="=1.0.103"\n'
        'serde={version="=1.0.229",features=["derive","alloc"]}\nserde_json="=1.0.149"\n')
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), encoder.LOCK_SHA,
                                 name, ("anyhow 1.0.103", "serde 1.0.229", "serde_json 1.0.149"))
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    require(tools["rustc"].parent == tools["cargo"].parent, "Original Rust tool families differ")
    tool_before = {name: {"path": str(path), **identity(path.read_bytes())} for name, path in tools.items()}
    versions, version_command = command([tools["rustc"], "-Vv"], output / "commands/version", cwd=ROOT)
    require(versions.startswith(b"rustc 1.95.0 ") and b"host: x86_64-unknown-linux-gnu\n" in versions,
            "Original fixed Rust 1.95 GNU target required")
    common = ["--offline", "--locked", "--manifest-path", project / "Cargo.toml"]
    metadata, meta_command = command([tools["cargo"], "metadata", *common, "--format-version=1"],
                                     output / "commands/metadata", cwd=ROOT)
    data = json.loads(metadata); packages = {row["id"]: row for row in data["packages"]}
    features = {packages[row["id"]]["name"]: row["features"] for row in data["resolve"]["nodes"]}
    require(features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
            and features["serde_json"] == ["default", "std"], "Original concrete Serde features differ")
    locked = {(p["name"], p["version"]): p for p in tomllib.loads(lock.decode())["package"]}
    require(set(locked) == {(p["name"], p["version"]) for p in data["packages"]}
            and all(p["source"] == locked[(p["name"], p["version"])].get("source") for p in data["packages"]),
            "Original complete projected graph differs")
    registry = output / "registry"; registry.mkdir()
    registered = registry_inputs(data, lock, registry)
    _, build_command = command([tools["cargo"], "rustc", *common, "--release", "--", "-Dwarnings"],
                                output / "commands/build", cwd=ROOT)
    tests, test_command = command([tools["cargo"], "test", *common, "--release", "--", "--test-threads=1"],
                                  output / "commands/tests", cwd=ROOT)
    require(b"7 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out" in tests,
            "All seven original request-status tests must execute")
    _, clippy_command = command([tools["cargo"], "clippy", *common, "--all-targets", "--release", "--", "-Dwarnings"],
                                output / "commands/clippy", cwd=ROOT)
    require((project / "Cargo.lock").read_bytes() == lock and source() == (driver, modules, proof),
            "Original source/lock changed during actual execution")
    require(registered == registry_inputs(data, lock, registry)
            and tool_before == {name: {"path": str(path), **identity(path.read_bytes())} for name, path in tools.items()},
            "Original tool or complete locked dependency source changed")
    artifact = project / "target/release" / name
    result = {"status": "PASS", "original_sources": proof, "driver": identity(driver),
              "projected_lock": identity(lock), "features": features, "environment_guard": guard,
              "tools": tool_before, "registry": registered,
              "commands": [version_command, meta_command, build_command, test_command, clippy_command],
              "original_tests": 7, "artifact": {"path": str(artifact), **identity(artifact.read_bytes())},
              "full_original_worker_executed": False, "production_activation": False}
    (output / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return artifact, result
