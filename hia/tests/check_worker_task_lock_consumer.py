"""Qualify the explicit TaskLock profile in the ordinary, complete Worker.

This retains the original Rust sources and test roster. It does not retire the
Worker, qualify allocator/panic equivalence, or activate a production profile.
Every invoked command retains its streams, outcome, and source observations.
"""
from __future__ import annotations

import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from hia.platform.auth_delta_candidate import run_signed_h1 as rust_tools
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_task_lock.build import identity, save, sources
from hia.platform.worker_task_lock.contract import PUBLIC, require
from hia.platform.worker_task_lock.static_build import inspect_static_consumer, rust_binding

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "trillionnium"
AGENT = WORKSPACE / "crates/trnm-worker-agent"
BOUNDARY = WORKSPACE / "crates/trnm-worker-task-state-boundary"
BASE = "906e6320803fc3218f0f3b87de4d1c714873b2c4"
BASE_RUST = "738781c06b435f19267409b39bbda6eefcc90ca3"
FEATURE = "worker-task-lock-candidate"
PROFILE = "TRNM_WORKER_TASK_LOCK_PROFILE"
PROFILES = ("default", "feature-unselected", "selfhost")
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")
ADDED_TESTS = {
    "flush_submission::native_task_lock::tests::" + name
    for name in (
        "native_and_original_owners_share_one_inode_lock",
        "native_guard_releases_during_caller_unwind",
        "native_failure_preserves_original_io_and_domain_errors",
        "actual_flush_consumer_observes_original_lock_contention",
        "actual_flush_error_drops_native_guard_before_return",
    )
}
ORIGINAL_IMPORTS = b"""    trim_boundary_audit_fillers, try_acquire_task_lock, AdapterExecResult, ProgressRecord,
    SubmissionRecord, WorkerEvent, RC_SKIPPED,
};

"""
CANDIDATE_IMPORTS = b"""    trim_boundary_audit_fillers, AdapterExecResult, ProgressRecord, SubmissionRecord, WorkerEvent,
    RC_SKIPPED,
};

// Keep the original main.rs owner byte-for-byte as the baseline oracle. Only
// this explicit build profile changes the real flush consumer's whole lock
// lifetime; an acquisition failure never retries through the Rust owner.
#[cfg(not(worker_task_lock_hia))]
use crate::try_acquire_task_lock;
#[cfg(worker_task_lock_hia)]
#[path = "native_task_lock.rs"]
mod native_task_lock;
#[cfg(worker_task_lock_hia)]
use native_task_lock::try_acquire_task_lock;

"""
ORIGINAL_ACK_IMPORT = b"    append_ack, append_event, append_progress, is_idempotent_duplicate_ok, is_task_acked,\n"
CANDIDATE_ACK_IMPORT = b"    append_event, append_progress, is_idempotent_duplicate_ok, is_task_acked,\n"
ACK_SELECTION = b"""// The selected complete Ack owner performs one clock/encode/append operation.
// The unchanged original remains the paired oracle; failures never retry it.
#[cfg(not(worker_ack_append_hia))]
use crate::append_ack;
#[cfg(worker_ack_append_hia)]
#[path = "native_ack_append.rs"]
mod native_ack_append;
#[cfg(worker_ack_append_hia)]
use native_ack_append::append_ack;

"""


LOG_ORIGINAL_IMPORTS = b"""use crate::{
    append_event, append_progress, is_idempotent_duplicate_ok, is_task_acked,
    load_ingress_snapshot, persisted_ack_hashes_for_task, run_adapter_with_retry_bounded,
    save_ingress_snapshot, should_execute_reveal, transition_request_status,
    trim_boundary_audit_fillers, AdapterExecResult, ProgressRecord, SubmissionRecord, WorkerEvent,
    RC_SKIPPED,
};

"""
LOG_CANDIDATE_PREFIX = b"""use crate::{
    is_idempotent_duplicate_ok, is_task_acked, load_ingress_snapshot,
    persisted_ack_hashes_for_task, run_adapter_with_retry_bounded, save_ingress_snapshot,
    should_execute_reveal, transition_request_status, trim_boundary_audit_fillers,
    AdapterExecResult, ProgressRecord, SubmissionRecord, WorkerEvent, RC_SKIPPED,
};

// Event and Progress retain the caller's timestamp and share the selected Ack
// append owner. The same branch tests also execute the original Rust imports.
#[cfg(not(worker_log_append_hia))]
use crate::{append_event, append_progress};
#[cfg(any(test, worker_log_append_hia))]
#[path = "native_log_append.rs"]
mod native_log_append;
#[cfg(worker_log_append_hia)]
use native_log_append::{append_event, append_progress};

"""


