#!/usr/bin/env python3
"""Finite, read-only C/donor qualification of the original source carrier v3.

Runs the reviewed original runtime formatter, 24 controls, qualifier and lint.
Does not qualify a Worker, Node, model, consensus, or legacy FILES consumer.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback

C_HEAD = "384220a665ef27bd830a0e873829c550fefea9b0"
B_HEAD = "4fc999640173c949c2bacf8e6544b8982c9047bb"
DONOR_HEAD = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
PRODUCER = "scripts/distributed_source_carrier_v3.py"
RUNTIME = "scripts/source_carrier_v3/runtime.rs"
CONTROLS = "scripts/ci/test_distributed_source_carrier_v3.py"
FROZEN = "hia/platform/node_init_cleanup_v1/"
COMMON_KEYS = {"home", "cargo_home", "rust_bin", "hia_compiler", "hia_toolchain_root"}
# Existing installed tools, independently observed and byte-identical to A's tool
# receipt. Only these two exact identities admit their existing second hard link.
REVIEWED_TOOL_HARD_LINKS = {
    "rustfmt": {"bytes": 5295560, "sha256": "56b31ad3ec8fe0277a2884a189e243b8f04e9b48e5fd22e547c1516c5f8fd34c",
                "mode": 0o755, "nlink": 2},
    "clippy-driver": {"bytes": 20339280, "sha256": "81bd985ee50d78e9d8c5810f6ca836614d1bf95e0e8142f1ec5f42eb250ed729",
                      "mode": 0o755, "nlink": 2},
}
PINS = {
    PRODUCER: (23339, "f2b00cfe129a34876a2b68c978e2b269e7e78c059a3c62bbecdb09f5ddbcc57d"),
    RUNTIME: (6636, "90942486d1742245e342333ce0e98e81e761c1226a2277c25e5694a623335067"),
    CONTROLS: (18078, "a04a7d632ec4f383eec6341f3fcb2c1e2dbeffa6d44567254b603746ca2116ed"),
    "scripts/ci/check_distributed_source_carrier_v3.sh":
        (2744, "1f2342bd044136c18645086fee5300ef31444fe1fc1c9b6da1a20b3ed094ce29"),
    "scripts/refresh_distributed_source_inventory.py":
        (30800, "2d7cebbd939abecb39e4ba5754aec5612f7c760a4308388324f111875330de1d"),
    FROZEN + "qualification_common.py":
        (39024, "b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f"),
    FROZEN + "node_init_elf.py":
        (18950, "7c4b12c8e2d69a1f858767df996d0629db0799503d53278f7e22628474516bb9"),
    FROZEN + "store_original.py":
        (3154, "69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962"),
    "scripts/project-preflight.sh":
        (242, "08645a9c6c8ab5cd9a92aa24e1c19fb71e7330d28e379b805d8e3f81ce8ede1f"),
    "scripts/ci/project_boundary.py":
        (12796, "e16f2f7de5f774417ab8832c867e340e7def58a4e4b04421eed6de713e03b85c"),
    "trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs":
        (40892, "af4a990f832df6f9e18ea433b7b35f4741ab7839a32b88e978eafab825254ed2"),
    "trillionnium/crates/trnm-data-availability/src/bin/cell_bep52/mod.rs":
        (19538, "ad279046c45572e447c9f4768e35a1b45d739bff4057cb685c8db0a50c4c62db"),
    "trillionnium/crates/trnm-data-availability/tests/cell_bep52_release_cli.rs":
        (30536, "2b3caf914d4058463b7f2ef9c62adca89c75d19526d1de42b9207bd5cee111c6"),
}
METHODS = (
    "NativeCarrierTests.test_actual_native_manifest_and_every_payload_byte_and_mode",
    "NativeCarrierTests.test_binary_embeds_original_bytes_after_input_changes",
    "NativeCarrierTests.test_wrong_manifest_fails_before_creating_output",
    "NativeCarrierTests.test_existing_destination_is_never_overwritten",
    "NativeCarrierTests.test_symlink_parent_and_relative_destination_are_refused",
    "NativeCarrierTests.test_independent_readback_rejects_changed_payload",
    "NativeCarrierTests.test_independent_readback_rejects_noncanonical_output_mode",
    "NativeCarrierTests.test_independent_readback_rejects_extra_file",
    "NativeCarrierTests.test_independent_readback_rejects_hard_link",
    "NativeCarrierTests.test_independent_readback_rejects_symlink",
    "NativeCarrierTests.test_independent_readback_rejects_false_manifest",
    "NativeCarrierTests.test_native_invalid_inventory_is_refused_before_output_creation",
    "SourceBindingTests.test_source_capture_binds_real_committed_bytes",
    "SourceBindingTests.test_current_roster_follows_new_git_sources_without_old_manifest_rebinding",
    "SourceBindingTests.test_dirty_source_and_wrong_commit_are_refused",
    "SourceBindingTests.test_untracked_file_is_refused",
    "SourceBindingTests.test_assume_unchanged_does_not_hide_different_actual_bytes",
    "SourceBindingTests.test_foreign_repository_is_refused",
    "SourceBindingTests.test_noncanonical_legacy_path_cannot_enter_a_new_carrier",
    "SourceBindingTests.test_duplicate_json_and_nonfinite_json_are_refused",
    "SourceBindingTests.test_real_legacy_script_keeps_its_original_frozen_identity",
    "SourceBindingTests.test_failed_command_retains_original_exit_status_and_both_streams",
    "SourceBindingTests.test_timed_out_command_retains_partial_raw_output_as_failure",
    "SourceBindingTests.test_ci_admission_refuses_the_wrong_head_before_tool_install_or_checkout",
)
STAGES = (
    "01-preflight", "02-current-paths", "03-donor-paths", "04-runtime-format",
    "05-original-24-controls", "06-native-qualification", "07-runtime-clippy",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, value):
    with path.open("xb") as stream:
        stream.write(encode(value))


def file_identity(path, *, single_link=True, include_stat=False):
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "Noncanonical input file: " + str(path))
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and (not single_link or before.st_nlink == 1)
                and not before.st_mode & 0o7000, "Nonordinary input file: " + str(path))
        digest, total = hashlib.sha256(), 0
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
            total += len(block)
        after = os.fstat(stream.fileno())
    stable = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                        s.st_mtime_ns, s.st_ctime_ns)
    require(stable(before) == stable(after) and total == before.st_size,
            "File changed during read: " + str(path))
    result = {"bytes": total, "sha256": digest.hexdigest()}
    if include_stat:
        result.update(device=before.st_dev, inode=before.st_ino,
                      mode=stat.S_IMODE(before.st_mode), nlink=before.st_nlink)
    return result


def directory(path):
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
            "Canonical existing directory required: " + str(path))
    return path


def disjoint(left, right):
    return left != right and left not in right.parents and right not in left.parents


def verify_pins(root):
    observed = {}
    for name, (size, digest) in PINS.items():
        observed[name] = file_identity(root / name)
        require(observed[name] == {"bytes": size, "sha256": digest},
                "Reviewed source pin differs: " + name)
    return observed


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "Cannot load reviewed module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve(strict=True) == path, "Imported module root differs")
    return module


def environment(root, out, settings):
    inherited = dict(os.environ)
    blocked = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTDOCFLAGS",
               "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
               "RUSTC_BOOTSTRAP", "RUSTDOC", "RUST_TARGET_PATH", "LD_PRELOAD", "LD_AUDIT"}
    forbidden = sorted(name for name in inherited if (
        name in blocked or name.startswith("CARGO_PROFILE_")
        or (name.startswith("CARGO_TARGET_") and name != "CARGO_TARGET_DIR")
        or (name.startswith("CARGO_BUILD_") and name != "CARGO_BUILD_JOBS")))
    rust = Path(settings["rust_bin"])
    admission = {"inherited_names": sorted(inherited), "forbidden_names": forbidden,
                 "empty_overrides_refused": True, "uses_original_default_whitelist": True,
                 "actual_loader_override_admitted": inherited.get("LD_LIBRARY_PATH")
                 in (None, "", str(rust.parent / "lib"))}
    save(out / "input-environment-admission.json", admission)
    require(not forbidden, "Disallowed inherited compilation override: " + ", ".join(forbidden))
    require(admission["actual_loader_override_admitted"], "Unexpected inherited native loader override")
    require(set(settings) == COMMON_KEYS, "Exactly the original five common settings are required")
    sys.path.insert(0, str(root / FROZEN))
    try:
        common = load_module("_carrier_original_common", root / FROZEN / "qualification_common.py")
    finally:
        sys.path.pop(0)
    for name in ("node_init_elf", "store_original"):
        require(Path(sys.modules[name].__file__).resolve(strict=True) == root / FROZEN / (name + ".py"),
                "Original environment imported another helper: " + name)
    env = common.environment(settings, out, "default")
    env.update(TRNM_CARRIER_RUSTC=str(rust / "rustc"), PYTHONNOUSERSITE="1",
               PYTHONUNBUFFERED="1", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="protocol.allow", GIT_CONFIG_VALUE_0="never")
    # Original carrier helpers sometimes inherit os.environ rather than an explicit argument.
    # This process and every child therefore receive the same recorded, owned whitelist.
    os.environ.clear()
    os.environ.update(env)
    for key in ("TMPDIR", "CARGO_TARGET_DIR"):
        Path(env[key]).mkdir(parents=True, exist_ok=False)
    save(out / "environment.json", env)
    return env


def cargo_configs(roots, cargo_home):
    # No Cargo command runs here. Record all lookup candidates for the actual cwd roots
    # nonetheless; a present configuration requires separate review rather than removal.
    names = {folder / ".cargo" / name for root in roots for folder in (root, *root.parents)
             for name in ("config", "config.toml")}
    names.update(cargo_home / name for name in ("config", "config.toml"))
    rows = {}
    for path in sorted(names):
        try:
            if path.resolve() != path or path.is_symlink():
                row = {"state": "linked_or_noncanonical"}
            elif not path.exists():
                row = {"state": "absent"}
            elif not path.is_file():
                row = {"state": "nonregular"}
            else:
                row = {"state": "present", **file_identity(path)}
        except OSError as error:
            row = {"state": "unreadable", "error_type": type(error).__name__, "errno": error.errno}
        rows[str(path)] = row
    return rows


def tool_snapshot(rust, env):
    paths = {name: rust / name for name in ("rustc", "rustfmt", "clippy-driver")}
    paths.update(python=Path(sys.executable).resolve(strict=True), git=Path("/usr/bin/git"),
                 bash=Path("/usr/bin/bash"))
    resolved_python = shutil.which("python3", path=env["PATH"])
    require(resolved_python and Path(resolved_python).resolve(strict=True) == paths["python"],
            "Original preflight's python3 resolves to another interpreter")
    rows = {}
    for name, path in paths.items():
        observed = file_identity(path, single_link=name not in REVIEWED_TOOL_HARD_LINKS, include_stat=True)
        if name in REVIEWED_TOOL_HARD_LINKS:
            pin = REVIEWED_TOOL_HARD_LINKS[name]
            require({key: observed[key] for key in pin} == pin,
                    "Reviewed installed hard-link tool differs: " + name)
        rows[name] = {"path": str(path), **observed}
    for name in ("rg", "cc"):
        resolved = shutil.which(name, path=env["PATH"])
        if resolved is None:
            rows[name] = {"state": "absent"}
        else:
            actual = Path(resolved).resolve(strict=True)
            rows[name] = {"path": str(actual), **file_identity(actual, include_stat=True)}
    return rows


def git(root, env, *args):
    return subprocess.check_output(
        ["/usr/bin/git", "--no-optional-locks", "--no-replace-objects", *args],
        cwd=root, env=env, timeout=90)


def git_snapshot(carrier, roots, env, out, label):
    result = {}
    for domain, root in roots.items():
        commit = C_HEAD if domain == "current" else DONOR_HEAD
        context = carrier.repository_context(root, commit)
        stage = git(root, env, "ls-files", "--stage", "-z")
        flags = git(root, env, "ls-files", "-v", "-z")
        entries = {}
        for record in stage.split(b"\0"):
            if record:
                metadata, raw_name = record.split(b"\t", 1)
                mode, blob, index_stage = metadata.decode().split()
                name = raw_name.decode("utf-8")
                require(index_stage == "0" and name not in entries, "Non-stage-0 or duplicate index entry")
                entries[name] = {"mode": mode, "blob": blob}
        tree = carrier.git_tree(root, commit)
        require(entries == {name: {"mode": row["mode"], "blob": row["blob"]}
                            for name, row in tree.items()}, "Semantic index differs from exact HEAD tree")
        index_path = Path(git(root, env, "rev-parse", "--git-path", "index").decode().strip())
        if not index_path.is_absolute():
            index_path = root / index_path
        raw_identity = file_identity(index_path.resolve(strict=True))
        for suffix, raw in (("stage.z", stage), ("flags.z", flags)):
            (out / (domain + ".index." + label + "." + suffix)).write_bytes(raw)
        result[domain] = {"root": str(root), **context,
                          "branch": git(root, env, "branch", "--show-current").decode().strip(),
                          "origin": git(root, env, "remote", "get-url", "origin").decode().strip(),
                          "index_entries": len(entries), "semantic_index": identity(stage),
                          "index_flags": identity(flags), "raw_index": raw_identity,
                          "clean": True}
    require(git(roots["current"], env, "rev-parse", "HEAD^").decode().strip() == B_HEAD,
            "C is not the reviewed direct child of B")
    return result


def conserved_git(before, after):
    # Git may refresh stat-cache metadata in its raw index. Identity of every stage-0
    # path/blob/mode, index flags, HEAD/tree/branch/origin and clean state must remain exact.
    return {key: {k: v for k, v in row.items() if k != "raw_index"} for key, row in before.items()} == {
        key: {k: v for k, v in row.items() if k != "raw_index"} for key, row in after.items()}


def snapshot(carrier, roots, paths):
    return {domain: carrier.capture(root, C_HEAD if domain == "current" else DONOR_HEAD,
                                    domain, paths[domain]) for domain, root in roots.items()}


def source_receipt(roots, snapshots):
    return {"schema": "trnm.audit.source-carrier-inputs.v1",
            "roots": {name: str(root) for name, root in roots.items()}, "snapshots": snapshots}


def run_stage(out, stages, name, argv, cwd, env, timeout):
    require(name in STAGES and name not in [row["name"] for row in stages], "Unapproved or duplicate stage")
    destination = out / "stages" / name
    destination.mkdir(parents=True, exist_ok=False)
    row = {"name": name, "argv": [str(word) for word in argv], "cwd": str(cwd),
           "timeout_seconds": timeout, "environment_sha256": identity(encode(env))["sha256"],
           "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "status": "FAIL", "returncode": None, "timed_out": False}
    begin = time.monotonic()
    process = None

    def stop_group():
        if process is None or process.poll() is not None:
            return
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()

    try:
        with (destination / "stdout").open("xb") as stdout, (destination / "stderr").open("xb") as stderr:
            process = subprocess.Popen(row["argv"], cwd=cwd, env=env, stdout=stdout,
                                       stderr=stderr, start_new_session=True)
            try:
                row["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                stop_group()
                row["returncode"] = process.returncode
            row["status"] = "PASS" if row["returncode"] == 0 and not row["timed_out"] else "FAIL"
    except BaseException as error:
        row["failure"] = repr(error)
        stop_group()
        if process is not None:
            row["returncode"] = process.returncode
        raise
    finally:
        row["duration_seconds"] = round(time.monotonic() - begin, 6)
        for name_ in ("stdout", "stderr"):
            path = destination / name_
            if path.exists():
                row[name_] = {"path": path.relative_to(out).as_posix(), **file_identity(path)}
        save(destination / "command.json", row)
        stages.append(row)
        print(json.dumps({"stage": name, "status": row["status"],
                          "duration_seconds": row["duration_seconds"]}), flush=True)
    require(row["status"] == "PASS", name + " failed; original outputs retained")
    return (destination / "stdout").read_bytes(), (destination / "stderr").read_bytes()


def validate_controls(source, stdout, stderr):
    parsed = ast.parse(source)
    observed = sorted(cls.name + "." + method.name for cls in parsed.body if isinstance(cls, ast.ClassDef)
                      for method in cls.body if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"))
    require(observed == sorted(METHODS) and len(set(METHODS)) == 24, "Original control source roster differs")
    text = stderr.decode("utf-8")
    matches = re.findall(r"(?m)^(test_\w+) \(__main__\.(\w+)(?:\.\1)?\) \.\.\. ok$", text)
    actual = [cls + "." + method for method, cls in matches]
    all_test_lines = re.findall(r"(?m)^test_.*$", text)
    require(len(actual) == len(all_test_lines) == 24 and sorted(actual) == sorted(METHODS),
            "Exactly the original 24 named methods must each report ok")
    match = re.search(r"(?m)^Ran 24 tests in ([0-9.]+)s\n\nOK\s*\Z", text)
    require(match is not None, "Control summary differs, or skips/failures were reported")
    return {"schema": "trnm.audit.carrier-control-result.v1", "status": "PASS",
            "source": CONTROLS, "methods": actual, "passed": 24, "failed": 0,
            "errors": 0, "skipped": 0, "reported_seconds": float(match[1]),
            "stdout": identity(stdout), "stderr": identity(stderr)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--settings-json", required=True, type=Path)
    args = parser.parse_args()
    require(args.expected_head == C_HEAD, "Only the reviewed new C commit is admitted")
    roots = {"current": directory(args.root), "frozen_hia_donor": directory(args.donor)}
    require(disjoint(*roots.values()), "Current and donor roots must be separate")
    out = args.out
    require(out.is_absolute() and out.parent.resolve(strict=True) == out.parent
            and not out.exists() and not out.is_symlink()
            and all(disjoint(out, root) for root in roots.values()), "Fresh external output required")
    out.mkdir(mode=0o700)
    stages, errors = [], []
    summary = {"schema": "trnm.audit.carrier-final-controller.v1", "status": "FAIL",
               "source_commit": C_HEAD, "donor_commit": DONOR_HEAD,
               "expected_stage_names": list(STAGES), "stages": stages,
               "expected_method_count": 24, "runtime_edition": 2024,
               "legacy_files_consumers_migrated": False, "current_worker_or_node_qualified": False,
               "whole_chain_native": False, "production_activation": False,
               "research_workflow_executed": False, "failure_outputs_preserved": True}
    carrier = env = before = before_git = before_tools = before_configs = paths = None
    publication_before = None
    settings = None
    try:
        controller_path = Path(__file__).resolve(strict=True)
        summary["controller"] = {"path": str(controller_path), **file_identity(controller_path)}
        (out / "controller.py").write_bytes(controller_path.read_bytes())
        raw_settings = args.settings_json.read_bytes()
        summary["settings_input"] = {"path": str(args.settings_json), **file_identity(args.settings_json)}
        (out / "settings.json").write_bytes(raw_settings)
        settings = json.loads(raw_settings)
        require(set(settings) == COMMON_KEYS, "Only the five common environment keys are admitted")
        rust = directory(Path(settings["rust_bin"]))
        require(args.rustc == rust / "rustc", "Rust compiler differs from common settings")
        save(out / "reviewed-source-pins.json", verify_pins(args.root))
        env = environment(args.root, out, settings)
        before_configs = cargo_configs((*roots.values(), out, out / "qualification"), Path(settings["cargo_home"]))
        save(out / "cargo-configurations.before.json", before_configs)
        require(all(value == {"state": "absent"} for value in before_configs.values()),
                "Present Cargo configuration needs exact review; no configuration is currently approved")
        before_tools = tool_snapshot(rust, env)
        save(out / "tools.before.json", before_tools)
        carrier = load_module("_carrier_actual_current", args.root / PRODUCER)
        require(carrier.ROOT == args.root and carrier.DONOR == DONOR_HEAD, "Actual carrier roots differ")
        before_git = git_snapshot(carrier, roots, env, out, "before")
        save(out / "git.before.json", before_git)
        python = before_tools["python"]["path"]
        raw, _ = run_stage(out, stages, STAGES[0], [before_tools["bash"]["path"],
                            "scripts/project-preflight.sh", "--audit"], args.root, env, 120)
        preflight = json.loads(raw)
        require(preflight.get("result") == "PASS" and preflight.get("packages") == 29
                and preflight.get("mode") == "--audit", "Original preflight result differs")
        paths = {}
        for name, domain in zip(STAGES[1:3], carrier.DOMAINS):
            commit = C_HEAD if domain == "current" else DONOR_HEAD
            raw, _ = run_stage(out, stages, name, [python, "-B", args.root / PRODUCER, "paths",
                                "--repository", roots[domain], "--commit", commit, "--domain", domain],
                               args.root, env, 120)
            printed = raw.decode().splitlines()
            require(printed and all(item.startswith("/") for item in printed), "Empty or malformed original path roster")
            selected = [item[1:] for item in printed]
            require(selected == sorted(set(selected))
                    and selected == carrier.selected_paths(roots[domain], commit, domain),
                    "Original source roster output differs")
            paths[domain] = selected
        require(set(PINS) <= set(paths["current"]), "Reviewed controls or new CLI source absent from carrier")
        before = snapshot(carrier, roots, paths)
        save(out / "actual-inputs.before.json", source_receipt(roots, before))
        summary["actual_source_counts"] = {name: len(value["records"]) for name, value in before.items()}
        summary["actual_payload_bytes"] = sum(row["bytes"] for value in before.values() for row in value["records"])
        # Confirm the fixed method roster before permitting any native compile.
        parsed = ast.parse((args.root / CONTROLS).read_bytes())
        methods = sorted(cls.name + "." + method.name for cls in parsed.body if isinstance(cls, ast.ClassDef)
                         for method in cls.body if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"))
        require(methods == sorted(METHODS), "Original source method roster differs")
        save(out / "control-roster.json", {"source": CONTROLS, "methods": methods, "count": len(methods)})
        run_stage(out, stages, STAGES[3], [rust / "rustfmt", "--edition", "2024", "--check", RUNTIME],
                  args.root, env, 120)
        require(tool_snapshot(rust, env) == before_tools, "Tool identity changed before control builds")
        stdout, stderr = run_stage(out, stages, STAGES[4], [python, "-B", CONTROLS, "-v"],
                                   args.root, env, 1200)
        controls = validate_controls((args.root / CONTROLS).read_bytes(), stdout, stderr)
        save(out / "controls.result.json", controls)
        summary["control_methods_passed"] = controls["passed"]
        require(snapshot(carrier, roots, paths) == before, "Original controls changed a source domain")
        require(tool_snapshot(rust, env) == before_tools, "Tool identity changed before actual carrier build")
        qualification = out / "qualification"
        run_stage(out, stages, STAGES[5], [python, "-B", args.root / PRODUCER, "qualify", "--expected-head", C_HEAD,
                  "--donor", args.donor, "--rustc", args.rustc, "--output", qualification], args.root, env, 2400)
        result = carrier.decode((qualification / "result.json").read_bytes())
        manifest = carrier.decode((qualification / "manifest.json").read_bytes())
        require(result.get("status") == "NATIVE_SOURCE_CARRIER_V3_ROUNDTRIP_PASS"
                and result.get("source_unchanged") is True
                and result.get("original_donor_checks_preserved") is True
                and result.get("current_worker_or_node_qualified") is False
                and result.get("production_activation") is False, "Original qualifier did not fully pass")
        for label in ("before", "after"):
            require(carrier.decode((qualification / ("sources-" + label + ".json")).read_bytes()) == before,
                    "Actual qualifier used another source roster or identity")
        expected_records = sorted([row for value in before.values() for row in value["records"]],
                                  key=lambda row: row["domain"] + "/" + row["path"])
        require(manifest["records"] == expected_records
                and manifest["source_domains"] == {name: value["context"] for name, value in before.items()}
                and result["source_domains"] == manifest["source_domains"], "Actual manifest source identity differs")
        require(manifest["claims"] == {"separate_original_and_current_payloads": True,
                "frozen_manifest_rebound": False, "old_fingerprint_format_changed": False,
                "current_worker_or_node_qualified": False, "native_runtime_selected": False,
                "whole_chain_native": False, "production_activation": False}, "Carrier scope was promoted")
        readback = result["readback"]
        require(readback == {"files": len(expected_records), "bytes": summary["actual_payload_bytes"],
                "manifest_sha256": file_identity(qualification / "manifest.json")["sha256"],
                "all_bytes_and_modes_checked": True}, "Native independent readback receipt differs")
        require(result["binary"] == file_identity(qualification / "source_carrier_v3"), "Native binary identity differs")
        publication_before = {name: file_identity(qualification / name) for name in (
            "source_carrier_v3", "manifest.json", "inventory.rs", "result.json", "sources-before.json", "sources-after.json")}
        save(out / "publication.before.json", publication_before)
        require(tool_snapshot(rust, env) == before_tools, "Tool identity changed before scoped Clippy")
        lint_env = dict(env, TRNM_SOURCE_CARRIER_V3_INVENTORY=str(qualification / "inventory.rs"))
        save(out / "clippy-environment.json", lint_env)
        run_stage(out, stages, STAGES[6], [rust / "clippy-driver", "--edition=2024", "--crate-name",
                  "trnm_source_carrier_v3", "-D", "warnings", "--emit=metadata", RUNTIME,
                  "-o", out / "runtime.rmeta"], args.root, lint_env, 600)
        summary["qualifier_result"] = {"path": "qualification/result.json", **file_identity(qualification / "result.json")}
        summary["readback"] = readback
        summary["runtime_metadata"] = file_identity(out / "runtime.rmeta")
    except BaseException as error:
        errors.append({"phase": "execution", "error": repr(error)})
        (out / "failure.txt").write_text(traceback.format_exc())
    finally:
        # Preserve independent post-failure observations. A failed first guard must not
        # prevent recording whether another protected input also changed.
        checks = {}
        if carrier is not None and env is not None:
            try:
                after_git = git_snapshot(carrier, roots, env, out, "after")
                save(out / "git.after.json", after_git)
                checks["git_head_semantic_index_flags_clean_unchanged"] = (
                    before_git is not None and conserved_git(before_git, after_git))
            except BaseException as error:
                errors.append({"phase": "final-git-guard", "error": repr(error)})
        if carrier is not None and before is not None:
            try:
                after = snapshot(carrier, roots, paths)
                save(out / "actual-inputs.after.json", source_receipt(roots, after))
                checks["all_carrier_source_bytes_modes_and_commits_unchanged"] = after == before
            except BaseException as error:
                errors.append({"phase": "final-source-guard", "error": repr(error)})
        if settings is not None and env is not None:
            for label, action, previous in (
                ("tools", lambda: tool_snapshot(Path(settings["rust_bin"]), env), before_tools),
                ("cargo-configurations", lambda: cargo_configs((*roots.values(), out, out / "qualification"),
                                                                Path(settings["cargo_home"])), before_configs),
            ):
                try:
                    observed = action()
                    save(out / (label + ".after.json"), observed)
                    checks[label + "_unchanged"] = previous is not None and previous == observed
                except BaseException as error:
                    errors.append({"phase": "final-" + label + "-guard", "error": repr(error)})
        if publication_before is not None:
            try:
                after_publication = {name: file_identity(out / "qualification" / name) for name in publication_before}
                save(out / "publication.after.json", after_publication)
                checks["native_publication_unchanged"] = after_publication == publication_before
            except BaseException as error:
                errors.append({"phase": "final-publication-guard", "error": repr(error)})
        summary["guards"] = checks
        summary["errors"] = errors
        required_guards = {"git_head_semantic_index_flags_clean_unchanged",
                           "all_carrier_source_bytes_modes_and_commits_unchanged", "tools_unchanged",
                           "cargo-configurations_unchanged", "native_publication_unchanged"}
        complete = ([row["name"] for row in stages] == list(STAGES)
                    and all(row["status"] == "PASS" for row in stages)
                    and summary.get("control_methods_passed") == 24
                    and set(checks) == required_guards and all(checks.values()) and not errors)
        summary["completed_stages"] = len(stages)
        summary["passed_stages"] = sum(row["status"] == "PASS" for row in stages)
        summary["status"] = "PASS" if complete else "FAIL"
        save(out / "summary.json", summary)
        print(json.dumps({"status": summary["status"], "completed_stages": len(stages),
                          "methods_passed": summary.get("control_methods_passed", 0),
                          "output": str(out), "errors": errors}), flush=True)
    return 0 if summary["status"] == "PASS" else 1


if __name__ == "__main__":
    def interrupted(signum, _frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, interrupted)
    raise SystemExit(main())
