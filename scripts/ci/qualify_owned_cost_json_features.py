#!/usr/bin/env python3
"""Run the original native COST guard under the two actual Cargo feature sets.

This is a scoped regression observation, not paid execution or useful-work
qualification. An expected baseline refusal-test failure is retained verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


ROOT = Path(__file__).resolve().parents[2]
BASE = "ad2732aac49280915bf4745cf0b392c1682d77a6"
GUARD = "trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/funded_owned_cost.rs"
BASE_GUARD_SHA256 = "03788c88c86200f1dbb04594e44a74ce422060d208a45b75f98e8fc110b9580e"
LOCK_SHA256 = "a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"
ORIGINAL_TEST = "funded_owned_cost::strict_json_and_integer_control_refuse_ambiguous_costs"
ADDED_TESTS = frozenset((
    "funded_owned_cost::strict_json_retains_original_container_and_input_bounds",
    "funded_owned_cost::strict_numeric_overflow_and_framing_are_refused_at_every_depth",
    "funded_owned_cost::strict_numeric_private_objects_and_strings_cannot_impersonate_costs",
    "funded_owned_cost::strict_numeric_tokens_keep_their_types_with_unified_features",
))
ORIGINAL_TESTS = frozenset((
    "circuit_evaluation::bound_identity_versions_select_exact_request_and_delivery_namespaces",
    "circuit_evaluation::funded_bound_paired_loop_reopens_paid_native_operation",
    "circuit_evaluation::funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge",
    "circuit_evaluation::funded_circuit_model_mismatch_refuses_before_owned_dispatch",
    "circuit_evaluation::funded_circuit_rehashed_cost_refuses_before_native_charge",
    "circuit_evaluation::funded_historical_a_replay_reopens_paid_native_operation",
    "circuit_evaluation::funded_offline_circuit_evaluation_reopens_paid_native_operation",
    "circuit_evaluation::funded_plain_paired_intake_reopens_paid_native_operation",
    "circuit_evaluation::retained_evaluation_reopens_the_same_native_payment_from_copied_stores",
    "circuit_evaluation::retained_historical_a_reopens_the_same_native_payment_from_copied_stores",
    "circuit_evaluation::retained_plain_paired_intake_reopens_the_same_payment_from_copied_stores",
    "current_paid_observation_rechecks_original_receipts_and_settlement_on_both_backends",
    "funded_owned_cost::active_cost_guard_has_no_historical_namespace_fallback",
    "funded_owned_cost::raw_policy_member_keeps_original_float_and_escaped_string_bytes",
    "funded_owned_cost::raw_timeval_integer_math_refuses_malformed_and_coordinated_counters",
    ORIGINAL_TEST,
    "learning_contract::archived_no_update_binds_native_development_service_fee_after_reopen",
    "learning_contract::archived_selection_binds_native_development_payment_after_reopen",
    "learning_contract::supplied_learning_contract_replays_on_isolated_dev_ledger",
    "ordinary_task_cannot_claim_full_contract_v2_admission",
    "real_old_funding_rows_cannot_backfill_a_later_native_begin_or_reservation",
    "unknown_output_uses_native_once_fence_and_real_delivery_on_both_backends",
))
ORIGINAL_IGNORED_TESTS = frozenset((
    "circuit_evaluation::funded_bound_paired_loop_reopens_paid_native_operation",
    "circuit_evaluation::funded_circuit_coordinated_cost_refuses_raw_timeval_before_native_charge",
    "circuit_evaluation::funded_circuit_model_mismatch_refuses_before_owned_dispatch",
    "circuit_evaluation::funded_circuit_rehashed_cost_refuses_before_native_charge",
    "circuit_evaluation::funded_historical_a_replay_reopens_paid_native_operation",
    "circuit_evaluation::funded_offline_circuit_evaluation_reopens_paid_native_operation",
    "circuit_evaluation::funded_plain_paired_intake_reopens_paid_native_operation",
    "learning_contract::supplied_learning_contract_replays_on_isolated_dev_ledger",
))
CANDIDATE_TESTS = ORIGINAL_TESTS | ADDED_TESTS


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def save(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out: Path, name: str, command: list[str], cwd: Path, timeout: int) -> dict:
    record = {"command": command, "cwd": str(cwd), "timeout_seconds": timeout}
    save(out / (name + ".intent.json"), record)
    start = time.monotonic_ns()
    with (out / (name + ".stdout.log")).open("xb") as stdout:
        with (out / (name + ".stderr.log")).open("xb") as stderr:
            try:
                completed = subprocess.run(command, cwd=cwd, stdout=stdout,
                                           stderr=stderr, timeout=timeout,
                                           check=False)
                record["returncode"] = completed.returncode
                record["timed_out"] = False
            except subprocess.TimeoutExpired:
                record["returncode"] = None
                record["timed_out"] = True
    record["elapsed_ns"] = time.monotonic_ns() - start
    record["stdout_sha256"] = digest(out / (name + ".stdout.log"))
    record["stderr_sha256"] = digest(out / (name + ".stderr.log"))
    save(out / (name + ".result.json"), record)
    print(json.dumps({"step": name, **record}, sort_keys=True), flush=True)
    return record


def successful(out: Path, name: str, command: list[str], cwd: Path,
               timeout: int = 120) -> dict:
    record = run(out, name, command, cwd, timeout)
    require(record["returncode"] == 0, name + " did not succeed")
    return record


def check_listing(text: str, expected: frozenset[str]) -> None:
    lines = [name + ": test" for name in sorted(expected)]
    lines += ["", f"{len(expected)} tests, 0 benchmarks"]
    require(text.splitlines() == lines, "native executable test roster differs")


def check_candidate_results(text: str) -> None:
    summaries = re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; "
                           r"(\d+) ignored; (\d+) measured; (\d+) filtered out", text)
    require(summaries == [("ok", "18", "0", "8", "0", "0")],
            "candidate did not pass the original complete 26-control scope")
    names = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ", text, re.MULTILINE)
    require(len(names) == 26 and set(names) == CANDIDATE_TESTS,
            "candidate completion identities differ from the exact 26 controls")
    ignored = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ignored(?:,.*)?$",
                         text, re.MULTILINE)
    require(len(ignored) == 8 and set(ignored) == ORIGINAL_IGNORED_TESTS,
            "candidate changed which original controls are ignored")
    # Retained controls may print stdout before libtest prints their result.
    # The four new controls do not; check each actual success independently of
    # the complete-scope summary and the unchanged ignored-test identities.
    for name in ADDED_TESTS:
        require(len(re.findall(r"^test " + re.escape(name) + r" \.\.\. ok$",
                               text, re.MULTILINE)) == 1,
                "candidate did not execute added control: " + name)


def build(out: Path, prefix: str, cwd: Path, arbitrary: bool, target: Path) -> dict:
    require(digest(cwd / "trillionnium/Cargo.lock") == LOCK_SHA256,
            prefix + " original lockfile differs")
    # Each source commit and feature mode owns a new build directory. Sharing
    # dependency downloads through CARGO_HOME does not share compiled artifacts.
    require(not target.is_relative_to(ROOT) and not target.is_relative_to(out.parent),
            prefix + " target overlaps source or retained observations")
    target.mkdir(parents=True, exist_ok=False)
    command = ["cargo", "test", "--locked", "--manifest-path",
               "trillionnium/Cargo.toml", "-p", "trnm-pon-node", "--test",
               "native_task_operation_v2", "--no-run", "--message-format=json",
               "--target-dir", str(target)]
    if arbitrary:
        command += ["--features", "serde_json/arbitrary_precision"]
    successful(out, prefix + "-build", command, cwd, 1800)
    artifacts = []
    executables = []
    for line in (out / (prefix + "-build.stdout.log")).read_text().splitlines():
        item = json.loads(line)
        if item.get("reason") != "compiler-artifact":
            continue
        if item["target"]["name"] == "serde_json" and "lib" in item["target"]["kind"]:
            artifacts.append({"package_id": item["package_id"],
                              "features": item["features"],
                              "filenames": item["filenames"]})
        if item["target"]["name"] == "native_task_operation_v2" and item.get("executable"):
            source = Path(item["target"]["src_path"]).resolve()
            require(source == (cwd / "trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2.rs").resolve(),
                    prefix + " compiler test source differs")
            require(item["fresh"] is False, prefix + " native executable was unexpectedly reused")
            executable = Path(item["executable"]).resolve()
            require(executable.is_relative_to(target), prefix + " executable escaped its isolated target")
            executables.append((executable, {"package_id": item["package_id"],
                                            "source": str(source), "fresh": item["fresh"]}))
    require(len(artifacts) == 1 and len(executables) == 1,
            prefix + " compiler artifact identity is ambiguous")
    require(("arbitrary_precision" in artifacts[0]["features"]) == arbitrary,
            prefix + " actual serde_json feature mode differs")
    executable, native_artifact = executables[0]
    result = {"serde_json_compiler_artifact": artifacts[0],
              "native_compiler_artifact": native_artifact,
              "isolated_target_directory": str(target),
              "executable": str(executable), "executable_sha256": digest(executable),
              "guard_sha256": digest(cwd / GUARD), "lock_sha256": LOCK_SHA256}
    save(out / (prefix + "-compiled-identity.json"), result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("default", "arbitrary-precision"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--work-root", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT), "observations must be outside source")
    work_root = args.work_root.resolve()
    require(not work_root.is_relative_to(ROOT) and not work_root.is_relative_to(out.parent)
            and not out.parent.is_relative_to(work_root),
            "work directories must be outside source and the artifact upload tree")
    require(len(ORIGINAL_TESTS) == 22 and len(ADDED_TESTS) == 4
            and len(CANDIDATE_TESTS) == 26 and len(ORIGINAL_IGNORED_TESTS) == 8
            and ORIGINAL_IGNORED_TESTS.issubset(ORIGINAL_TESTS),
            "reviewed control roster differs")
    out.mkdir(parents=True, exist_ok=False)
    work_root.mkdir(parents=True, exist_ok=False)
    arbitrary = args.mode == "arbitrary-precision"
    feature_root = work_root / args.mode
    baseline = feature_root / "sources" / BASE
    require(not baseline.exists(), "baseline worktree already exists")
    baseline.parent.mkdir(parents=True)
    expected = os.environ["TRNM_EXPECTED_SOURCE_SHA"]
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                    text=True).strip() == expected,
            "candidate head differs")
    save(out / "SCOPE.json", {
        "schema": "trnm-owned-cost-json-feature-observation-v1",
        "baseline_commit": BASE, "candidate_commit": expected, "mode": args.mode,
        "original_native_target": "native_task_operation_v2",
        "paid_execution_qualified": False, "physical_provenance_authenticated": False,
        "useful_work_reward_authorized": False, "production_activation": False,
        "baseline_diagnostic_only": "assertion panic text identifies the original failing raw",
        "work_root": str(work_root), "baseline_worktree": str(baseline),
        "compiled_outputs_shared_between_source_commits": False,
        "original_ignored_tests": sorted(ORIGINAL_IGNORED_TESTS),
        "required_added_tests": sorted(ADDED_TESTS),
    })
    successful(out, "rustc", ["rustc", "--version", "--verbose"], ROOT)
    successful(out, "cargo", ["cargo", "--version", "--verbose"], ROOT)
    successful(out, "baseline-worktree", ["git", "worktree", "add", "--detach",
                                         str(baseline), BASE], ROOT, 300)
    successful(out, "baseline-preflight", ["bash", "scripts/project-preflight.sh", "--audit"], baseline)
    successful(out, "baseline-source-before", ["python3", "scripts/ci/verify_ci_source.py",
               "--kind", "head", "--expected-head", BASE, "--output",
               str(out / "baseline-source-before.json")], baseline)
    path = baseline / GUARD
    original = path.read_bytes()
    require(hashlib.sha256(original).hexdigest() == BASE_GUARD_SHA256,
            "original guard source differs")
    needle = b"assert!(parse(raw).is_err());"
    replacement = (b'assert!(parse(raw).is_err(), "accepted ambiguous raw: {:?}", '
                   b'String::from_utf8_lossy(raw));')
    require(original.count(needle) == 1, "diagnostic edit does not select one assertion")
    diagnostic = original.replace(needle, replacement)
    save(out / "BASELINE_DIAGNOSTIC.json", {
        "source_path": GUARD, "original_sha256": BASE_GUARD_SHA256,
        "diagnostic_sha256": hashlib.sha256(diagnostic).hexdigest(),
        "removed": needle.decode(), "added": replacement.decode(),
        "parser_bytes_changed": False, "test_input_bytes_changed": False,
        "assertion_condition_changed": False,
    })
    path.write_bytes(diagnostic)
    try:
        old = build(out, "baseline", baseline, arbitrary, feature_root / "targets" / BASE)
        successful(out, "baseline-list", [old["executable"], "--list"], baseline)
        check_listing((out / "baseline-list.stdout.log").read_text(), ORIGINAL_TESTS)
        observed = run(out, "baseline-original-control", [old["executable"],
                       "--exact", ORIGINAL_TEST, "--nocapture", "--test-threads=1"],
                       baseline, 120)
        baseline_log = ((out / "baseline-original-control.stdout.log").read_text()
                        + (out / "baseline-original-control.stderr.log").read_text())
        require(observed["returncode"] == (101 if arbitrary else 0),
                "baseline did not reproduce the predicted feature-specific result")
        baseline_summaries = re.findall(
            r"test result: (\w+)\. (\d+) passed; (\d+) failed; "
            r"(\d+) ignored; (\d+) measured; (\d+) filtered out", baseline_log)
        expected_summary = ("FAILED", "0", "1", "0", "0", "21") if arbitrary else (
            "ok", "1", "0", "0", "0", "21")
        require(baseline_summaries == [expected_summary],
                "baseline did not execute exactly one retained nonignored control")
        require(re.findall(r"^test " + re.escape(ORIGINAL_TEST) + r" \.\.\. (\w+)$",
                           baseline_log, re.MULTILINE) == ["FAILED" if arbitrary else "ok"],
                "baseline exact control identity differs")
        require(("1e999" in baseline_log) == arbitrary,
                "baseline exact raw diagnostic differs")
    finally:
        path.write_bytes(original)
    successful(out, "baseline-source-after", ["python3", "scripts/ci/verify_ci_source.py",
               "--kind", "head", "--expected-head", BASE, "--output",
               str(out / "baseline-source-after.json")], baseline)
    fixed = build(out, "candidate", ROOT, arbitrary, feature_root / "targets" / expected)
    require(fixed["executable_sha256"] != old["executable_sha256"],
            "candidate executable is identical to the instrumented baseline")
    successful(out, "candidate-list", [fixed["executable"], "--list"], ROOT)
    check_listing((out / "candidate-list.stdout.log").read_text(), CANDIDATE_TESTS)
    tests = run(out, "candidate-all-controls", [fixed["executable"], "--nocapture",
                "--test-threads=1"], ROOT, 300)
    text = (out / "candidate-all-controls.stdout.log").read_text()
    require(tests["returncode"] == 0,
            "candidate did not pass all retained and four new native controls")
    check_candidate_results(text)
    successful(out, "candidate-source-after", ["python3", "scripts/ci/verify_ci_source.py",
               "--kind", "head", "--expected-head", expected, "--output",
               str(out / "candidate-source-after.json")], ROOT)
    save(out / "RESULT.json", {
        "schema": "trnm-owned-cost-json-feature-result-v1", "mode": args.mode,
        "baseline_commit": BASE, "candidate_commit": expected,
        "baseline_expected_failure_observed": arbitrary,
        "baseline_returncode": observed["returncode"],
        "baseline_passed": 0 if arbitrary else 1,
        "baseline_failed": 1 if arbitrary else 0,
        "baseline_ignored": 0, "baseline_filtered_out": 21,
        "candidate_passed": 18, "candidate_failed": 0,
        "candidate_original_ignored": 8, "candidate_filtered_out": 0,
        "baseline_serde_features": old["serde_json_compiler_artifact"]["features"],
        "candidate_serde_features": fixed["serde_json_compiler_artifact"]["features"],
        "paid_execution_qualified": False, "production_activation": False,
    })


if __name__ == "__main__":
    main()