# These exact additions select the new update while retaining the complete
# original mutation loop. Inverting them must still recover the frozen blob.
INGRESS_ORIGINAL_IMPORTS = b"""    should_execute_reveal, transition_request_status, trim_boundary_audit_fillers,
    AdapterExecResult, ProgressRecord, SubmissionRecord, WorkerEvent, RC_SKIPPED,
"""
INGRESS_CANDIDATE_IMPORTS = b"""    should_execute_reveal, trim_boundary_audit_fillers, AdapterExecResult, ProgressRecord,
    SubmissionRecord, WorkerEvent, RC_SKIPPED,
"""
INGRESS_SELECTION = b"""// Select the existing pure HIA update without changing the snapshot read/CAS.
#[cfg(not(worker_ingress_flush_update_hia))]
use crate::transition_request_status;
#[cfg(worker_ingress_flush_update_hia)]
#[path = "native_ingress_flush_update.rs"]
mod native_ingress_flush_update;

"""
INGRESS_ORIGINAL_LOOP_PREFIX = b"""    if update_ingress {
        let mut ingress = load_ingress_snapshot(ingress_file)?;
        let mut changed = false;
"""
INGRESS_CANDIDATE_LOOP_PREFIX = b"    #[cfg(not(worker_ingress_flush_update_hia))]\n" + INGRESS_ORIGINAL_LOOP_PREFIX
INGRESS_NATIVE_LOOP = b"""    #[cfg(worker_ingress_flush_update_hia)]
    if update_ingress {
        let mut ingress = load_ingress_snapshot(ingress_file)?;
        if native_ingress_flush_update::update(
            &mut ingress,
            rec.task_id,
            ack_status,
            commit_tx_hash_for_ack.as_deref(),
            reveal_tx_hash_for_ack.as_deref(),
            reason_code,
        )? {
            save_ingress_snapshot(ingress_file, &ingress)?;
        }
    }

"""
INGRESS_ORIGINAL_HELPER = b"fn verifier_status_for_ack_status(ack_status: &str) -> &'static str {\n"
INGRESS_CANDIDATE_HELPER = b"#[cfg(any(test, not(worker_ingress_flush_update_hia)))]\n" + INGRESS_ORIGINAL_HELPER


def restore_ingress_selection(raw):
    for candidate, original in (
        (INGRESS_CANDIDATE_IMPORTS, INGRESS_ORIGINAL_IMPORTS),
        (INGRESS_SELECTION, b""),
        (INGRESS_CANDIDATE_LOOP_PREFIX, INGRESS_ORIGINAL_LOOP_PREFIX),
        (INGRESS_NATIVE_LOOP, b""),
        (INGRESS_CANDIDATE_HELPER, INGRESS_ORIGINAL_HELPER),
    ):
        require(raw.count(candidate) == 1, "Reviewed real flush ingress selection differs")
        raw = raw.replace(candidate, original, 1)
    return raw


def inventory():
    result = sources()
    for directory in (AGENT, BOUNDARY, WORKSPACE / "crates/trnm-types"):
        for path in directory.rglob("*"):
            require(not path.is_symlink(), "Linked Worker build input: " + str(path))
            if path.is_file() and "__pycache__" not in path.parts:
                result[path.relative_to(ROOT).as_posix()] = identity(path)
    for name in (
        "trillionnium/Cargo.toml", "hia/tests/check_worker_task_lock_consumer.py",
        "hia/platform/auth_delta_candidate/run_signed_h1.py",
        "scripts/ci/qualify_original_worker_display_cli.sh",
    ):
        result[name] = identity(ROOT / name)
    return dict(sorted(result.items()))


