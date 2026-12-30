"""Reproduce current x64 carriers after the explicit ARM source integration."""
from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

from hia.platform.worker_decisions_aarch64_v2 import source_history as history
from hia.platform.worker_clock_aarch64_v1 import static_build as io
from hia.platform.worker_registry_current_v1 import source_history as registry

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_profiles_dual_arch_v1/"
ROSTER = HERE + "source_roster.json"
ROSTER_SHA256 = "7d3099cab619a479cfb7fd9d592490bf2e58bee122431b0ef565394042fd3be3"
CURRENT = "trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/"
BOUNDARY_NATIVE = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
WORKER_NATIVE = "trillionnium/crates/trnm-worker-agent/native/"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
JOBS = {
    "clock": "clock_producer", "decisions": "decisions_producer", "four": "build",
    "shell": "shell_producer", "record_capacity": "record_capacity_producer",
    "byte_extent": "byte_extent_producer", "line_break": "line_break_producer",
    "blank_record": "blank_record_producer",
}
OUTPUTS = {
    "worker_clock": "clock", "worker_decisions": "decisions",
    "task_lock": "four/task_lock", "ack_append": "four/ack_append",
    "log_append": "four/log_append", "ingress_flush_update": "four/ingress_flush_update",
    "shell_program": "shell", "journal_record_capacity": "record_capacity",
    "journal_byte_extent": "byte_extent", "journal_append_line_break": "line_break",
    "journal_blank_record": "blank_record",
}
need, read, identity, put, jb = io.need, io.read, io.identity, io.put, io.jb


