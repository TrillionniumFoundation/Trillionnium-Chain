#!/usr/bin/env python3
"""Actual-source CI owner for V4 structural observations; security stays HOLD.

The fixed V1/V2 jobs retain their original controls. This owner binds its own
committed source, strict control roster, full worktree observations and a fresh
V4/V4 execution. Historical or native qualifications cannot transfer here.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import traceback
from types import ModuleType
import unittest

SELF = "scripts/ci/w1_qrom_provider_ci_v4.py"
ADAPTER = "scripts/ci/w1_qrom_current_provider_v4.py"
ADAPTER_SHA256 = "2c0c8dbc82ac44b4019b2e3a45afb82760ab2f5c6226190924bae4d104e73280"
ROSTER = "config/pon/w1-qrom-current-provider-tests-v4.json"
ROSTER_SHA256 = "1bb7ce3ac80fa5f05ef9c5d4a118b7780e9b05a0fbd9bde59b13317e6738c0c2"
OLD_ROSTER = "config/pon/w1-qrom-current-required-tests-v1.json"
OLD_ROSTER_SHA256 = "88a96c11d81b5a5ea7f4d587564b09db0973b95a771068ec02ace8d6c51df363"
WORKFLOW = ".github/workflows/pon-w1-qrom-implementation.yml"
WORKFLOW_HEADER_SHA256 = "f5745fc3927977c77c49bcd8a647c496cd6b28e3f4c228d69e7e30d8774309d3"
V1_JOB_SHA256 = "f88c5e041b943ea39be2de6665e9621b0b6a0c056c44dcae2a6215615eb6b130"
V2_JOB_SHA256 = "fe415336dfe4cc932698d6af749a68bd82144cea0535d69231e20c4b814375da"
CURRENT_JOB_SHA256 = '9c8afa0c4805dad9d20ba642c50b12d1bf4ff088b5a49b0ca79222c8abbf9311'
HISTORICAL_CURRENT_JOB_SHA256 = '2c3b38d1c4a31077eca3b962e73a4265bbe7f1865ffbadf949796124471eb9db'
CURRENT_JOB_TRANSITIONS = [{'before': '  qrom-current-provider-v3:\n', 'after': '  qrom-current-provider-v4:\n', 'count': 1}, {'before': '    name: W1 QROM current V3 structural (${{ matrix.source }}, x64)\n', 'after': '    name: W1 QROM current V4 structural (${{ matrix.source }}, x64)\n', 'count': 1}, {'before': '      - name: Reserve V3 observations for the actual selected source\n', 'after': '      - name: Reserve V4 observations for the actual selected source\n', 'count': 1}, {'before': '          qrom_v3_out="$RUNNER_TEMP/pon-w1-qrom-provider-v3-$SOURCE_KIND-x64-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"\n', 'after': '          qrom_v4_out="$RUNNER_TEMP/pon-w1-qrom-provider-v4-$SOURCE_KIND-x64-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"\n', 'count': 2}, {'before': '          mkdir "$qrom_v3_out"\n', 'after': '          mkdir "$qrom_v4_out"\n', 'count': 1}, {'before': '          printf \'W1_QROM_V3_OUT=%s\\n\' "$qrom_v3_out" >> "$GITHUB_ENV"\n', 'after': '          printf \'W1_QROM_V4_OUT=%s\\n\' "$qrom_v4_out" >> "$GITHUB_ENV"\n', 'count': 1}, {'before': '          printf \'V3 structural re-evaluation on the actual selected Git source, with fresh V4 inspection. Original V1 and V2 positive controls run at separate fixed historical sources. No native, quantum, cryptographic, production or consensus qualification transfers.\\n\' > "$qrom_v3_out/SCOPE.txt"\n', 'after': '          printf \'V4 structural re-evaluation on the actual selected Git source, with fresh V4 inspection. Original V1 and V2 positive controls run at separate fixed historical sources. No native, quantum, cryptographic, production or consensus qualification transfers.\\n\' > "$qrom_v4_out/SCOPE.txt"\n', 'count': 1}, {'before': '          python3 --version > "$qrom_v3_out/python-version.txt" 2>&1\n', 'after': '          python3 --version > "$qrom_v4_out/python-version.txt" 2>&1\n', 'count': 1}, {'before': '      - name: Verify complete actual source before V3 observations\n', 'after': '      - name: Verify complete actual source before V4 observations\n', 'count': 1}, {'before': '          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$W1_QROM_V3_OUT/source-before.json" 2>&1 | tee "$W1_QROM_V3_OUT/source-before.log"\n', 'after': '          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$W1_QROM_V4_OUT/source-before.json" 2>&1 | tee "$W1_QROM_V4_OUT/source-before.log"\n', 'count': 1}, {'before': '          bash scripts/project-preflight.sh --audit 2>&1 | tee "$W1_QROM_V3_OUT/preflight.log"\n', 'after': '          bash scripts/project-preflight.sh --audit 2>&1 | tee "$W1_QROM_V4_OUT/preflight.log"\n', 'count': 1}, {'before': '      - name: Execute preserved mathematics and exact new V3 control rosters\n', 'after': '      - name: Execute preserved mathematics and exact new V4 control rosters\n', 'count': 1}, {'before': '          python3 scripts/ci/w1_qrom_provider_ci_v3.py named --repo-root "$GITHUB_WORKSPACE" --out "$W1_QROM_V3_OUT" --expected-source "$EXPECTED_SOURCE" 2>&1 | tee "$W1_QROM_V3_OUT/named-tests.log"\n', 'after': '          python3 scripts/ci/w1_qrom_provider_ci_v4.py named --repo-root "$GITHUB_WORKSPACE" --out "$W1_QROM_V4_OUT" --expected-source "$EXPECTED_SOURCE" 2>&1 | tee "$W1_QROM_V4_OUT/named-tests.log"\n', 'count': 1}, {'before': '      - name: Observe the actual current V3 source and fresh complete V4 provider\n', 'after': '      - name: Observe the actual current V4 source and fresh complete V4 provider\n', 'count': 1}, {'before': '          python3 scripts/ci/w1_qrom_provider_ci_v3.py observe --repo-root "$GITHUB_WORKSPACE" --out "$W1_QROM_V3_OUT" --expected-source "$EXPECTED_SOURCE" 2>&1 | tee "$W1_QROM_V3_OUT/implementation.log"\n', 'after': '          python3 scripts/ci/w1_qrom_provider_ci_v4.py observe --repo-root "$GITHUB_WORKSPACE" --out "$W1_QROM_V4_OUT" --expected-source "$EXPECTED_SOURCE" 2>&1 | tee "$W1_QROM_V4_OUT/implementation.log"\n', 'count': 1}, {'before': '      - name: Verify complete actual source after V3 observations\n', 'after': '      - name: Verify complete actual source after V4 observations\n', 'count': 1}, {'before': '          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$W1_QROM_V3_OUT/source-after.json" 2>&1 | tee "$W1_QROM_V3_OUT/source-after.log"\n', 'after': '          python3 scripts/ci/verify_ci_source.py "${args[@]}" --output "$W1_QROM_V4_OUT/source-after.json" 2>&1 | tee "$W1_QROM_V4_OUT/source-after.log"\n', 'count': 1}, {'before': '      - name: Require every current V3 source and named observation\n', 'after': '      - name: Require every current V4 source and named observation\n', 'count': 1}, {'before': '          W1_QROM_V3_STEP_RESULTS: ${{ toJSON(steps) }}\n', 'after': '          W1_QROM_V4_STEP_RESULTS: ${{ toJSON(steps) }}\n', 'count': 1}, {'before': '          mkdir -p "$qrom_v3_out"\n', 'after': '          mkdir -p "$qrom_v4_out"\n', 'count': 1}, {'before': '          python3 scripts/ci/w1_qrom_provider_ci_v3.py verify --repo-root "$GITHUB_WORKSPACE" --out "$qrom_v3_out" --kind "$SOURCE_KIND" --expected-source "$EXPECTED_SOURCE" --expected-head "$EXPECTED_HEAD" --expected-base "$EXPECTED_BASE" 2>&1 | tee "$qrom_v3_out/provider-ci-status.log"\n', 'after': '          python3 scripts/ci/w1_qrom_provider_ci_v4.py verify --repo-root "$GITHUB_WORKSPACE" --out "$qrom_v4_out" --kind "$SOURCE_KIND" --expected-source "$EXPECTED_SOURCE" --expected-head "$EXPECTED_HEAD" --expected-base "$EXPECTED_BASE" 2>&1 | tee "$qrom_v4_out/provider-ci-status.log"\n', 'count': 1}, {'before': '      - name: Retain V3 actual source identities and every observation or failure\n', 'after': '      - name: Retain V4 actual source identities and every observation or failure\n', 'count': 1}, {'before': '          name: w1-qrom-current-provider-v3-${{ matrix.source }}-x64-${{ env.EXPECTED_SOURCE }}-${{ github.run_attempt }}\n', 'after': '          name: w1-qrom-current-provider-v4-${{ matrix.source }}-x64-${{ env.EXPECTED_SOURCE }}-${{ github.run_attempt }}\n', 'count': 1}, {'before': '          path: ${{ runner.temp }}/pon-w1-qrom-provider-v3-${{ matrix.source }}-x64-${{ github.run_id }}-${{ github.run_attempt }}/\n', 'after': '          path: ${{ runner.temp }}/pon-w1-qrom-provider-v4-${{ matrix.source }}-x64-${{ github.run_id }}-${{ github.run_attempt }}/\n', 'count': 1}]
HISTORICAL_V2 = "948770dc3cc30e242afe8981d6940780ee961784"
MAX_BYTES = 2 * 1024 * 1024
MATH_MODULES = ("test_w1_control_tree_audit", "test_w1_qrom_conditional_budget",
                "test_w1_fri_transcript_audit")
MODULES = MATH_MODULES + ("test_w1_qrom_current_provider_v4", "test_w1_qrom_provider_ci_v4")
REQUIRED_STAGES = ("observations", "checkout", "source_before", "preflight",
                   "named_tests", "implementation", "source_after")
QUALIFICATION = {
    "production_activation": False, "consensus_admission": False,
    "native_cryptography_qualified": False, "whole_chain_pq_qualified": False,
    "post_quantum_soundness_qualified": False, "complete_w1_soundness_qualified": False,
    "quantum_work_qualified": False, "theorem_applicability_verified": False,
    "old_v2_qualification_transferred": False, "actual_lifetime_failure_bound": None,
}

class ObservationError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise ObservationError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def strict_json(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate JSON key: " + key)
            value[key] = item
        return value
    def invalid(value):
        raise ObservationError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)

def read_regular(root, name):
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), "read root is an alias")
    relative = PurePosixPath(name)
    require(bool(relative.parts) and not relative.is_absolute() and str(relative) == name
            and all(part not in ("", ".", "..") for part in relative.parts), "noncanonical read path")
    current = root
    for part in relative.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), "nonregular read ancestor")
    path = root / name
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_BYTES,
                "nonregular or oversized observation input")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 1)
        after, visible = os.fstat(descriptor), path.lstat()
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        require(identity(before) == identity(after) == identity(visible) and len(raw) == before.st_size,
                "read input changed")
        return raw
    finally:
        os.close(descriptor)

def write_once(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")

def validate_qualification(value):
    require(canonical(value) == canonical(QUALIFICATION), "V4 qualification widened or retyped")

def validate_roster(value, old):
    require(type(value) is dict and set(value) == {
        "schema", "expected_tests", "suites", "preserved_math_sources", "qualification"}, "V4 roster fields")
    require(value["schema"] == "TRNM-W1-QROM-PROVIDER-REQUIRED-TESTS4", "V4 roster identity")
    validate_qualification(value["qualification"])
    require(type(value["suites"]) is list and all(type(row) is dict for row in value["suites"])
            and tuple(row.get("module") for row in value["suites"]) == MODULES, "V4 roster module order")
    all_names = []
    old_suites = {row["module"]: row for row in old["suites"]}
    for row in value["suites"]:
        require(set(row) == {"module", "expected_tests", "tests", "source_sha256"}, "V4 suite fields")
        names, count = row["tests"], row["expected_tests"]
        require(type(count) is int and count > 0 and type(names) is list
                and all(type(name) is str for name in names)
                and names == sorted(set(names)) and len(names) == count
                and all(re.fullmatch(re.escape(row["module"]) + r"\.[A-Za-z_][A-Za-z0-9_]*\.test_[A-Za-z0-9_]+", name)
                        for name in names)
                and type(row["source_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["source_sha256"]),
                "V4 suite names/count/source pin")
        if row["module"] in MATH_MODULES:
            require(names == old_suites[row["module"]]["tests"], "original mathematical controls changed")
        all_names.extend(names)
    require(type(value["expected_tests"]) is int and value["expected_tests"] == len(all_names) == len(set(all_names)),
            "V4 roster total")
    expected_helpers = {"scripts/w1_control_tree_audit.py", "scripts/w1_qrom_conditional_budget.py",
                        "scripts/w1_fri_transcript_audit.py", "scripts/ci/verify_ci_source.py"}
    require(type(value["preserved_math_sources"]) is dict
            and set(value["preserved_math_sources"]) == expected_helpers
            and all(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest)
                    for digest in value["preserved_math_sources"].values()), "preserved helper roster")
    return value

def workflow_blocks(raw):
    workflow = raw.decode("utf-8")
    markers = ("  qrom-historical-implementation:\n", "  qrom-current-implementation:\n",
               "  qrom-current-provider-v4:\n")
    require(all(workflow.count(marker) == 1 for marker in markers), "source owner layout differs")
    positions = [workflow.index(marker) for marker in markers]
    require(positions == sorted(positions), "source owner order differs")
    return (workflow[positions[0]:positions[1]], workflow[positions[1]:positions[2]], workflow[positions[2]:])

def predecessor_current_job(text):
    require(sha(text.encode()) == CURRENT_JOB_SHA256, "unreviewed current V4 job")
    for row in reversed(CURRENT_JOB_TRANSITIONS):
        require(text.count(row["after"]) == row["count"], "ambiguous current job migration")
        text = text.replace(row["after"], row["before"])
    require(sha(text.encode()) == HISTORICAL_CURRENT_JOB_SHA256, "historical V3 job differs")
    return text

def validate_workflow(raw):
    header = raw.decode("utf-8").split("  qrom-historical-implementation:\n", 1)[0]
    require(sha(header.encode()) == WORKFLOW_HEADER_SHA256, "current source trigger or workflow header changed")
    blocks = workflow_blocks(raw)
    predecessor_current_job(blocks[2])
    for block, expected in zip(blocks, (V1_JOB_SHA256, V2_JOB_SHA256, CURRENT_JOB_SHA256)):
        require(sha(block.encode()) == expected, "historical gates or current routing changed")
    require("EXPECTED_SOURCE: " + HISTORICAL_V2 in blocks[1]
            and "EXPECTED_HEAD: " + HISTORICAL_V2 in blocks[1]
            and "SOURCE_KIND: head" in blocks[1] and "matrix:" not in blocks[1], "historical V2 source is not fixed")

def load_owner(root, expected):
    root = Path(root).absolute()
    require(Path(__file__).absolute() == root / SELF, "CI owner executed from another path")
    adapter_raw = read_regular(root, ADAPTER)
    require(sha(adapter_raw) == ADAPTER_SHA256, "reviewed V4 adapter changed")
    adapter = ModuleType("_qrom_ci_v4_adapter")
    adapter.__file__ = str(root / ADAPTER)
    exec(compile(adapter_raw, adapter.__file__, "exec"), adapter.__dict__)
    provider, provider_raw = adapter.checked_module(root, adapter.V4_PATH, adapter.V4_SHA256, "_qrom_ci_v4_provider")
    source = provider.GitSource(root, "HEAD")
    adapter.validate_execution_identity(source.commit, source.tree, expected)
    roster_raw, old_raw = read_regular(root, ROSTER), read_regular(root, OLD_ROSTER)
    require(sha(roster_raw) == ROSTER_SHA256 and sha(old_raw) == OLD_ROSTER_SHA256, "reviewed named roster changed")
    roster = validate_roster(strict_json(roster_raw), strict_json(old_raw))
    paths = {SELF, ADAPTER, ROSTER, OLD_ROSTER, WORKFLOW, adapter.V4_PATH,
             *roster["preserved_math_sources"], *("scripts/ci/" + row["module"] + ".py" for row in roster["suites"])}
    identities = {}
    for path in sorted(paths):
        working = read_regular(root, path)
        require(source.read(path) == working, "CI execution source differs from actual commit: " + path)
        identities[path] = source.identity(path)
    for path, digest in roster["preserved_math_sources"].items():
        require(identities[path]["sha256"] == digest, "preserved mathematical helper changed")
    for row in roster["suites"]:
        require(identities["scripts/ci/" + row["module"] + ".py"]["sha256"] == row["source_sha256"],
                "named test execution source changed")
    require(source.read(adapter.V4_PATH) == provider_raw, "actual V4 source changed")
    validate_workflow(read_regular(root, WORKFLOW))
    source.unchanged_head()
    return adapter, source, roster, roster_raw, identities

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

class ObservedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids, self.success_ids = [], []
    def startTest(self, test):
        self.started_ids.append(test.id())
        super().startTest(test)
    def addSuccess(self, test):
        self.success_ids.append(test.id())
        super().addSuccess(test)

def execute_named(root, roster, stream):
    records = []
    for required in roster["suites"]:
        row = {"module": required["module"], "expected_ids": required["tests"], "passed": False}
        try:
            loader = unittest.TestLoader()
            suite = loader.discover(str(root / "scripts/ci"), pattern=required["module"] + ".py")
            registered = [case.id() for case in flatten(suite)]
            row.update(registered_ids=registered, loader_errors=list(loader.errors))
            require(not loader.errors and Counter(registered) == Counter(required["tests"]), "complete module registry differs")
            result = unittest.TextTestRunner(stream=stream, verbosity=2, descriptions=False,
                                             resultclass=ObservedResult).run(suite)
            row.update(tests_run=result.testsRun, started_ids=result.started_ids, success_ids=result.success_ids,
                       skipped=[(case.id(), why) for case, why in result.skipped],
                       failures=[(case.id(), why) for case, why in result.failures],
                       errors=[(case.id(), why) for case, why in result.errors],
                       expected_failures=[(case.id(), why) for case, why in result.expectedFailures],
                       unexpected_successes=[case.id() for case in result.unexpectedSuccesses])
            row["passed"] = (result.wasSuccessful() and result.testsRun == required["expected_tests"]
                and Counter(result.started_ids) == Counter(required["tests"])
                and Counter(result.success_ids) == Counter(required["tests"])
                and not result.skipped and not result.expectedFailures and not result.unexpectedSuccesses)
        except (Exception, SystemExit) as error:
            row["exception"] = str(error)
            traceback.print_exc(file=stream)
        records.append(row)
    return {"schema": "TRNM-W1-QROM-PROVIDER-NAMED-OBSERVATION4", "roster_sha256": ROSTER_SHA256,
            "required_tests": roster["expected_tests"], "suites": records,
            "all_named_controls_passed": all(row["passed"] is True for row in records),
            "qualification": dict(QUALIFICATION)}

def validate_named(report, roster):
    require(report.get("schema") == "TRNM-W1-QROM-PROVIDER-NAMED-OBSERVATION4"
            and report.get("roster_sha256") == ROSTER_SHA256
            and type(report.get("required_tests")) is int and report["required_tests"] == roster["expected_tests"]
            and report.get("all_named_controls_passed") is True, "named observation identity or result")
    validate_qualification(report.get("qualification"))
    rows = report.get("suites")
    require(type(rows) is list and len(rows) == len(roster["suites"]), "named suite count")
    for observed, required in zip(rows, roster["suites"]):
        require(type(observed) is dict and observed.get("module") == required["module"]
                and observed.get("expected_ids") == required["tests"] and observed.get("passed") is True
                and type(observed.get("tests_run")) is int and observed["tests_run"] == required["expected_tests"],
                "named suite identity or denominator")
        for field in ("registered_ids", "started_ids", "success_ids"):
            require(type(observed.get(field)) is list and all(type(name) is str for name in observed[field])
                    and Counter(observed[field]) == Counter(required["tests"]), "incomplete or repeated named control: " + field)
        require(all(observed.get(field) == [] for field in ("loader_errors", "skipped", "failures", "errors",
                    "expected_failures", "unexpected_successes")) and "exception" not in observed,
                "failed, skipped or missing named control")

def validate_source(before, after, kind, source, head, base):
    require(kind in ("head", "prospective-merge") and canonical(before) == canonical(after), "complete source observations differ")
    require(before.get("schema") == "trnm-ci-source-v1" and before.get("kind") == kind
            and before.get("tested_commit") == source and before.get("candidate") == head
            and before.get("tracked_worktree_verified") is True
            and before.get("tests_executed_by_identity_check") is False
            and all(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value)
                    for value in (source, head, before.get("tested_tree")))
            and all(type(before.get(key)) is int and before[key] > 0 for key in ("tracked_entries", "tracked_bytes")),
            "complete tested source identity missing")
    if kind == "head":
        require(source == head and before.get("base") is None and before.get("prospective_merge") is None,
                "head source identity differs")
    else:
        require(type(base) is str and re.fullmatch(r"[0-9a-f]{40}", base)
                and before.get("base") == base and before.get("prospective_merge") == source,
                "prospective merge source identity differs")

def failed_stages(steps):
    require(type(steps) is dict, "stage report must be an object")
    return [name for name in REQUIRED_STAGES if type(steps.get(name)) is not dict
            or steps[name].get("outcome") != "success" or steps[name].get("conclusion") != "success"]

def validate_structural(report, source, tree):
    require(report.get("schema") == "TRNM-W1-QROM-CURRENT-PROVIDER-OBSERVATION4"
            and report.get("result") == "CURRENT_PROVIDER_STRUCTURAL_REEVALUATION" and report.get("status") == "HOLD"
            and report.get("source_commit") == source and report.get("source_tree") == tree,
            "current structural identity differs")
    validate_qualification(report.get("qualification"))
    require(report.get("whole_worktree_source_certified") is False and report.get("native_program_executed") is False
            and report.get("fresh_cryptographic_verification") is False
            and report.get("historical_positive_test_replay_established") is False,
            "structural scope widened")

def verify(root, out, kind, expected, head, base, steps):
    missing, errors, identities = failed_stages(steps), [], {}
    if missing:
        errors.append("failed or skipped stages: " + ", ".join(missing))
    try:
        adapter, source, roster, roster_raw, bound = load_owner(root, expected)
        require(read_regular(out, "required-tests.json") == roster_raw, "retained roster changed")
        names_raw = read_regular(out, "named-tests.json")
        names = strict_json(names_raw)
        validate_named(names, roster)
        require(names.get("source_commit") == source.commit and names.get("source_tree") == source.tree
                and canonical(names.get("execution_source_identities")) == canonical(bound), "named controls source binding differs")
        before = strict_json(read_regular(out, "source-before.json"))
        after = strict_json(read_regular(out, "source-after.json"))
        validate_source(before, after, kind, expected, head, base)
        require(before["tested_tree"] == source.tree, "actual source tree differs from full source guard")
        retained_raw = read_regular(out, "implementation.json")
        retained = strict_json(retained_raw)
        validate_structural(retained, source.commit, source.tree)
        fresh = adapter.inspect(root, expected)
        require(canonical(retained) == canonical(fresh), "retained observation differs from fresh actual current-V4 and provider-V4 inspection")
        _, again, _, _, bound_after = load_owner(root, expected)
        require(source.tree == again.tree and canonical(bound) == canonical(bound_after), "CI execution source changed")
        identities = {"full_source_before_after": before, "execution_source_identities": bound,
                      "named_tests_sha256": sha(names_raw), "implementation_sha256": sha(retained_raw),
                      "required_named_controls": roster["expected_tests"], "fresh_current_v4_and_provider_v4_inspection_completed": True}
    except (Exception, SystemExit) as error:
        errors.append(str(error))
    report = {"schema": "TRNM-W1-QROM-PROVIDER-CI-OBSERVATION4", "expected_source": expected,
              "expected_candidate": head, "expected_base": base, "source_kind": kind,
              "required_stages": list(REQUIRED_STAGES), "steps": steps, "failed_or_skipped_stages": missing,
              "validation_errors": errors, "all_required_current_observations_passed": not errors,
              "result": "STRUCTURAL_OBSERVATIONS_COMPLETE" if not errors else "REFUSE", "status": "HOLD",
              "scope": "actual-source V4 structural CI; fixed historical replays and native qualification are separate",
              "identities": identities, "qualification": dict(QUALIFICATION)}
    write_once(out / "provider-ci-status.json", report)
    require(not errors, "; ".join(errors))
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("named", "observe", "verify"))
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-source", required=True)
    parser.add_argument("--kind", choices=("head", "prospective-merge"))
    parser.add_argument("--expected-head")
    parser.add_argument("--expected-base")
    args = parser.parse_args()
    root, out = args.repo_root.absolute(), args.out.absolute()
    try:
        require(root == root.resolve(strict=True) and out == out.resolve(strict=True)
                and out.is_dir() and root != out and root not in out.parents, "canonical external output directory required")
        if args.command == "verify":
            steps = strict_json(os.environ["W1_QROM_V4_STEP_RESULTS"])
            verify(root, out, args.kind, args.expected_source, args.expected_head, args.expected_base, steps)
        else:
            adapter, source, roster, roster_raw, bound = load_owner(root, args.expected_source)
            if args.command == "named":
                with (out / "required-tests.json").open("xb") as stream:
                    stream.write(roster_raw)
                report = execute_named(root, roster, sys.stderr)
                report.update(source_commit=source.commit, source_tree=source.tree, execution_source_identities=bound)
                write_once(out / "named-tests.json", report)
                validate_named(report, roster)
            else:
                write_once(out / "implementation.json", adapter.inspect(root, args.expected_source))
            _, again, _, _, after = load_owner(root, args.expected_source)
            require(source.tree == again.tree and canonical(bound) == canonical(after), "CI execution source changed")
        print("Actual-source V4 structural observation completed; security and native qualification remain HOLD.")
        return 0
    except (Exception, SystemExit) as error:
        print(json.dumps({"schema": "TRNM-W1-QROM-PROVIDER-CI-ERROR4", "result": "REFUSE", "status": "HOLD",
                          "reason": str(error), "qualification": QUALIFICATION}, sort_keys=True), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