class Commands:
    def __init__(self, output):
        self.output = output
        self.expected = inventory()
        self.records = []
        save(output / "source-before.json", self.expected)

    def run(self, name, argv, *, env=None, cwd=ROOT, timeout=240, succeeds=True, keep_timeout=False):
        directory = self.output / "commands" / f"{len(self.records):03d}-{name}"
        directory.mkdir(parents=True, exist_ok=False)
        before = inventory()
        save(directory / "source-before.json", before)
        require(before == self.expected, "Worker qualification source changed before " + name)
        started = time.monotonic()
        argv = list(map(str, argv))
        code, timed_out, error = None, False, None
        stdout_path, stderr_path = directory / "stdout.raw", directory / "stderr.raw"
        try:
            with stdout_path.open("wb") as stdout_file, stderr_path.open("wb") as stderr_file:
                result = subprocess.run(argv, cwd=cwd, env=env, stdout=stdout_file,
                                        stderr=stderr_file, timeout=timeout)
            code = result.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
        except OSError as exc:
            error = repr(exc)
        finally:
            stdout, stderr = stdout_path.read_bytes(), stderr_path.read_bytes()
            after = inventory()
            save(directory / "source-after.json", after)
            record = {
                "name": name, "argv": argv, "cwd": str(cwd), "exit_code": code,
                "timed_out": timed_out, "timeout_seconds": timeout,
                "wall_seconds": time.monotonic() - started, "launch_error": error,
                "stdout": identity(directory / "stdout.raw"),
                "stderr": identity(directory / "stderr.raw"),
                "source_before": identity(directory / "source-before.json"),
                "source_after": identity(directory / "source-after.json"),
                "source_unchanged": before == after == self.expected,
                "selected_task_lock_profile": (env or os.environ).get(PROFILE),
            }
            save(directory / "command.json", record)
            self.records.append({"directory": str(directory), **record})
            save(self.output / "commands.json", self.records)
        require(before == after == self.expected, "Worker qualification source changed during " + name)
        require(error is None and (not timed_out or keep_timeout),
                "Command did not complete: " + str(directory))
        require(not succeeds or code == 0,
                "Command failed; retained streams: " + str(directory) + "\n" +
                stderr[-2500:].decode(errors="replace"))
        return subprocess.CompletedProcess(argv, code, stdout, stderr)


def fixed_toolchain(commands):
    # Reuse the exact existing policy; only its subprocess transport is recorded.
    def recorded(argv, *, data=None, env=None, timeout=240, cwd=ROOT):
        require(data is None, "Unexpected input to fixed Rust toolchain check")
        return commands.run("rust-toolchain", argv, env=env, timeout=timeout, cwd=cwd)

    with patch.object(rust_tools, "call", recorded):
        cargo, build_env, runtime = rust_tools.toolchain()
    for name in (PROFILE, "TRNM_WORKER_TASK_STATE_PROFILE", "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE",
                 "TRNM_WORKER_ACK_APPEND_PROFILE", "TRNM_WORKER_LOG_APPEND_PROFILE",
                 "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE"):
        build_env.pop(name, None)
    runtime = {key: value for key, value in runtime.items() if not key.startswith("TRNM_")}
    runtime["PATH"] = "/usr/bin:/bin"
    rust_tools.check_cargo_context(WORKSPACE, build_env)
    return cargo, build_env, runtime


