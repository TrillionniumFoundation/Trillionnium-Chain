"""Compile unchanged frozen Worker references on actual Linux AArch64."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import traceback
from hia.platform.worker_journal_append import original as append
from hia.platform.worker_journal_ack_append import original as ack
from hia.platform.worker_journal_log_append import original as log
from hia.platform.worker_journal_next_task import original as graph
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from hia.tests import worker_original_lock as frozen
from hia.tools.ml_dsa_original import check_environment

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_collector_aarch64_v1/original.py"
TARGET = "aarch64-unknown-linux-gnu"
SOURCE_FILES = (HERE, "hia/toolchain.lock.json", "hia/components.json",
    "hia/platform/worker_journal_append/rust_reference.rs",
    "hia/platform/worker_journal_ack_append/rust_reference.rs",
    "hia/platform/worker_journal_ack_encode/qualification/oracle.rs",
    "hia/platform/worker_journal_log_append/rust_reference.rs",
    "hia/platform/worker_clock/qualification/original.rs",
    "trillionnium/Cargo.lock", "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs")
need, digest, identity = append.require, append.digest, append.identity

def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")

def put(path, raw, mode=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(mode)
    need(path.read_bytes() == raw, "private original source readback differs")

def prepare_view(destination):
    """Restore only three fixed original Git inputs in a new private view."""
    check_environment(ROOT, os.environ)
    destination = Path(destination).absolute()
    need(destination.resolve() == destination and not destination.exists()
         and not destination.is_symlink() and not destination.is_relative_to(ROOT),
         "fresh external original-reference view required")
    need(closure.ROOT == ROOT and frozen.ROOT == ROOT, "different source checkout")
    names, imported = closure.python_inputs(SOURCE_FILES)
    captured = {name: closure.read(ROOT / name) for name in sorted(names)}
    need(all(captured[name][0] == raw for name, raw in imported.items()),
         "original-reference imports changed while captured")
    paths = {"trillionnium/Cargo.lock": ("Cargo.lock", frozen.LOCK_SHA256),
        "trillionnium/crates/trnm-worker-agent/src/main.rs":
            ("crates/trnm-worker-agent/src/main.rs", frozen.MAIN_SHA256),
        "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs":
            ("crates/trnm-worker-agent/src/worker_journal.rs", graph.ORIGINAL_SHA256)}
    old = {name: frozen._git_blob(ROOT, relative) for name, (relative, _) in paths.items()}
    need(all(digest(old[name]) == expected for name, (_, expected) in paths.items()),
         "immutable original Worker identities differ")
    frozen.validate_original_worker_pair(old["trillionnium/Cargo.lock"],
        old["trillionnium/crates/trnm-worker-agent/src/main.rs"])
    destination.mkdir(parents=True, mode=0o700)
    for name, (raw, pin) in captured.items():
        put(destination / name, old.get(name, raw), pin["mode"])
    need(all(closure.read(ROOT / name) == row for name, row in captured.items()),
         "current source changed during private original restoration")
    report = {"schema": "trnm.worker-arm-original-source-view.v1", "status": "PASS",
        "source_root": str(ROOT), "private_view": str(destination),
        "frozen_rust_tree": frozen.RUST_TREE,
        "physical_current_inputs": {name: pin for name, (_, pin) in captured.items()},
        "original_overrides": {name: {"bytes": len(raw), "sha256": digest(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
            "git_object_expression": frozen.RUST_TREE + ":" + paths[name][0]}
            for name, raw in old.items()},
        "physical_source_unchanged": True, "runtime_or_compiler_host_overrides": False,
        "compiled": False, "executed": False}
    save(destination / "original-view.json", report)
    return report

def native_elf(path):
    raw = Path(path).read_bytes()
    need(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "ELF64 LE required")
    kind, machine = struct.unpack_from("<HH", raw, 16)
    need(kind in (2, 3) and machine == 183, "actual AArch64 reference ELF required")
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw),
            "elf_type": kind, "elf_machine": machine}

def build(output, rust_bin, clock_fixture, *, fetch=False):
    """Compile three real references; comparisons and execution are separate."""
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and os.sysconf("SC_PAGE_SIZE") == 4096, "native ARM Linux / 4 KiB required")
    guard = check_environment(ROOT, os.environ)
    names, imported = closure.python_inputs(SOURCE_FILES)
    source_inputs = {name: closure.read(ROOT / name) for name in sorted(names)}
    need(all(source_inputs[name][0] == raw for name, raw in imported.items()),
         "private original reference imports changed during capture")
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists()
         and not output.is_symlink() and not output.is_relative_to(ROOT),
         "fresh external ARM reference output required")
    rust_bin = Path(rust_bin).resolve(strict=True)
    tools = {name: rust_bin / name for name in ("rustc", "cargo")}
    tool_inputs = {name: {"path": str(path), **identity(path)} for name, path in tools.items()}
    clock_fixture = Path(clock_fixture).resolve(strict=True)
    need(clock_fixture.name == "libtrnm_clock_fixture.so",
         "bound clock fixture must be the exact dylib selected by the original linker name")
    identity(clock_fixture)
    clock_before = native_elf(clock_fixture)
    need(clock_before["elf_type"] == 3, "actual clock fixture must be a shared object")
    pieces = {"append": append.fixture_source(), "ack": ack.fixture(), "log": log.fixture()}
    lock = graph.projected_lock()
    need(digest((ROOT / "trillionnium/Cargo.lock").read_bytes()) == graph.LOCK_SHA256,
         "complete frozen original lock required")
    output.mkdir(parents=True, mode=0o700)
    commands = []
    result = {"schema": "trnm.worker-arm-original-references.v1", "status": "FAIL",
        "target": TARGET, "kernel_page_bytes": 4096, "tools": tool_inputs,
        "environment_guard": guard, "commands": commands,
        "source_inputs": {name: pin for name, (_, pin) in source_inputs.items()},
        "original_complete_worker_suite_run": False,
        "original_native_comparisons_executed": False, "whole_worker_qualified": False}
    environment = {**os.environ, "RUSTC": str(tools["rustc"]), "CARGO_BUILD_JOBS": "2",
        "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true", "LC_ALL": "C"}

    def command(label, argv, *, timeout=60, env=environment, quiet=True):
        effective = {key: env.get(key) for key in ("LC_ALL", "RUSTC", "CARGO_HOME",
            "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_NET_OFFLINE")}
        try:
            row, stdout, stderr = append.execute(argv, output, label, timeout=timeout, cwd=ROOT, env=env)
        except OSError as error:
            row = {"argv": list(map(str, argv)), "cwd": str(ROOT), "timeout_seconds": timeout,
                "exit_code": None, "timed_out": False, "launched": False,
                "launch_error": str(error), "effective_environment": effective,
                "stdout_stderr_unavailable_because_launch_failed": True}
            save(output / (label + ".launch-failure.json"), row)
            commands.append({"name": label, **row})
            raise
        commands.append({"name": label, **row, "effective_environment": effective})
        need(row["exit_code"] == 0 and not row["timed_out"]
             and (not quiet or (not stdout and not stderr)),
             "actual ARM reference command failed: " + label)
        return stdout, stderr

    try:
        version, error = command("rustc-version", [tools["rustc"], "--version", "--verbose"],
                                 timeout=15, quiet=False)
        need(not error and b"release: 1.95.0\n" in version
             and b"host: aarch64-unknown-linux-gnu\n" in version, "native Rust 1.95.0 required")
        native_elf(tools["rustc"])
        native_elf(tools["cargo"])
        result["rustc_verbose"] = version.decode()
        cargo_version, error = command("cargo-version", [tools["cargo"], "--version", "--verbose"],
                                       timeout=15, quiet=False)
        need(not error and cargo_version.startswith(b"cargo 1.95.0 "),
             "actual native Cargo 1.95.0 required")
        result["cargo_verbose"] = cargo_version.decode()
        sysroot, error = command("rustc-sysroot", [tools["rustc"], "--print", "sysroot"],
                                 timeout=15, quiet=False)
        need(not error, "actual native Rust sysroot unavailable")
        standard = sorted((Path(sysroot.decode().strip()) / "lib/rustlib" / TARGET / "lib").glob("*.rlib"))
        need(standard, "actual AArch64 standard library missing")
        bound = {str(path): identity(path) for path in standard}
        save(output / "standard-library-before.json", bound)
        dependency = output / "dependencies"
        (dependency / "src").mkdir(parents=True)
        put(dependency / "Cargo.toml", graph.MANIFEST.encode())
        put(dependency / "Cargo.lock", lock)
        put(dependency / "src/lib.rs", b"#![forbid(unsafe_code)]\n")
        if fetch:
            command("prepare-locked-native-cache", [tools["cargo"], "fetch", "--locked",
                    "--target", TARGET, "--manifest-path", dependency / "Cargo.toml"],
                    timeout=180, env={**environment, "CARGO_NET_OFFLINE": "false"}, quiet=False)
        metadata, error = command("cargo-metadata", [tools["cargo"], "metadata", "--offline",
            "--locked", "--format-version=1", "--filter-platform", TARGET,
            "--manifest-path", dependency / "Cargo.toml"], quiet=False)
        need(not error and (dependency / "Cargo.lock").read_bytes() == lock,
             "actual native locked metadata failed")
        graph.check_metadata(metadata)
        command("cargo-build", [tools["cargo"], "build", "--offline", "--locked", "--lib",
            "--manifest-path", dependency / "Cargo.toml", "--target-dir", output / "dependency-target",
            "--message-format=json"], quiet=False)
        need((dependency / "Cargo.lock").read_bytes() == lock, "original lock changed")
        return _compile_references(output, tools, pieces, libraries=output / "dependency-target/debug/deps",
            clock_fixture=clock_fixture, clock_before=clock_before, bound=bound,
            tool_inputs=tool_inputs, lock=lock, source_inputs=source_inputs,
            result=result, command=command)
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        save(output / "result.json", result)

def _compile_references(output, tools, pieces, *, libraries, clock_fixture,
                        clock_before, bound, tool_inputs, lock, source_inputs, result, command):
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        selected = list(libraries.glob("lib" + name + "-*.rlib"))
        need(len(selected) == 1, "ambiguous original library: " + name)
        externs += ["--extern", name + "=" + str(selected[0])]
    rlibs = {str(path): identity(path) for path in sorted(libraries.glob("*.rlib"))}
    dependency_inputs = {str(path): identity(path) for path in sorted(libraries.iterdir())
                         if path.suffix in (".rlib", ".rmeta", ".so")}
    macros = list(libraries.glob("libserde_derive-*.so"))
    need(len(macros) == 1, "exact native serde derive macro input required")
    native_elf(macros[0])
    artifacts, declarations = {}, {}
    for kind in ("append", "ack", "log"):
        directory = output / kind
        directory.mkdir()
        put(directory / "reference.rs", pieces[kind][0])
        put(directory / "worker_journal.rs", pieces["append"][1])
        target = directory / (kind + "-reference")
        arguments = [tools["rustc"], "--edition=2021", "-Dwarnings",
            "--check-cfg=cfg(worker_task_state_hia)", directory / "reference.rs",
            "-L", "dependency=" + str(libraries), *externs]
        if kind == "ack":
            arguments += ["-L", "native=" + str(clock_fixture.parent),
                "-l", "dylib=trnm_clock_fixture", "-C",
                "link-arg=-Wl,-rpath," + str(clock_fixture.parent)]
        command("compile-" + kind, [*arguments, "-o", target])
        artifacts[kind] = native_elf(target)
        declarations[kind] = {"reference": identity(directory / "reference.rs"),
                              "journal": identity(directory / "worker_journal.rs")}
    need(pieces == {"append": append.fixture_source(), "ack": ack.fixture(), "log": log.fixture()},
         "complete original reference source changed")
    need(all(closure.read(ROOT / name) == row for name, row in source_inputs.items()),
         "private original-reference source closure changed")
    need(graph.projected_lock() == lock and native_elf(clock_fixture) == clock_before,
         "original graph or real clock fixture changed")
    need(all(identity(path) == pin for path, pin in bound.items())
         and dependency_inputs == {str(path): identity(path) for path in sorted(libraries.iterdir())
             if path.suffix in (".rlib", ".rmeta", ".so")},
         "native standard/library inputs changed")
    need(all(identity(row["path"]) == {key: row[key] for key in ("bytes", "sha256")}
             for row in tool_inputs.values()), "native compiler tool changed")
    save(output / "standard-library-after.json", {path: identity(path) for path in bound})
    result.update(status="PASS", artifacts=artifacts, declarations=declarations,
        full_lock_sha256=graph.LOCK_SHA256, projected_lock_sha256=digest(lock),
        exact_metadata_graph_validated=True, features=graph.TARGET_FEATURES,
        rlibs=rlibs, dependency_inputs=dependency_inputs,
        standard_library=bound, clock_fixture=clock_before,
        original_operation_bodies_unchanged=True, append_declarations=pieces["append"][2])
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-view", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--rust-bin", type=Path)
    parser.add_argument("--clock-fixture", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.prepare_view:
        need(not any((args.output, args.rust_bin, args.clock_fixture, args.fetch)),
             "view preparation and native compilation are separate operations")
        report = prepare_view(args.prepare_view)
    else:
        need(all((args.output, args.rust_bin, args.clock_fixture)),
             "output, actual rust-bin and actual clock fixture required")
        report = build(args.output, args.rust_bin, args.clock_fixture, fetch=args.fetch)
    print(json.dumps({key: report[key] for key in ("schema", "status")}, sort_keys=True))

if __name__ == "__main__":
    main()
