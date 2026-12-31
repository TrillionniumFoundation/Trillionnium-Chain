#!/usr/bin/env python3
"""Current V65 metadata gate: exact controls and two independent real captures."""
from __future__ import annotations

import argparse
import importlib
import os
from pathlib import Path
import platform
import re
import sys
import unittest

import hia_exact_ci_graph_v65 as observed
import hia_current_cargo_graph_v48_v65 as producer

SELF = "scripts/ci/run_current_cargo_metadata_v65.py"
WORKFLOW = ".github/workflows/hia-current-cargo-graph-v65.yml"
REPOSITORY = "TrillionniumFoundation/Trillionnium-Chain"
REF = "refs/heads/feature/chain-hia-native"
SCHEMA = "trnm.current-cargo-metadata-gate.v65"
CONTROL_CLASSES = ("V65GraphControls", "V65PhysicalControls")


def require(condition, message):
    if not condition:
        raise ValueError("Current V65 metadata gate: " + message)


def validate_hosted_context(head, environment, event):
    require(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head) is not None,
            "literal hosted head required")
    require(environment.get("GITHUB_ACTIONS") == "true"
            and environment.get("GITHUB_REPOSITORY") == REPOSITORY
            and environment.get("GITHUB_REF") == REF
            and environment.get("GITHUB_SHA") == head
            and environment.get("GITHUB_WORKFLOW_SHA") == head
            and environment.get("GITHUB_WORKFLOW_REF") == REPOSITORY + "/" + WORKFLOW + "@" + REF,
            "exact hosted repository/ref/head/workflow differs")
    name = environment.get("GITHUB_EVENT_NAME")
    require(name in ("push", "workflow_dispatch"), "historical or unrelated event cannot qualify current V65")
    require(type(event) is dict and type(event.get("repository")) is dict
            and event["repository"].get("full_name") == REPOSITORY, "hosted event repository differs")
    if name == "push":
        require(event.get("ref") == REF and event.get("after") == head
                and event.get("deleted") is False, "hosted push source identity differs")
    else:
        require(event.get("ref") in (REF, REF.removeprefix("refs/heads/")),
                "hosted dispatch branch differs")
    run, attempt = environment.get("GITHUB_RUN_ID", ""), environment.get("GITHUB_RUN_ATTEMPT", "")
    require(re.fullmatch(r"[1-9][0-9]*", run) is not None
            and re.fullmatch(r"[1-9][0-9]*", attempt) is not None,
            "real hosted run identity required")
    return {"repository": REPOSITORY, "ref": REF, "head": head, "workflow": WORKFLOW,
            "event": name, "run_id": run, "run_attempt": attempt,
            "run_url": "https://github.com/" + REPOSITORY + "/actions/runs/" + run}


def hosted_binding(root, head, mode):
    arch = platform.machine()
    require(platform.system() == "Linux" and arch in ("x86_64", "aarch64"),
            "supported Linux metadata architecture required")
    require(observed.git(root, "rev-parse", "HEAD") == head, "actual current Git head differs")
    if mode == "local":
        return arch, None
    require(mode == "hosted", "explicit local or hosted metadata mode required")
    environment = dict(os.environ)
    raw = observed.retained.read_regular(Path(environment["GITHUB_EVENT_PATH"]), 4 << 20)
    result = validate_hosted_context(head, environment, observed.strict_json(raw))
    require(Path(environment["GITHUB_WORKSPACE"]).resolve(strict=True) == root
            and environment.get("RUNNER_OS") == "Linux"
            and environment.get("RUNNER_ARCH") == {"x86_64": "X64", "aarch64": "ARM64"}[arch],
            "actual hosted workspace or architecture differs")
    return arch, {**result, "event_identity": observed.identity(raw)}


def _cases(suite):
    result = []
    for item in suite:
        result.extend(_cases(item) if isinstance(item, unittest.TestSuite) else [item])
    return result


def control_suite(root):
    module = importlib.import_module("test_hia_exact_ci_graph_v65")
    require(Path(module.__file__).resolve(strict=True)
            == root / "scripts/ci/test_hia_exact_ci_graph_v65.py", "control module belongs to another source root")
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(getattr(module, name)) for name in CONTROL_CLASSES)
    ids = [case.id() for case in _cases(suite)]
    require(not loader.errors and len(ids) == len(set(ids)) == 26,
            "complete 26-control method roster differs")
    return suite, ids


def run_controls(root, output):
    suite, expected = control_suite(root)
    started, succeeded = [], []

    class Result(unittest.TextTestResult):
        def startTest(self, case):
            started.append(case.id())
            super().startTest(case)

        def addSuccess(self, case):
            succeeded.append(case.id())
            super().addSuccess(case)

    log = output / "controls.log"
    with log.open("x", encoding="utf-8") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2, resultclass=Result).run(suite)
    record = {
        "schema": "trnm.current-cargo-metadata-controls.v65", "expected_ids": expected,
        "started_ids": started, "successful_ids": succeeded, "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors), "skips": len(result.skipped),
        "expected_failures": len(result.expectedFailures), "unexpected_successes": len(result.unexpectedSuccesses),
        "log": {"path": "controls.log", **observed.identity(observed.retained.read_regular(log, 8 << 20))},
        "status": "PASS" if result.wasSuccessful() and started == succeeded == expected
                  and result.testsRun == 26 and not result.skipped and not result.expectedFailures else "FAIL",
    }
    observed.core._write_json(output / "controls.json", record, exclusive=True)
    require(record["status"] == "PASS", "complete real V65 control execution failed or skipped")
    return record


