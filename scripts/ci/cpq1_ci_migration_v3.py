#!/usr/bin/env python3
"""Explicit V3 workflow partition; retained V2 contracts keep their own identity."""
from __future__ import annotations
import ast
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import sys

import cpq1_ci_migration_v2 as prior

BASELINE_COMMIT = "0238dcc20039f71b78c34eddfcbc848fd1cf6550"
BASELINE_TREE = "533a79a6d11460dc97c4e8a734c7f5b806103deb"
SELF = "scripts/ci/cpq1_ci_migration_v3.py"
PROFILE = "config/pon/cpq1-orchestration-v3.json"
PROFILE_SHA256 = "763eacf3640a952f6dfdfd87c4d10e8a9f1c5ab01e196d52304178fa1679a207"
SCHEMA = "trnm-cpq1-explicit-ci-migration-v3"
MAX_BYTES = 4 * 1024 * 1024
WORKFLOWS = {
    ".github/workflows/cpq1-full-content.yml": "cc85d0cbd74694cb04bb8cb54d1d7a3fd5a0c3b3e0a5d4d07c39aff0f3cacb9f",
    ".github/workflows/pon-pq-system-continuation.yml": "67a0f6e3c8c2b9340ecc85d63499eaf82e0b9a719e12a15f3a9b0aed596b05b1",
    ".github/workflows/pon-throughput-evidence.yml": "d968dafe4fc3852afabb4b1b952767c5368ecdc5bddd4fc509902be3ea00f4d6",
}
TESTS = {
    "scripts/ci/test_cpq1_current_gate.py": ("cca4687a38926f94303e5286f3491166a9bd53934e338407d37aa5bf5e0b45b8", 8),
    "scripts/ci/test_pq_provider_current_ci_v4.py": ("885375b114737babab882589f94d36736cdf73d6ac1509280257eaf5600daafc", 10),
}
NEW_PATHS = (
    SELF, "scripts/ci/cpq1_provider_current_gate_v3.py", "scripts/ci/run_cpq1_shard_v3.py",
    "scripts/ci/check_cpq1_shards_v3.py", "scripts/ci/test_cpq1_shards_v3.py", PROFILE,
)
ORCHESTRATION = (*NEW_PATHS, *TESTS, *WORKFLOWS)
SHARDS = ("contracts", "libraries", "history-default", "history-all-features", "strict-clippy")
RUNNERS = {"ubuntu-24.04": "X64", "ubuntu-24.04-arm": "ARM64"}
ENVIRONMENT = {"CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "RUST_TEST_THREADS": "1"}
PRESERVED_SOURCE = {
    "scripts/ci/cpq1_ci_migration_v2.py", "scripts/ci/cpq1_provider_current_gate_v2.py",
    "scripts/ci/test_cpq1_provider_current_gate_v2.py", "config/pon/cpq1-provider-current-gate-v2.json",
    "scripts/ci/cpq1_current_gate.py", "scripts/ci/pq_source_reader.py", "scripts/ci/check_pq_research_integration.py",
    "scripts/ci/pq_corpus_current_v2.py", "scripts/ci/check_pq_source_provider_candidate_v4.py",
    "scripts/ci/record_pq_native_command.py",
}
QUALIFICATION = {
    "production_activation": False, "native_profile_qualification_granted": False,
    "whole_chain_pq_qualified": False, "old_cancelled_run_relabelled_pass": False,
    "old_native_evidence_transferred_to_current_commit": False,
}
require = prior.require
MigrationError = prior.MigrationError
GitSnapshot = prior.GitSnapshot
check_execution_identity = prior.check_execution_identity

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def finite(value):
        raise MigrationError("nonfinite JSON value: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=finite)

def read_regular(root, name, limit=MAX_BYTES):
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), "source root is an alias")
    relative = PurePosixPath(name)
    require(type(name) is str and name and not relative.is_absolute()
            and str(relative) == name and "\\" not in name
            and all(x not in ("", ".", "..") for x in name.split("/")), "noncanonical relative path")
    require(type(limit) is int and 0 < limit <= MAX_BYTES, "invalid source read budget")
    current = root
    for part in relative.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), "nonregular source ancestor")
    target = root / name
    descriptor = os.open(target, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "nonregular or oversized source")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        identity = lambda v: (v.st_dev, v.st_ino, v.st_mode, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
        require(identity(before) == identity(os.fstat(descriptor)) == identity(target.lstat())
                and len(raw) == before.st_size, "source changed during bounded read")
        return raw
    finally:
        os.close(descriptor)

def checked_loaded(module, source, relative):
    require(Path(module.__file__).absolute() == source.root / relative, "module loaded from another path")
    require(read_regular(source.root, relative) == source.read(relative), "loaded module is not tested source")

def load_profile(root):
    raw = read_regular(root, PROFILE)
    require(sha(raw) == PROFILE_SHA256, "unreviewed V3 orchestration profile")
    value = strict_json(raw)
    validate_profile(value)
    return value, raw

def validate_profile(value):
    require(type(value) is dict and value.get("schema") == "trnm-cpq1-orchestration-profile-v3"
            and value.get("status") == "HOLD"
            and value.get("scope") == "exact-current-source-orchestration-and-complete-command-records-only",
            "V3 profile identity/scope differs")
    require((value.get("baseline_commit"), value.get("baseline_tree")) == (BASELINE_COMMIT, BASELINE_TREE),
            "actual V2 baseline identity differs")
    require(value.get("original_overall_result") == "cancelled"
            and value.get("original_complete_commands_per_arch") == 18
            and type(value["original_complete_commands_per_arch"]) is int
            and value.get("original_incomplete_commands") == ["native-history-features"]
            and value.get("original_unstarted_commands") == ["format", "strict-clippy"], "original cancellation relabelled")
    require(value.get("runner_architectures") == RUNNERS and value.get("shards") == list(SHARDS)
            and value.get("source_kind") == "head", "current runner/shard/source matrix differs")
    require(value.get("orchestration_paths") == list(ORCHESTRATION), "orchestration domain differs")
    require(type(value.get("preserved_source_sha256")) is dict and set(value["preserved_source_sha256"]) == PRESERVED_SOURCE
            and all(type(d) is str and re.fullmatch(r"[0-9a-f]{64}", d) for d in value["preserved_source_sha256"].values()),
            "preserved guard/module roster differs")
    require(type(value.get("preserved_v2_control_ids")) is list and len(value["preserved_v2_control_ids"]) == 13
            and value["preserved_v2_control_ids"] == sorted(set(value["preserved_v2_control_ids"])),
            "preserved V2 named control inventory differs")
    controls = value.get("new_controls")
    require(type(controls) is dict and set(controls) == {"path", "sha256", "named_test_ids"}
            and controls["path"] == "scripts/ci/test_cpq1_shards_v3.py"
            and type(controls["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", controls["sha256"])
            and type(controls["named_test_ids"]) is list and len(controls["named_test_ids"]) >= 20
            and controls["named_test_ids"] == sorted(set(controls["named_test_ids"])), "current named control inventory differs")
    require(value.get("qualification") == QUALIFICATION
            and all(value["qualification"][key] is False for key in QUALIFICATION), "qualification widened")
    resources = value.get("resources")
    require(resources == {"timeout_minutes_per_native_job": 40, "original_matrix_runner_minutes_upper_bound": 80,
                          "new_matrix_runner_minutes_upper_bound": 400, "aggregate_job_timeout_minutes": 10,
                          "aggregate_cost_unchanged": False, **ENVIRONMENT}
            and resources["aggregate_cost_unchanged"] is False, "resource envelope relabelled")
    provider = value.get("provider", {})
    require(provider.get("version") == "3.5.9" and provider.get("preparations_per_arch") == 5
            and provider.get("independent_implementation_claim") is False
            and provider.get("script_sha256") == "ccdcf7e8bb9871607c73adc78624a607b616c227b7fe581b96c48761a3805bfa"
            and provider.get("archive_sha256") == "603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a",
            "provider baseline silently changed")
    require(set(value.get("workflow_transformations", {})) == set(WORKFLOWS)
            and set(value.get("test_transformations", {})) == set(TESTS), "workflow/test transformation domain differs")
    rows = value.get("commands")
    require(type(rows) is list and len(rows) == 21 and all(type(r) is dict for r in rows), "command roster differs")
    require(len({r.get("label") for r in rows}) == 21, "duplicate original command label")
    for row in rows:
        require(set(row) == {"label", "shard", "original_argv", "current_argv"}
                and row["shard"] in SHARDS and re.fullmatch(r"[a-z][a-z0-9-]*", row["label"]), "invalid command owner")
        require(all(type(a) is list and a and all(type(x) is str and x for x in a)
                    for a in (row["original_argv"], row["current_argv"])), "invalid original/current argv")
        wanted = list(row["original_argv"])
        if row["label"] == "source-integrity":
            require(wanted.count("scripts/ci/cpq1_provider_current_gate_v2.py") == 1, "historical source argv differs")
            wanted[wanted.index("scripts/ci/cpq1_provider_current_gate_v2.py")] = "scripts/ci/cpq1_provider_current_gate_v3.py"
        require(row["current_argv"] == wanted, "undeclared original argv migration")
    expected_owner = {"retained-libraries": "libraries", "retained-feature-libraries": "libraries",
                      "retained-docs": "libraries", "native-history": "history-default",
                      "native-history-features": "history-all-features", "strict-clippy": "strict-clippy"}
    require(all(r["shard"] == expected_owner.get(r["label"], "contracts") for r in rows), "original label owner changed")
    require([len([r for r in rows if r["shard"] == name]) for name in SHARDS] == [15, 3, 1, 1, 1],
            "shard command denominator differs")
    return value

def original_command_roster(raw):
    packages = ("trnm-protocol", "trnm-crypto-primitives", "trnm-data-availability", "trnm-mvcc-fee", "trnm-release-bundle")
    result = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip().startswith("record "):
            continue
        _, label, *tokens = shlex.split(line.strip())
        argv = []
        for token in tokens:
            if token == "${packages[@]}":
                argv.extend(x for package in packages for x in ("-p", package))
            else:
                argv.append("@EXPECTED_COMMIT@" if token == "$EXPECTED_HEAD" else token)
        result.append((label, argv))
    require(len(result) == len({label for label, _ in result}) == 21, "actual original command roster differs")
    return result

def apply_recipe(raw, recipe):
    require(type(recipe) is dict and set(recipe) == {"baseline_sha256", "current_sha256", "changes"}, "recipe fields differ")
    require(sha(raw) == recipe["baseline_sha256"], "actual baseline bytes differ")
    changes = recipe["changes"]
    require(type(changes) is list and len(changes) == 2, "workflow requires two explicit transformations")
    pairs = []
    for row in changes:
        require(type(row) is dict and set(row) == {"before", "after"}
                and all(type(row[k]) is str for k in row), "invalid transformation")
        pairs.append((row["before"].encode(), row["after"].encode()))
    current = prior.apply_exact_substitutions(raw, pairs)
    require(sha(current) == recipe["current_sha256"], "declared current workflow digest differs")
    return current

def compare_workflow_bytes(path, historical, proposed, profile):
    require(path in WORKFLOWS and sha(historical) == WORKFLOWS[path], "actual0238 workflow identity differs")
    recipe = profile["workflow_transformations"][path]
    require(recipe["baseline_sha256"] == WORKFLOWS[path], "workflow baseline relabelled")
    require(proposed == apply_recipe(historical, recipe), "workflow differs beyond explicit V3 transformations")
    if path.endswith("/cpq1-full-content.yml"):
        require(original_command_roster(historical) == [(r["label"], r["original_argv"]) for r in profile["commands"]],
                "profile no longer preserves every original command")
    return {"path": path, "baseline_sha256": sha(historical), "current_sha256": sha(proposed)}

def named_tests(raw):
    return sorted(c.name + "." + f.name for c in ast.parse(raw).body if isinstance(c, ast.ClassDef)
                  for f in c.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_"))

def compare_test_bytes(path, historical, proposed, profile):
    digest, count = TESTS[path]
    require(sha(historical) == digest, "original named control source differs")
    old = b"import cpq1_ci_migration_v2 as migration"
    new = b"import cpq1_ci_migration_v3 as migration"
    expected = prior.apply_exact_substitutions(historical, ((old, new),))
    recipe = profile["test_transformations"][path]
    require(proposed == expected and sha(proposed) == recipe["current_sha256"]
            and recipe["baseline_sha256"] == digest, "control change exceeds explicit helper import")
    names = named_tests(historical)
    require(len(names) == count and names == named_tests(proposed) == recipe["named_test_ids"], "named control denominator changed")
    return {"path": path, "named_control_count": count, "named_control_ids": names}

def trigger_patterns(raw):
    lines = raw.decode().splitlines()
    require(lines.count("  pull_request:") == 1, "pull request owner absent or ambiguous")
    start = lines.index("  pull_request:") + 1
    patterns = []
    for line in lines[start:]:
        if line.strip() and len(line) - len(line.lstrip()) <= 2:
            break
        if line.startswith("      - "):
            patterns.append(line[len("      - "):])
    require(patterns and len(patterns) == len(set(patterns)), "empty or duplicate PR trigger patterns")
    return patterns

def verify_trigger_domain(raw, required_paths):
    patterns = trigger_patterns(raw)
    require(all(any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns) for path in required_paths),
            "bound source input has no workflow trigger")

def historical_workflow(root, path):
    """Original fb77 bytes for all retained literal historical assertions."""
    return prior.historical_workflow(root, path)

def inspect_repository_workflows(root, expected_commit=None):
    root = Path(root).absolute()
    current, baseline = GitSnapshot(root), GitSnapshot(root, BASELINE_COMMIT)
    require((baseline.commit, baseline.tree) == (BASELINE_COMMIT, BASELINE_TREE), "actual0238 tree differs")
    if expected_commit is not None:
        require(current.commit == expected_commit, "workflow owner differs from expected current commit")
    checked_loaded(sys.modules[__name__], current, SELF)
    checked_loaded(prior, current, "scripts/ci/cpq1_ci_migration_v2.py")
    profile, raw = load_profile(root)
    initial = {}
    for path in (*ORCHESTRATION, *profile["preserved_source_sha256"]):
        value = current.read(path)
        require(value == read_regular(root, path), "worktree differs from current Git source: " + path)
        initial[path] = value
    require(initial[PROFILE] == raw, "profile changed during read")
    for path, digest in profile["preserved_source_sha256"].items():
        require(initial[path] == baseline.read(path) and sha(initial[path]) == digest, "preserved V2/guard module changed: " + path)
    workflows = [compare_workflow_bytes(p, baseline.read(p), initial[p], profile) for p in WORKFLOWS]
    controls = [compare_test_bytes(p, baseline.read(p), initial[p], profile) for p in TESTS]
    new_controls = profile["new_controls"]
    require(sha(initial[new_controls["path"]]) == new_controls["sha256"]
            and named_tests(initial[new_controls["path"]]) == new_controls["named_test_ids"], "new control source/ID inventory differs")
    require(named_tests(initial["scripts/ci/test_cpq1_provider_current_gate_v2.py"]) == profile["preserved_v2_control_ids"],
            "preserved V2 control IDs differ")
    for path in WORKFLOWS:
        verify_trigger_domain(initial[path], initial)
    for path, value in initial.items():
        require(read_regular(root, path) == value == current.read(path), "V3 input changed during inspection")
    current.unchanged(); baseline.unchanged()
    return {"schema": SCHEMA, "status": "PASS_MIGRATION_BYTES_ONLY", "source_commit": current.commit,
            "source_tree": current.tree, "baseline_commit": BASELINE_COMMIT,
            "workflow_transformations": workflows, "retained_named_controls": controls,
            "original_main_commands_per_arch": 21, "explicit_source_gate_argv_migrations": 1,
            "qualification": dict(QUALIFICATION)}

def command_argv(row, commit):
    require(type(commit) is str and re.fullmatch(r"[0-9a-f]{40}", commit), "exact commit required")
    return [commit if token == "@EXPECTED_COMMIT@" else token for token in row["current_argv"]]
