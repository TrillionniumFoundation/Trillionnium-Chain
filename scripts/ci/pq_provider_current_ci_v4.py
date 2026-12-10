#!/usr/bin/env python3
"""Bind current V4 and fixed historical V2 observations without qualification.

The original V2 reader, map and 131-control owner are unchanged. Its original
0.1.1 provider guard runs on fixed historical source; current 0.1.3 source and
metadata correspondence is checked by the separate V4 owner. Native CPQ profile
qualification is outside this metadata lane.
"""
from __future__ import annotations

import argparse
from collections import Counter
import importlib
import json
import os
from pathlib import Path
import re
import sys
import time
import unittest

import check_pq_source_provider_candidate_v4 as provider
import pq_corpus_current_v2 as historical
import run_pq_corpus_current_controls_v2 as named
import run_pq_corpus_partitioned_controls_v3 as partitioned

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/pq_provider_current_ci_v4.py"
SCHEMA = "trnm-pq-current-provider-ci-result-v4"
HISTORY_SCHEMA = "trnm-pq-fixed-historical-source-observation-v4"
CONTROL_SCHEMA = "trnm-pq-current-provider-named-controls-v4"
STAGES = frozenset(("job_clock", "checkout", "source_before", "preflight", "controls",
                    "provider_controls", "historical", "correspondence", "inventory", "source_after"))
PROVIDER_TESTS = (
    "GitObjectControls.test_read_uses_actual_commit_even_when_working_file_changes",
    "GitObjectControls.test_new_commit_requires_a_new_head_observation",
    "GitObjectControls.test_absent_committed_path_is_not_filled_from_working_tree",
    "GitObjectControls.test_immutable_revision_can_be_read_after_head_moves",
    "LockAndCoverageControls.test_full_lock_keeps_unselected_packages_and_disambiguated_versions",
    "LockAndCoverageControls.test_unresolved_lock_reference_has_no_inferred_package",
    "LockAndCoverageControls.test_complete_owner_coverage_includes_names_without_pq_prefix",
    "LockAndCoverageControls.test_current_pq_named_source_cannot_be_omitted",
    "LockAndCoverageControls.test_missing_covered_directory_is_not_silently_skipped",
    "ResolvedFeatureControls.test_target_filtered_metadata_does_not_drop_full_lock_inventory",
    "ResolvedFeatureControls.test_declared_zeroize_without_resolved_zeroize_is_not_accepted",
    "ResolvedFeatureControls.test_metadata_requires_resolve_graph_instead_of_package_declarations_only",
    "ResolvedFeatureControls.test_actual_provider_identity_must_match_official_archive_checksum",
    "SupplementalProviderControls.test_exact_domain_reads_both_actual_commits_without_rewriting_old_map",
    "SupplementalProviderControls.test_missing_extra_or_aliased_paths_are_refused",
    "SupplementalProviderControls.test_duplicate_json_key_cannot_collapse_into_one_domain_path",
    "SupplementalProviderControls.test_historical_overlap_is_refused_without_mutating_historical_map",
    "SupplementalProviderControls.test_baseline_and_candidate_bind_blob_mode_full_size_and_sha256",
    "SupplementalProviderControls.test_missing_actual_blob_is_not_filled_by_present_working_file",
    "SupplementalProviderControls.test_domain_commit_tree_and_complete_maps_are_bound",
    "SupplementalProviderControls.test_unreviewed_or_incomplete_identity_is_refused",
)
CI_TESTS = (
    "CurrentProviderCiControls.test_exact_current_report_requires_fresh_complete_result",
    "CurrentProviderCiControls.test_changed_source_identity_or_qualification_is_refused",
    "CurrentProviderCiControls.test_duplicate_json_key_is_refused",
    "CurrentProviderCiControls.test_every_required_stage_must_succeed",
    "CurrentProviderCiControls.test_extra_stage_cannot_replace_a_required_stage",
    "CurrentProviderCiControls.test_historical_report_cannot_be_relabelled_current",
    "CurrentProviderCiControls.test_named_controls_require_every_started_successful_id",
    "CurrentProviderCiControls.test_skips_failures_and_expected_failures_are_not_success",
    "CurrentProviderCiControls.test_workflow_retains_original_controls_clock_and_source_binding",
    "CurrentProviderCiControls.test_original_native_workflows_are_not_silently_migrated",
)
REQUIRED_CONTROLS = tuple(sorted(
    ["test_pq_source_provider_candidate_v4." + name for name in PROVIDER_TESTS]
    + ["test_pq_provider_current_ci_v4." + name for name in CI_TESTS]))


def require(condition, message):
    provider.require(condition, message)