def validate_pair(first, second, mode, head):
    require(mode in ("replay", "local", "hosted"), "observation role differs")
    committed = mode != "replay"
    expected_status = ("PASS_EXACT_COMMITTED_V65_EIGHT_METADATA_GRAPHS" if committed else
                       "PASS_V65_EIGHT_ACTUAL_METADATA_REPLAY_NOT_COMMITTED_QUALIFICATION")
    for receipt in (first, second):
        require(receipt["schema"] == "trnm.current-cargo-graph-capture.v65"
                and receipt["mode"] == mode and receipt["status"] == expected_status
                and receipt["metadata_command_count"] == 8
                and receipt["input_base_head"] == head
                and receipt["exact_committed_current_qualified"] is committed
                and all(receipt.get(name) is value for name, value in observed.FALSE_CLAIMS.items()),
                "actual observation role/head/scope differs")
        require(receipt["source_before"] == receipt["source_after"]
                and receipt["runner_sources_before"] == receipt["runner_sources_after"]
                and receipt["tools_before"] == receipt["tools_after"]
                and receipt["registry_archives_before"] == receipt["registry_archives_after"],
                "observation interval differs")
    require(first["source_after"] == second["source_before"]
            and first["runner_sources_after"] == second["runner_sources_before"]
            and first["tools_after"] == second["tools_before"]
            and first["registry_archives_after"] == second["registry_archives_before"]
            and first["graph_summaries"] == second["graph_summaries"],
            "independent metadata observations belong to different source/tool/graph intervals")
    return {"actual_metadata_commands": 16, "observation_count": 2,
            "same_complete_source_interval": True, "same_complete_graphs": True,
            "exact_committed_current_qualified": committed}


def run(root, old_root, home, head, output, mode):
    require(mode in ("replay", "local", "hosted"), "unreviewed gate mode")
    require((head is not None) == (mode != "replay"), "committed gate requires a literal head")
    require(Path(__file__).resolve(strict=True) == root / SELF, "executing gate belongs to another source root")
    observed.core._fresh_output(output, root, old_root)
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": SCHEMA, "status": "RUNNING", "mode": mode, **observed.FALSE_CLAIMS,
              "exact_committed_current_qualified": False, "producer_reader_executed": False}
    observed.core._write_json(output / "gate.json", report)
    try:
        actual_head = observed._roots(root, old_root, head, mode != "replay")
        if mode != "replay":
            report["metadata_host_architecture"], report["hosted_interval"] = hosted_binding(root, actual_head, mode)
        before_document, before_graphs = observed.authority(root)
        report["input_head"] = actual_head
        report["controls"] = run_controls(root, output)
        observations = []
        for number in (1, 2):
            path = output / ("observation-" + str(number))
            if mode == "replay":
                observed.replay(root, old_root, home, path)
            else:
                observed.verify(root, old_root, home, head, path, mode)
            raw = observed.retained.read_regular(path / "capture.json", 16 << 20)
            receipt = observed.strict_json(raw)
            observed.core._readback_commands(path, receipt)
            observations.append(receipt)
            report.setdefault("observations", []).append({
                "path": str(path.relative_to(output) / "capture.json"), **observed.identity(raw)})
        report["independent_observations"] = validate_pair(*observations, mode, actual_head)
        require(observed.authority(root) == (before_document, before_graphs),
                "complete authority changed during the current gate")
        command = next(row for row in observations[0]["commands"] if row["key"] == "current_workspace_default")
        metadata = observed.strict_json(observed.retained.read_regular(
            output / "observation-1" / command["stdout"]["path"], 32 << 20))
        if mode != "replay":
            graph = producer.admit(root, head)
            report["producer_metadata"] = producer.validate_metadata(root, graph, metadata, home)
            report["producer_reader_executed"] = True
        else:
            normalized = observed.core.v49.normalize(metadata, root / "trillionnium", home)
            require(normalized == before_graphs["current_workspace_default"],
                    "actual replay default graph differs")
        require(observed._roots(root, old_root, actual_head, mode != "replay") == actual_head,
                "current gate Git interval changed")
        if mode != "replay":
            require(hosted_binding(root, actual_head, mode)
                    == (report["metadata_host_architecture"], report["hosted_interval"]),
                    "complete gate hosted interval changed")
        report.update(status=("PASS_EXACT_COMMITTED_CURRENT_CARGO_METADATA_V65" if mode != "replay" else
                              "PASS_CURRENT_CARGO_METADATA_V65_REPLAY_NOT_COMMITTED_QUALIFICATION"),
                      exact_committed_current_qualified=mode != "replay")
        observed.core._write_json(output / "gate.json", report)
        return report
    except Exception as error:
        report.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        observed.core._write_json(output / "gate.json", report)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--head")
    parser.add_argument("--mode", choices=("replay", "local", "hosted"), default="local")
    args = parser.parse_args()
    root, old_root, home = (value.resolve(strict=True) for value in (args.root, args.historical_root, args.cargo_home))
    report = run(root, old_root, home, args.head, args.output.absolute(), args.mode)
    print(report["status"])


if __name__ == "__main__":
    main()