def original_sources(commands):
    tree = commands.run("frozen-tree", ["git", "--no-replace-objects", "rev-parse", BASE + ":trillionnium"])
    require(tree.stdout.decode().strip() == BASE_RUST, "Frozen original Worker tree differs")
    tracked = commands.run("frozen-sources", [
        "git", "--no-replace-objects", "ls-tree", "-r", "-z", BASE, "--",
        str(AGENT.relative_to(ROOT)), "trillionnium/crates/trnm-types",
        "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    ]).stdout
    original, preserved = {}, {}
    permitted = {str((AGENT / name).relative_to(ROOT)) for name in ("Cargo.toml", "build.rs")}
    flush = str((AGENT / "src/flush_submission.rs").relative_to(ROOT))
    for entry in tracked.split(b"\0"):
        if not entry:
            continue
        head, name = entry.split(b"\t", 1)
        mode, kind, expected = head.split()
        name = name.decode()
        require(kind == b"blob" and mode in (b"100644", b"100755"), "Unexpected original source mode")
        original[name] = expected.decode()
        raw = (ROOT / name).read_bytes()
        if name in permitted:
            continue
        if name == flush:
            raw = restore_ingress_selection(raw)
            require(raw.count(LOG_CANDIDATE_PREFIX) == 1,
                    "Reviewed real flush Log import splice differs")
            raw = raw.replace(LOG_CANDIDATE_PREFIX, LOG_ORIGINAL_IMPORTS, 1)
            require(raw.count(CANDIDATE_ACK_IMPORT) == 1 and raw.count(ACK_SELECTION) == 1,
                    "Reviewed real flush Ack import splice differs")
            raw = raw.replace(CANDIDATE_ACK_IMPORT, ORIGINAL_ACK_IMPORT, 1).replace(ACK_SELECTION, b"", 1)
            require(raw.count(CANDIDATE_IMPORTS) == 1, "Reviewed real flush import splice differs")
            raw = raw.replace(CANDIDATE_IMPORTS, ORIGINAL_IMPORTS, 1)
        header = b"blob " + str(len(raw)).encode() + b"\0"
        require(sha1(header + raw, usedforsecurity=False).hexdigest() == expected.decode(),
                "Original Worker source or complete test changed: " + name)
        preserved[name] = sha256(raw).hexdigest()
    actual = {path.relative_to(ROOT).as_posix() for path in AGENT.rglob("*") if path.is_file()}
    expected = {name for name in original if name.startswith(AGENT.relative_to(ROOT).as_posix() + "/")}
    additions = {(AGENT / ("src/" + name)).relative_to(ROOT).as_posix() for name in (
        "native_task_lock.rs", "native_ack_append.rs", "native_ack_json_error.rs",
        "native_log_append.rs", "native_ingress_flush_update.rs")}
    require(actual == expected | additions,
            "Unreviewed ordinary Worker source addition or removal")
    require(preserved["trillionnium/Cargo.lock"] ==
            "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
            "Original locked graph changed")
    result = {"commit": BASE, "rust_tree": BASE_RUST, "preserved": preserved,
              "flush_original_restored_by_import_splice_only": False,
              "flush_original_restored_by_exact_reviewed_splices": True,
              "original_ingress_mutation_loop_preserved": True}
    save(commands.output / "original-source-binding.json", result)
    return result


def reproduce_owner(commands, env):
    output = commands.output / "reproduced-static-owner"
    commands.run("reproduce-static-owner", [
        sys.executable, "-B", "-m", "hia.platform.worker_task_lock.static_build", "--output", output,
    ], env=env)
    for name in ("task_lock_source.json", "task_lock_binding.rs", "task_lock_selfhost.hex", "task_lock_sections.ld"):
        require((output / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                "Tracked static owner cannot be reproduced: " + name)
    raw = (output / "task_lock_source.json").read_bytes()
    manifest = json.loads(raw)
    require(rust_binding(manifest, raw) == (BOUNDARY / "native/task_lock_binding.rs").read_bytes()
            and manifest["sources"] == sources(), "Typed static owner source binding differs")
    return output / "native", json.loads((output / "result.json").read_bytes()), manifest


def cargo_argv(cargo, target, mode, *, tests=False):
    args = [cargo, "test" if tests else "build", "--locked", "--offline",
            "--manifest-path", WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    if mode != "default":
        args += ["--features", FEATURE]
    return args


def built_artifacts(commands, cargo, target, env, mode, *, tests=False):
    label = mode + ("-tests-build" if tests else "-build")
    def cache_images():
        paths = [target / "debug/trnm-worker-agent"]
        for prefix in ("trnm_worker_agent", "flush_bounded_runtime", "private_submit_stdio"):
            paths.extend((target / "debug/deps").glob(prefix + "-*"))
        return {str(path): identity(path) for path in sorted(paths)
                if path.is_file() and not path.suffix}

    save(commands.output / (label + "-artifacts-before.json"), cache_images())
    rust_tools.check_cargo_context(WORKSPACE, env)
    result = commands.run(label,
                          cargo_argv(cargo, target, mode, tests=tests), env=env, cwd=WORKSPACE)
    rust_tools.check_cargo_context(WORKSPACE, env)
    save(commands.output / (label + "-artifacts-after.json"), cache_images())
    events = [json.loads(line) for line in result.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Cargo did not complete the ordinary Worker build")
    outputs, scripts = {}, []
    for event in events:
        if event.get("reason") != "compiler-artifact":
            continue
        if event["manifest_path"] == str(BOUNDARY / "Cargo.toml") and event["target"]["kind"] == ["custom-build"]:
            scripts += [Path(name) for name in event["filenames"] if Path(name).name == "build-script-build"]
        if event["manifest_path"] != str(AGENT / "Cargo.toml") or not event.get("executable"):
            continue
        if event["profile"]["test"] != tests:
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        expected_source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else f"tests/{name}.rs")
        require(name not in outputs and name in SUITES
                and event["target"]["src_path"] == str(expected_source)
                and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                and event["features"] == ([] if mode == "default" else [FEATURE])
                and binary.resolve(strict=True).is_relative_to(target), "Unexpected Worker build artifact")
        outputs[name] = binary
    require(set(outputs) == (set(SUITES) if tests else {"trnm-worker-agent"}),
            "Complete Worker executable/test inventory changed")
    require(all(script.resolve(strict=True).is_relative_to(target) for script in scripts),
            "Boundary build script escaped the isolated target")
    return outputs, scripts


def inspect_image(binary, native, selected):
    header, sections, symbols, _ = elf(binary.read_bytes())
    require(header[1] in (2, 3), "Worker image is not an ELF executable")
    names = {row["name"] for row in symbols(".symtab") if row["section"]}
    if selected:
        require(set(PUBLIC) <= names, "Ordinary Worker native task-lock exports are absent")
        return inspect_static_consumer(binary, native)
    require(not any(name.startswith(("trnm_worker_task_lock_", "wtl_")) for name in names)
            and not any(name.startswith(".wtl_") for name in sections),
            "Unselected Worker unexpectedly contains a native TaskLock")
    return {"artifact": identity(binary), "task_lock_symbols": [], "task_lock_sections": []}


def test_roster(commands, name, binary, env):
    raw = commands.run(name + "-list", [binary, "--list", "--format", "terse"], env=env,
                       cwd=AGENT, timeout=30).stdout
    lines = raw.decode().splitlines()
    require(lines and all(line.endswith(": test") for line in lines), "Unexpected libtest list output")
    names = [line[:-6] for line in lines]
    require(len(names) == len(set(names)), "Duplicate Worker test names")
    return sorted(names)


def execute_suite(commands, name, binary, env, roster):
    observed = commands.run(name + "-run", [binary, "--test-threads=1", "--format=pretty"],
                            env=env, cwd=AGENT, succeeds=False, keep_timeout=True)
    return suite_observation(observed.stdout, roster, observed.returncode, commands.records[-1]["timed_out"])


def suite_observation(raw, roster, exit_code, timed_out):
    passed = re.findall(rb"^test (.+) \.\.\. ok$", raw, re.MULTILINE)
    # The frozen exit-recovery test starts this same libtest executable and
    # exits its child while holding a lock. That child's inherited stdout puts
    # this exact discovery line between the parent's test name and its result.
    recovery = b"tests_journal_security::task_lock_is_recoverable_after_process_exit"
    nested = rb"^test " + re.escape(recovery) + rb" \.\.\. \nrunning 1 test\nok$"
    passed.extend(recovery for _ in re.finditer(nested, raw, re.MULTILINE))
    failed = re.findall(rb"^test (.+) \.\.\. FAILED$", raw, re.MULTILINE)
    summaries = re.findall(rb"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
                           rb"(\d+) ignored; (\d+) measured; (\d+) filtered out;", raw)
    complete = (len(summaries) == 1 and
                tuple(map(int, summaries[0][1:])) == (len(passed), len(failed), 0, 0, 0) and
                sorted(value.decode() for value in passed + failed) == roster)
    success = exit_code == 0 and not timed_out and complete and not failed
    return {"status": "PASS" if success else "FAIL", "exit_code": exit_code,
            "timed_out": timed_out,
            "passed": len(passed), "failed": len(failed),
            "failed_names": [value.decode() for value in failed],
            "complete_roster_executed": complete,
            "summary": [[value.decode() for value in row] for row in summaries]}


def negative_controls(commands, cargo, target, env, script, manifest):
    for name, mode, profile, expected in (
        ("missing-feature", "default", "selfhost", b"requires --features worker-task-lock-candidate"),
        ("unknown-profile", "feature-unselected", "unknown", b"unsupported Worker task-lock"),
    ):
        selected = dict(env, **{PROFILE: profile})
        rust_tools.check_cargo_context(WORKSPACE, selected)
        result = commands.run(name, cargo_argv(cargo, target, mode), env=selected,
                              cwd=WORKSPACE, succeeds=False)
        rust_tools.check_cargo_context(WORKSPACE, selected)
        require(result.returncode != 0 and expected in result.stderr, "TaskLock selection did not refuse " + name)
    root = commands.output / "source-refusal"
    for name in manifest["sources"]:
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    for name in ("task_lock_source.json", "task_lock_binding.rs", "task_lock_selfhost.hex", "task_lock_sections.ld"):
        destination = root / BOUNDARY.relative_to(ROOT) / "native" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BOUNDARY / "native" / name, destination)
    source = root / "hia/src/worker_agent/task_lock_path.hepta"
    raw = source.read_bytes()
    source.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    before = identity(source)
    output = root / "out"
    output.mkdir()
    crate = root / BOUNDARY.relative_to(ROOT)
    selected = dict(env, **{PROFILE: "selfhost"}, CARGO_MANIFEST_DIR=str(crate), OUT_DIR=str(output),
                    CARGO_FEATURE_TASK_LOCK_CANDIDATE="1", HOST="x86_64-unknown-linux-gnu",
                    TARGET="x86_64-unknown-linux-gnu")
    result = commands.run("stale-source", [script], env=selected, cwd=crate, succeeds=False)
    require(result.returncode != 0 and b"native Worker task-lock source/artifact identity differs" in result.stderr
            and not any(output.iterdir()) and identity(source) == before,
            "Stale TaskLock source was not refused before staging")
    save(root / "refusal.json", {"mutated_copy": str(source), "identity": before,
                                "checkout_untouched": True, "staged_outputs": []})
    return {"missing_feature": True, "unknown_profile": True, "stale_source": True}


def qualify(output, target, target_preexisting):
    commands = Commands(output)
    start = time.monotonic()
    result = {"schema": "trnm.worker-task-lock-consumer.v1", "status": "FAIL",
              "output": str(output), "target": str(target), "target_preexisting": target_preexisting,
              "whole_worker_native": False,
              "allocator_panic_unwind_equivalence": False, "production_activation": False}
    try:
        cargo, env, runtime = fixed_toolchain(commands)
        original = original_sources(commands)
        native, reproduction, manifest = reproduce_owner(commands, env)
        profiles, baseline, script = {}, None, None
        for mode in PROFILES:
            selected = dict(env, **{PROFILE: "selfhost"}) if mode == "selfhost" else dict(env)
            binaries, _ = built_artifacts(commands, cargo, target, selected, mode)
            binary = binaries["trnm-worker-agent"]
            worker_inspection = inspect_image(binary, native, mode == "selfhost")
            preserved = output / "artifacts" / mode
            preserved.mkdir(parents=True)
            shutil.copy2(binary, preserved / "worker")
            tests, scripts = built_artifacts(commands, cargo, target, selected, mode, tests=True)
            # Cargo's test profile can rebuild the CLI with its existing
            # per-dependency optimizations. Inspect the actual CLI that both
            # integration executables will spawn, as well as the dev build.
            binary_before = identity(binary)
            test_worker_inspection = inspect_image(binary, native, mode == "selfhost")
            shutil.copy2(binary, preserved / "cargo-test-worker")
            rows = {}
            for name in SUITES:
                test = tests[name]
                before = identity(test)
                inspection = inspect_image(test, native, mode == "selfhost" and name == "trnm-worker-agent")
                roster = test_roster(commands, mode + "-" + name, test, runtime)
                if baseline is not None:
                    expected = set(baseline[name])
                    if mode == "selfhost" and name == "trnm-worker-agent":
                        expected |= ADDED_TESTS
                    require(set(roster) == expected, "Original Worker roster or exact native additions changed")
                else:
                    require(not set(roster) & ADDED_TESTS, "Default Worker selected native-only tests")
                executed = execute_suite(commands, mode + "-" + name, test, runtime, roster) if mode != "feature-unselected" else None
                require(identity(test) == before and identity(binary) == binary_before,
                        "Worker/test image changed during execution")
                shutil.copy2(test, preserved / name)
                rows[name] = {"roster": roster, "inspection": inspection, "execution": executed}
            if baseline is None:
                baseline = {name: row["roster"] for name, row in rows.items()}
            if mode == "selfhost":
                [script] = scripts
            profiles[mode] = {"worker": worker_inspection, "cargo_test_worker": test_worker_inspection,
                              "suites": rows}
            save(output / "profiles.json", profiles)
        require(script is not None and baseline is not None, "Ordinary native Worker was not constructed")
        controls = negative_controls(commands, cargo, target, env, script, manifest)
        executions = [row["execution"] for profile in profiles.values()
                      for row in profile["suites"].values() if row["execution"] is not None]
        all_passed = all(row["status"] == "PASS" for row in executions)
        result.update({"status": "PASS" if all_passed else "FAIL", "original_source_commit": original["commit"],
                       "profiles": profiles, "reproduced_static_owner": reproduction,
                       "negative_controls": controls, "native_added_tests": sorted(ADDED_TESTS),
                       "all_original_tests_retained": True,
                       "all_original_tests_executed": all(row["complete_roster_executed"] for row in executions)})
        if not all_passed:
            result["failure"] = "At least one complete original or native Worker suite failed; see profiles and raw streams"
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = inventory()
        save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["failure"] = "Ordinary Worker qualification source changed"
        result["command_count"] = len(commands.records)
        result["wall_seconds"] = time.monotonic() - start
        save(output / "result.json", result)
    require(result["source_unchanged"], "Ordinary Worker qualification changed its sources")
    require(result["status"] == "PASS", "Ordinary Worker qualification failed; retained result: " + str(output / "result.json"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    if args.output is None:
        parent = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "hia-worker-cli-observations"
        parent.mkdir(parents=True, exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="worker-task-lock-consumer-", dir=parent)).resolve()
    else:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
    if args.target_dir is None:
        target = Path(tempfile.mkdtemp(prefix="worker-task-lock-target-")).resolve()
        target_preexisting = False
    else:
        target_preexisting = args.target_dir.exists()
        target = args.target_dir.resolve()
        require(target == args.target_dir.absolute(), "Linked or noncanonical Cargo target directory")
        target.mkdir(parents=True, exist_ok=True)
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT),
            "Worker evidence and build target must be outside the source checkout")
    result = qualify(output, target, target_preexisting)
    print(json.dumps({key: value for key, value in result.items() if key != "profiles"}, sort_keys=True))


if __name__ == "__main__":
    main()