def read_json(path: Path, limit=4 * 1024 * 1024):
    return historical.strict_json(historical.read_regular(path.parent, path.name, limit))


def checked_source(root: Path, expected_commit: str):
    require(type(expected_commit) is str and re.fullmatch("[0-9a-f]{40}", expected_commit),
            "an exact expected current commit is required")
    source = provider.GitSource(root, "HEAD")
    require(source.commit == expected_commit, "actual current HEAD differs from the expected commit")
    require(source.read(SELF) == Path(__file__).read_bytes(), "executed CI reader is not committed source")
    return source


def historical_provider_label(source):
    manifest = historical.strict_json(source.read(provider.FROZEN))
    label = manifest["native_network_owner_slice_v2"]["canonical_provider"]
    require(label == "RustCrypto/ml-dsa-0.1.1", "historical provider assertion was relabelled")
    return label


def inspect_current(root: Path, expected_commit: str):
    source = checked_source(root, expected_commit)
    observed = provider.inspect(root)
    require(observed["result"] == "PASS" and observed["status"] == "HOLD"
            and observed["source_commit"] == source.commit and observed["source_tree"] == source.tree
            and observed["qualification"] == provider.QUALIFICATION, "V4 owner result/identity differs")
    old_provider = historical_provider_label(source)
    source.unchanged_head()
    return {"schema": SCHEMA, "result": "PASS", "status": "HOLD",
            "source_commit": source.commit, "source_tree": source.tree,
            "historical_profile_preserved_without_requalification": True,
            "native_profile_contract_qualified": False,
            "historical_profile_canonical_provider": old_provider,
            "historical_profile_relabelled": False, "current_provider": "RustCrypto/ml-dsa-0.1.3",
            "provider_correspondence": observed, "qualification": dict(provider.QUALIFICATION)}


def inspect_historical(root: Path, historical_root: Path, expected_commit: str):
    current = checked_source(root, expected_commit)
    require(not historical_root.resolve().is_relative_to(root.resolve()),
            "historical worktree must be outside current source")
    source = provider.GitSource(historical_root, "HEAD")
    require((source.commit, source.tree) == (provider.BASE_COMMIT, provider.BASE_TREE),
            "historical source is not the fixed V2 baseline")
    pins = provider.previous_map(source)
    require(len(pins) == 2676 and all(source.entries[path]["git_blob"] == oid
                                    for path, oid in pins.items()), "V2 pins differ from actual baseline")
    covered = provider.check_coverage(source.entries, set(pins))
    for path in provider.PRESERVED:
        raw = source.read(path)
        require(raw == current.read(path)
                and raw == historical.read_regular(historical_root, path, provider.MAX_BLOB),
                "historical V1/V2 reader/map input changed: " + path)
    for module, path in ((historical, "scripts/ci/pq_corpus_current_v2.py"),
                         (historical.frozen, "scripts/ci/check_pq_research_integration.py"),
                         (sys.modules["pq_source_reader"], "scripts/ci/pq_source_reader.py")):
        require(Path(module.__file__).read_bytes() == source.read(path),
                "executed historical guard differs from actual committed source")
    old_provider = historical_provider_label(source)
    observed = historical.inspect(historical_root)
    require(observed["status"] == "HOLD" and observed["source_revision_bound"] is False,
            "original V2 result changed its qualification boundary")
    source.unchanged_head()
    current.unchanged_head()
    return {"schema": HISTORY_SCHEMA, "result": "PASS", "status": "HOLD",
            "current_candidate_commit": current.commit, "historical_commit": source.commit,
            "historical_tree": source.tree, "historical_provider": old_provider,
            "historical_declared_paths_bound_to_actual_git_tree": True,
            "historical_whole_worktree_certified": False, "historical_pq_paths": covered,
            "original_v2_report": observed, "qualification": dict(provider.QUALIFICATION)}


def verify_report(raw: bytes, expected: dict):
    require(type(raw) is bytes and 0 < len(raw) <= 4 * 1024 * 1024, "invalid CI report size/type")
    supplied = historical.strict_json(raw)
    require(expected["schema"] in (SCHEMA, HISTORY_SCHEMA) and expected["result"] == "PASS"
            and expected["status"] == "HOLD" and expected["qualification"] == provider.QUALIFICATION,
            "fresh CI report grants an unsupported scope/qualification")
    require(historical.canonical(supplied) == historical.canonical(expected),
            "CI report differs from fresh complete inspection")
    return expected


def require_stages(stages):
    require(type(stages) is dict and set(stages) == STAGES, "required CI stage roster differs")
    require(all(value == "success" for value in stages.values()), "a required CI stage did not succeed")