def python_inputs(names):
    """Capture project imports that historical source-map functions omit."""
    names, observed = set(names), {}
    pending = [name for name in names if name.endswith(".py")]
    while pending:
        name = pending.pop()
        if name in observed:
            continue
        raw = read(ROOT / name)[0]
        observed[name] = raw
        package = name.removesuffix(".py").split("/")[:-1]
        modules = []
        for node in ast.walk(ast.parse(raw, filename=name)):
            if isinstance(node, ast.Import):
                modules.extend(alias.name.split(".") for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = package[:len(package) - node.level + 1] if node.level else []
                base = base + (node.module.split(".") if node.module else [])
                modules.append(base)
                modules.extend(base + alias.name.split(".") for alias in node.names
                               if alias.name != "*")
        for module in modules:
            if not module or module[0] != "hia":
                continue
            candidates = ["/".join(module) + ".py"]
            candidates.extend("/".join(module[:index]) + "/__init__.py"
                              for index in range(1, len(module) + 1))
            for candidate in candidates:
                if (ROOT / candidate).is_file() and candidate not in names:
                    names.add(candidate)
                    pending.append(candidate)
    return names, observed


def inputs():
    raw = read(ROOT / ROSTER)[0]
    need(identity(raw)["sha256"] == ROSTER_SHA256, "exact successor input contract differs")
    value = json.loads(raw)
    need(value["schema"] == "trnm.worker-dual-architecture-profile-inputs.v1"
         and value["predecessor_commit"] == history.PREDECESSOR
         and set(value["profiles"]) == set(OUTPUTS), "complete original profile roster differs")
    names = {name for row in value["profiles"].values() for name in row["source_roster"]}
    names.update(value["support"])
    names.update((ROSTER, HERE + "rebind.py", HERE + "CONTRACT.md"))
    leaf = json.loads(read(ROOT / "hia/tests/worker_shell_integration_inverse.json")[0])
    names.update(leaf["sources"])
    names.update(leaf["support"])
    component = json.loads(read(ROOT / "hia/components.json")[0])
    for name, included in component["includes"].items():
        names.add("hia/" + name)
        names.update("hia/" + row["source"] for row in included)
    need(not any(name.startswith(CURRENT) for name in names),
         "active publication cannot be its own source input")
    names.update(registry.SOURCES)
    names, imported = python_inputs(names)
    captured = {name: read(ROOT / name) for name in sorted(names)}
    need(all(captured[name][0] == raw for name, raw in imported.items()),
         "project import source changed while its closure was captured")
    retained = history.contract()
    value["registry_current_source_proof"] = registry.verify_retained(
        ROOT, captured, retained, kind="x64")
    previous = {name: history.inverse(name, captured[name][0], retained)
                for name in retained["sources"]}
    return value, captured, previous


def original_command(output, name, module, root, environment, extra=()):
    argv = [sys.executable, "-B", "-m", module, "--output", str(output / name), *extra]
    completed = subprocess.run(argv, cwd=root, env=environment, capture_output=True, timeout=2400)
    put(output / (name + ".stdout.raw"), completed.stdout, 0o600)
    put(output / (name + ".stderr.raw"), completed.stderr, 0o600)
    row = {"argv": argv, "cwd": str(root), "returncode": completed.returncode,
           "stdout": identity(completed.stdout), "stderr": identity(completed.stderr)}
    put(output / (name + ".command.json"), jb(row), 0o600)
    need(completed.returncode == 0, "original native producer failed: " + name)
    return row


def source_block(sources):
    lines = ["pub const SOURCES: &[(&str, usize, &str)] = &["]
    for name, value in sorted(sources.items()):
        lines.append('    (' + json.dumps(name) + ", " + str(value["bytes"])
                     + ', "' + value["sha256"] + '"),')
    return ("\n".join(lines + ["];"]) + "\n").encode()


def basic_binding(original, before, before_raw, current, current_raw):
    old = source_block(before["sources"])
    need(original.endswith(old), "complete original typed source table differs")
    prefix = original[:-len(old)]
    for name, kind, old_value, new_value in (
        ("MANIFEST_SHA256", "&str", json.dumps(identity(before_raw)["sha256"]),
         json.dumps(identity(current_raw)["sha256"])),
        ("MANIFEST_BYTES", "usize", str(len(before_raw)), str(len(current_raw))),
    ):
        token = ("pub const " + name + ": " + kind + " = " + old_value + ";").encode()
        need(prefix.count(token) == 1, "exact original typed manifest constant differs: " + name)
        replacement = ("pub const " + name + ": " + kind + " = " + new_value + ";").encode()
        prefix = prefix.replace(token, replacement, 1)
    return prefix + source_block(current["sources"])


def typed_binding(profile, template, before, before_raw, current, current_raw):
    if profile in ("task_lock", "ack_append", "log_append", "ingress_flush_update"):
        module = importlib.import_module("hia.platform.worker_profiles_successor_v6." + profile)
        encode = (lambda value, raw: module.binding_bytes(value)) if profile == "ingress_flush_update" else module.rust_binding
        need(encode(before, before_raw) == template, "original generated binding differs: " + profile)
        return encode(current, current_raw)
    need(basic_binding(template, before, before_raw, before, before_raw) == template,
         "original typed manifest roundtrip differs")
    return basic_binding(template, before, before_raw, current, current_raw)


def build(output, compiler, toolchain, workers=3):
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "actual native Linux x86_64 production required")
    output, compiler, toolchain = (Path(p).absolute() for p in (output, compiler, toolchain))
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         "fresh external successor output required")
    need(identity(read(compiler)[0]) == {"bytes": 673903, "sha256": COMPILER},
         "exact sealed native compiler required")
    need(subprocess.check_output(["git", "-C", str(toolchain), "rev-parse", "HEAD"]).decode().strip() == TOOLCHAIN,
         "exact f33d toolchain required")
    output.mkdir(parents=True, mode=0o700)
    result = {"schema": "trnm.worker-dual-architecture-x64-publication.v1", "status": "FAIL",
              "whole_worker_qualified": False, "ordinary_worker_executed": False}
    commands = {}
    try:
        subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True)
        contract, captured, previous = inputs()
        put(output / "registry-current-source-proof.json",
            jb(contract["registry_current_source_proof"]), 0o600)
        physical = {name: identity(raw) for name, (raw, _) in captured.items()}
        put(output / "physical-inputs.json", jb({name: pin for name, (_, pin) in captured.items()}), 0o600)
        view = output / "source"
        for name, (raw, pin) in captured.items():
            put(view / name, previous.get(name, raw), pin["mode"])
        subprocess.run(["git", "init", "-q", "-b", "feature/chain-hia-native"], cwd=view, check=True)
        subprocess.run(["git", "remote", "add", "origin",
                        "https://github.com/TrillionniumFoundation/Trillionnium-Chain"], cwd=view, check=True)
        need(all(read(view / name)[0] == captured[name][0] for name in registry.PATHS),
             "native production requires actual current registry and collection bytes")
        env = dict(os.environ, PYTHONPATH=str(view), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                   HIA_NATIVE_COMPILER=str(compiler), HIA_NATIVE_COMPILER_SHA256=COMPILER,
                   HIA_TOOLCHAIN_ROOT=str(toolchain))
        produced = output / "produced"
        produced.mkdir()
        failures = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(original_command, produced, name,
                       "hia.platform.worker_profiles_successor_v6." + module, view, env): name
                       for name, module in JOBS.items()}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    commands[name] = future.result()
                    print("original producer passed:", name, flush=True)
                except Exception as error:
                    failures[name] = repr(error)
                    recorded = produced / (name + ".command.json")
                    if recorded.is_file():
                        commands[name] = json.loads(read(recorded)[0])
                    print("original producer failed:", name, flush=True)
        need(not failures, "original native producers failed: " + repr(failures))
        need(all(read(view / name) == (previous.get(name, raw),
                 {**pin, **identity(previous.get(name, raw))})
                 for name, (raw, pin) in captured.items()), "private original source view changed")
        four = json.loads(read(produced / "four/result.json")[0])
        need(four["status"] == "PASS" and four["source_unchanged"]
             and four["standalone_and_log_shared_ack_byte_equal"], "real shared Ack/Log qualification failed")
        publication = output / "publication"
        files, manifests = {}, {}
        ordered = [name for name in sorted(OUTPUTS) if name != "log_append"] + ["log_append"]
        for profile in ordered:
            specification = contract["profiles"][profile]
            directory = produced / OUTPUTS[profile]
            before_raw = read(directory / specification["manifest"])[0]
            before = json.loads(before_raw)
            expected = {name: identity(previous.get(name, captured[name][0]))
                        for name in specification["source_roster"]}
            need(before["sources"] == expected, "complete original generated source map differs: " + profile)
            encoded = read(directory / specification["archive"])[0]
            need(identity(bytes.fromhex(encoded.decode())) == before["archive"] == specification["archive_identity"],
                 "real rebuilt archive differs from original carrier: " + profile)
            for name, value in specification.get("native_identity", {}).items():
                need(before[name] == value, "original native member identity changed: " + profile + ":" + name)
            current = copy.deepcopy(before)
            current["sources"] = physical
            current["current_source_binding"] = {
                "schema": "trnm.worker-profile-arm-source-successor.v1",
                "registry_current_source_binding": registry.binding(physical),
                "inverse_contract": {"path": history.CONTRACT,
                                     **identity(captured[history.CONTRACT][0])},
                "native_producer_manifest": identity(before_raw),
                "original_source_map": identity(jb(before["sources"])),
                "current_inputs": identity(jb(physical)),
                "original_reader_assertions_changed": False,
                "all_native_archive_bytes_unchanged": True,
                "historical_result_is_current_worker_qualification": False,
            }
            if profile == "log_append":
                ack = current["shared_ack"]
                ack["manifest"] = identity(files[CURRENT + "ack_append_source.json"])
                ack["binding_files"] = {
                    name: identity(files[CURRENT + name]) for name in ack["binding_files"]}
                ack["source_inputs"] = len(physical)
                need(ack["archive"] == manifests["ack_append"]["archive"],
                     "shared Ack archive identity differs")
            current_raw = jb(current)
            binding = typed_binding(profile, read(directory / specification["binding"])[0],
                                    before, before_raw, current, current_raw)
            for name, data in ((specification["manifest"], current_raw),
                               (specification["binding"], binding),
                               (specification["archive"], encoded)):
                files[CURRENT + name] = data
            if profile in ("task_lock", "ack_append"):
                name = profile + "_sections.ld"
                script = read(directory / name)[0]
                need({k: v for k, v in current["linker_script"].items() if k != "path"} == identity(script),
                     "exact native linker script differs")
                files[CURRENT + name] = script
            manifests[profile] = current
        # These three original producers already accept the exact current caller
        # independently; no historical source projection is applied to them.
        live_env = dict(env, PYTHONPATH=str(ROOT))
        additional = (
            ("leaf", "hia.platform.worker_shell_leaf_v1.static_build",
             BOUNDARY_NATIVE + "shell_leaf_v1/", "shell_leaf", ()),
            ("framing", "hia.platform.worker_journal_read_framing.static_build",
             BOUNDARY_NATIVE, "journal_read_framing", ()),
            ("pipe", "hia.platform.worker_pipe_borrowed_v1.static_build",
             WORKER_NATIVE, "worker_pipe_drain",
             ("--source-root", str(ROOT), "--compiler", str(compiler))),
        )
        for job, module, destination, stem, extra in additional:
            commands[job] = original_command(produced, job, module, ROOT, live_env, extra)
            manifest_raw = read(produced / job / (stem + "_manifest.json"))[0]
            manifest = json.loads(manifest_raw)
            sources = manifest["source_map"] if job == "pipe" else manifest["sources"]
            for name, expected in sources.items():
                raw, pin = read(ROOT / name)
                need((pin if "mode" in expected else identity(raw)) == expected,
                     "current independent carrier input differs: " + job + ":" + name)
            encoded = read(produced / job / (stem + "_archive.hex"))[0]
            prior = read(ROOT / destination / (stem + "_archive.hex"))[0]
            need(encoded == prior, "real independent carrier machine bytes changed: " + job)
            for suffix in ("_manifest.json", "_binding.rs", "_archive.hex"):
                name = stem + suffix
                files[destination + name] = read(produced / job / name)[0]
        need(all(read(ROOT / name) == item for name, item in captured.items()),
             "physical current inputs changed during publication")
        for name, raw in sorted(files.items()):
            put(publication / name, raw)
        need(all(read(publication / name)[0] == raw for name, raw in files.items()),
             "complete staged publication readback differs")
        result.update(status="FOURTEEN_X64_CARRIERS_REBUILT_AND_BOUND",
                      files={name: identity(raw) for name, raw in sorted(files.items())},
                      source_count=len(physical), profiles=sorted(manifests),
                      inverse_contract=identity(captured[history.CONTRACT][0]),
                      registry_current_source_binding=registry.binding(physical),
                      actual_registry_guard=identity(read(output / "registry-current-source-proof.json")[0]),
                      current_registry_and_collection_native_inputs=True,
                      source_bytes_and_modes_unchanged=True, native_archives_byte_identical=True,
                      actual_shared_ack_log_qualification_passed=True,
                      native_host={"system": platform.system(), "machine": platform.machine()})
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["commands"] = commands
        put(output / "result.json", jb(result), 0o600)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--toolchain-root", required=True, type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.compiler, args.toolchain_root, args.workers), sort_keys=True))