def require_named(record, expected_commit):
    require(record["schema"] == CONTROL_SCHEMA and record["source_commit"] == expected_commit
            and record["status"] == "PASS_METADATA_ONLY" and type(record["required_tests"]) is int
            and record["required_tests"] == len(REQUIRED_CONTROLS)
            and record["required_ids"] == list(REQUIRED_CONTROLS)
            and historical.canonical(record["qualification"]) == historical.canonical(provider.QUALIFICATION),
            "new control record scope differs")
    for field in ("registered_ids", "started_ids", "success_ids"):
        require(type(record[field]) is list and Counter(record[field]) == Counter(REQUIRED_CONTROLS),
                "new controls omit or repeat a named test")
    require(type(record["tests_run"]) is int and record["tests_run"] == len(REQUIRED_CONTROLS)
            and all(record[field] == [] for field in
            ("loader_errors", "failures", "errors", "skips", "expected_failures", "unexpected_successes")),
            "new controls contain an unsuccessful or incomplete observation")


def run_controls(root: Path, expected_commit: str, output: Path):
    source = checked_source(root, expected_commit)
    require(output.is_absolute() and not output.resolve().is_relative_to(root.resolve()),
            "control receipt must be outside current source")
    record = {"schema": CONTROL_SCHEMA, "status": "RUNNING", "source_commit": source.commit,
              "required_tests": len(REQUIRED_CONTROLS), "required_ids": list(REQUIRED_CONTROLS),
              "qualification": dict(provider.QUALIFICATION), "modules": {},
              "invocation": {"github_actions": os.environ.get("GITHUB_ACTIONS"),
                             "run_id": os.environ.get("GITHUB_RUN_ID"),
                             "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
                             "job_clock_sha256": None}}
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    try:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            clock, clock_sha = partitioned.job_clock(output.parent / "job-clock.json", output)
            require(clock["source_head"] == expected_commit, "new controls use a different invocation source")
            partitioned.remaining(clock)
            record["invocation"]["job_clock_sha256"] = clock_sha
        loader = unittest.TestLoader()
        suites = []
        for name in ("test_pq_source_provider_candidate_v4", "test_pq_provider_current_ci_v4"):
            module = importlib.import_module(name)
            path = "scripts/ci/" + name + ".py"
            require(Path(module.__file__).read_bytes() == source.read(path),
                    "executed control module differs from committed source")
            record["modules"][path] = source.identity(path)
            suites.append(loader.loadTestsFromModule(module))
        suite = unittest.TestSuite(suites)
        registered = [test.id() for test in named.flatten(suite)]
        record.update(registered_ids=registered, loader_errors=list(loader.errors))
        require(not loader.errors and Counter(registered) == Counter(REQUIRED_CONTROLS),
                "complete control modules differ from the named registry")
        result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, descriptions=False,
                                        resultclass=named.ObservedResult).run(suite)
        record.update(tests_run=result.testsRun, started_ids=result.started_ids,
                      success_ids=result.success_ids, failures=[(x.id(), y) for x, y in result.failures],
                      errors=[(x.id(), y) for x, y in result.errors], skips=[(x.id(), y) for x, y in result.skipped],
                      expected_failures=[(x.id(), y) for x, y in result.expectedFailures],
                      unexpected_successes=[x.id() for x in result.unexpectedSuccesses],
                      status="PASS_METADATA_ONLY")
        require_named(record, expected_commit)
        source.unchanged_head()
    except (Exception, SystemExit) as error:
        record.update(status="FAIL", error=f"{type(error).__name__}: {error}")
    output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return record


def finalize(root: Path, expected_commit: str, output: Path, historical_root: Path):
    require(output.is_absolute() and not output.resolve().is_relative_to(root.resolve()),
            "CI summary must be outside current source")
    record = {"schema": "trnm-pq-current-provider-ci-summary-v4", "result": "FAIL", "status": "HOLD",
              "qualification": dict(provider.QUALIFICATION), "source_commit": expected_commit}
    target = output / "ci-summary-v4.json"
    with target.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    try:
        clock, clock_sha = partitioned.job_clock(output / "job-clock.json", target)
        require(clock["source_head"] == expected_commit, "CI clock belongs to another source")
        elapsed = (time.monotonic_ns() - clock["started_monotonic_ns"]) / 10**9
        record.update(job_clock_sha256=clock_sha, elapsed_before_upload_seconds=elapsed,
                      original_job_timeout_seconds=600, platform_setup_excluded=True,
                      artifact_upload_not_yet_completed=True)
        clock_observation = {"first_step_elapsed_seconds": elapsed, "original_job_timeout_seconds": 600,
                             "platform_setup_and_final_upload_require_original_job_readback": True,
                             "within_first_step_deadline": time.monotonic_ns() <= clock["full_deadline_monotonic_ns"]}
        with (output / "pre-upload-clock.json").open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(clock_observation, indent=2, sort_keys=True) + "\n")
        require(time.monotonic_ns() <= clock["full_deadline_monotonic_ns"], "original full job deadline exceeded")
        stages = historical.strict_json(os.environ["PQ_PROVIDER_STAGE_OUTCOMES"].encode())
        record["stage_outcomes"] = stages
        require_stages(stages)
        retained = read_json(output / "named-controls.json")
        require(retained["schema"] == "trnm-pq-corpus-current-named-observation-v3"
                and retained["status"] == "PASS_METADATA_ONLY" and retained["required_tests"] == 131
                and retained["source_head"] == expected_commit and retained["job_clock_sha256"] == clock_sha
                and retained["run_id"] == clock["run_id"] and retained["run_attempt"] == clock["run_attempt"]
                and retained["all_named_controls_passed"] is True, "original 131 controls did not pass")
        fixture = read_json(output / "fixture-tmpfs.json")
        require(fixture["status"] == "PASS_METADATA_ONLY" and fixture["partitioned_returncode"] == 0
                and fixture["source_head"] == expected_commit and fixture["run_id"] == clock["run_id"]
                and fixture["run_attempt"] == clock["run_attempt"]
                and fixture["cleanup"] == "EMPTY_PRIVATE_ROOT_REMOVED", "original fixture owner is incomplete")
        controls = read_json(output / "provider-controls.json")
        require_named(controls, expected_commit)
        require(controls["invocation"] == {"github_actions": "true", "run_id": clock["run_id"],
                "run_attempt": clock["run_attempt"], "job_clock_sha256": clock_sha},
                "new control record belongs to another invocation")
        source = checked_source(root, expected_commit)
        expected_modules = {"scripts/ci/" + name + ".py": source.identity("scripts/ci/" + name + ".py")
                            for name in ("test_pq_source_provider_candidate_v4", "test_pq_provider_current_ci_v4")}
        require(controls["modules"] == expected_modules, "new controls used different source modules")
        before = historical.read_regular(output, "source-before.json", 65536)
        after = historical.read_regular(output, "source-after.json", 65536)
        require(before == after, "current source before/after records differ")
        identity = historical.strict_json(before)
        require(identity["schema"] == "trnm-ci-source-v1" and identity["kind"] == "head"
                and identity["tested_commit"] == expected_commit and identity["tracked_worktree_verified"] is True,
                "current source record is not the expected complete tracked worktree")
        current = verify_report(historical.read_regular(output, "current-source.json", 4 * 1024 * 1024),
                                inspect_current(root, expected_commit))
        history = verify_report(historical.read_regular(output, "historical-source.json", 4 * 1024 * 1024),
                                inspect_historical(root, historical_root, expected_commit))
        require(identity["tested_tree"] == current["source_tree"], "current source tree binding differs")
        require(time.monotonic_ns() <= clock["full_deadline_monotonic_ns"], "final reread exceeded original deadline")
        record.update(result="PASS", current_provider=current, fixed_historical_source=history,
                      original_named_controls=131, new_named_controls=len(REQUIRED_CONTROLS),
                      elapsed_after_final_reread_seconds=(time.monotonic_ns() - clock["started_monotonic_ns"]) / 10**9)
    except (Exception, SystemExit) as error:
        record["error"] = f"{type(error).__name__}: {error}"
    target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("current", "historical", "controls", "finalize", "remaining"))
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--historical-repo", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "remaining":
            require(args.expected_commit == os.environ["EXPECTED_HEAD"], "clock/source identity differs")
            clock, _ = partitioned.job_clock(args.output / "job-clock.json", args.output / "ci-summary-v4.json")
            print(partitioned.remaining(clock))
            return 0
        if args.operation == "current":
            result = inspect_current(args.repo, args.expected_commit)
        elif args.operation == "historical":
            require(args.historical_repo is not None, "fixed historical worktree required")
            result = inspect_historical(args.repo, args.historical_repo, args.expected_commit)
        elif args.operation == "controls":
            result = run_controls(args.repo, args.expected_commit, args.output)
        else:
            result = finalize(args.repo, args.expected_commit, args.output, args.historical_repo)
    except (Exception, SystemExit) as error:
        result = {"schema": SCHEMA, "result": "FAIL", "status": "HOLD",
                  "error": f"{type(error).__name__}: {error}", "qualification": dict(provider.QUALIFICATION)}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("result") == "PASS" or result.get("status") == "PASS_METADATA_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
