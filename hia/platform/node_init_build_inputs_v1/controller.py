"""Source-bound entry; legacy preparation and current qualification have separate roles."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import build_inputs as policy
import c_builds

SCHEMA = "trnm.node-init.build-input-closure.v2"
PREPARED_SCHEMA = "trnm.node-init.build-input-prepared.v2"
PLAN_SCHEMA = "trnm.node-init.build-input-plan.v2"
CURRENT_EXECUTION_SCHEMA = "trnm.node-init.build-input-current-execution.v1"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), **policy.identity(raw)}


def new_output(root, output):
    output = Path(output)
    policy.require(output.is_absolute() and ".." not in output.parts
                   and output.parent.resolve() == output.parent and output.parent.is_dir()
                   and not output.exists() and not output.is_symlink()
                   and not output.is_relative_to(root), "output must be fresh and external")
    output.mkdir(mode=0o700)
    return output


def spawn_checked_process(root, output, argv, label, report, command_key="legacy_command"):
    directory = output / label
    directory.mkdir(mode=0o700)
    cache = directory / "python-import-cache"
    cache.mkdir(mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               PYTHONPYCACHEPREFIX=str(cache))
    record = {"argv": [str(x) for x in argv], "cwd": str(root), "returncode": None,
              "fresh_python_process": True, "original_inner_deadlines_unchanged": True}
    started = time.monotonic()
    try:
        with (directory / "stdout.raw").open("xb") as out, (directory / "stderr.raw").open("xb") as err:
            completed = subprocess.run(record["argv"], cwd=root, env=env, stdout=out,
                                       stderr=err, check=False)
            record["returncode"] = completed.returncode
    except BaseException as error:
        record["launch_or_wait_error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        record["seconds"] = time.monotonic() - started
        for name in ("stdout", "stderr"):
            path = directory / (name + ".raw")
            if path.exists():
                record[name] = {"path": str(path), **policy.identity(policy.regular_bytes(path))}
        save(directory / "command.json", record)
        report[command_key] = record
    policy.require(record["returncode"] == 0, "original executor returned nonzero")


def operation(root, output, name, action):
    root = policy.canonical_root(root)
    policy.require(Path(__file__).resolve() == root / policy.POLICY_FILES[1],
                   "controller does not belong to checkout")
    policy.require(Path(c_builds.__file__).resolve() == root / policy.C_BUILD_CHECKER,
                   "C build checker does not belong to checkout")
    output = new_output(root, output)
    report = {"schema": SCHEMA, "operation": name, "status": "FAIL",
              "root": str(root), "output": str(output),
              "original_native_qualification_attempted": False,
              "current_native_qualification_attempted": False,
              "all_eight_c_qualified": False, "c_build_inputs_interval_unchanged": False,
              "complete_input_requalification_accepted": False,
              "general_sqlite_bounded_api_qualified": False,
              "whole_node_qualified": False, "production_activation": False}
    error = None
    before = None
    accepted = None
    try:
        before = policy.capture_policy_sources(root)
        report["policy_before"] = before
        report["python_before"] = policy.fixed_python()
        accepted = action(root, output, before, report)
    except BaseException as failure:
        error = failure
        report["error"] = {"type": type(failure).__name__, "message": str(failure),
                           "traceback": traceback.format_exc()}
    finally:
        if before is not None:
            try:
                report["policy_after"] = policy.require_interval(root, before)
                report["python_after"] = policy.fixed_python()
                policy.require(report["python_before"] == report["python_after"],
                               "Python executable changed")
                if "publication_before" in report:
                    report["publication_after"] = policy.publication_snapshot(root, before)
                    policy.require(report["publication_after"] == report["publication_before"],
                                   "publication changed during operation")
                for input_name, expected in report.get("external_inputs", {}).items():
                    policy.require(policy.identity(policy.regular_bytes(Path(input_name))) == expected,
                                   "external input changed: " + input_name)
                report["policy_interval_unchanged"] = True
                if "c_build_witnesses" in report:
                    report["c_build_inputs_interval_unchanged"] = True
            except BaseException as failure:
                report["all_eight_c_qualified"] = False
                report["c_build_inputs_interval_unchanged"] = False
                report["after_error"] = {"type": type(failure).__name__, "message": str(failure)}
                if error is None:
                    error = failure
        if error is None:
            if name == "run-qualification" and accepted == "PASS":
                if (report.get("current_status") == "PASS"
                        and report.get("all_eight_c_qualified") is True
                        and report.get("c_build_inputs_interval_unchanged") is True):
                    report["complete_input_requalification_accepted"] = True
                else:
                    error = policy.PolicyError("Complete input acceptance requires current qualification and all eight C builds")
                    report["error"] = {"type": "PolicyError", "message": str(error)}
            if isinstance(accepted, str) and error is None:
                report["status"] = accepted
            elif not isinstance(accepted, str):
                error = policy.PolicyError("operation has no terminal acceptance")
                report["error"] = {"type": "PolicyError", "message": str(error)}
        save(output / "policy-result.json", report)
    if error is not None:
        raise error
    return report

def read_input(path, report):
    path = Path(path)
    raw = policy.regular_bytes(path)
    hold_inputs(report, {str(path): policy.identity(raw)})
    return raw


def hold_inputs(report, entries):
    held = report.setdefault("external_inputs", {})
    for name, pin in entries.items():
        policy.require(name not in held or held[name] == pin,
                       "External input changed between observations: " + name)
        held.setdefault(name, pin)


def prepare_publication(root, output, compiler, install=False, expected_existing=None):
    def action(root, output, before, report):
        compiler_path = Path(compiler)
        policy.require(compiler_path.is_absolute(), "compiler path must be absolute")
        policy.require(not expected_existing or install, "prior installer requires install")
        legacy = output / "legacy-publication"
        argv = [report["python_before"]["path"], str(root / policy.LEGACY_PUBLISHER),
                "--root", str(root), "--output-dir", str(legacy),
                "--compiler", str(compiler_path), "--compiler-sha256", COMPILER_SHA]
        for name in policy.MANDATORY_CALLERS:
            argv += ["--caller-source", name]
        if install:
            argv.append("--install")
        if expected_existing:
            read_input(expected_existing, report)
            argv += ["--expected-existing", str(expected_existing)]
        spawn_checked_process(root, output, argv, "publisher-process", report)
        raw = policy.regular_bytes(legacy / "result.json")
        result = policy.strict_json(raw)
        wanted = "INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED"
        policy.require(result.get("schema") == "trnm.node-init-io.complete-cleanup-source-bound-installation.v2"
                       and result.get("status") == wanted, "original publisher did not accept")
        for name, expected in before.items():
            policy.require(result.get("source_map", {}).get(name) == expected,
                           "original publisher omitted input: " + name)
        policy.require(set(policy.MANDATORY_CALLERS) <= set(result.get("caller_sources", [])),
                       "original publisher omitted mandatory additional callers")
        prepared_manifest = legacy / "prepared" / policy.MANIFEST
        manifest_raw = policy.regular_bytes(prepared_manifest)
        policy.validate_manifest(manifest_raw, before)
        policy.require(result["publication"].get("node_init_io_selfhost.manifest.json")
                       == policy.identity(manifest_raw), "generated manifest receipt differs")
        if install:
            policy.require(policy.regular_bytes(root / policy.MANIFEST) == manifest_raw,
                           "installed manifest differs from generated original")
        report.update(original_result={"path": str(legacy / "result.json"), **policy.identity(raw)},
                      original_status=result["status"], mandatory_additional_callers=list(policy.MANDATORY_CALLERS),
                      generated_manifest={"path": str(prepared_manifest), **policy.identity(manifest_raw)})
        return wanted
    return operation(root, output, "publication", action)


def make_outer_plan(root, output, run_output, prepared):
    return {"schema": PLAN_SCHEMA, "legacy_plan_not_rewritten": True,
            "prepared": prepared,
            "run_command": [policy.fixed_python()["path"], str(root / policy.POLICY_FILES[1]),
                            "run", "--root", str(root), "--output", str(run_output),
                            "--prepared", prepared["path"], "--prepared-sha256", prepared["sha256"]]}


def current_execution(root, before, legacy_argv):
    """Bind one explicit checked-in successor without changing the old plan."""
    policy.require(legacy_argv[1] == str(root / policy.LEGACY_QUALIFIER),
                   "retained execution source differs")
    argv = list(legacy_argv)
    argv[1] = str(root / policy.CURRENT_QUALIFIER)
    return {"schema": CURRENT_EXECUTION_SCHEMA, "argv": argv,
            "qualifier": {"path": policy.CURRENT_QUALIFIER, **before[policy.CURRENT_QUALIFIER]},
            "result_schema": policy.CURRENT_RESULT_SCHEMA,
            "retained_qualifier": {"path": policy.LEGACY_QUALIFIER,
                                   **policy.FROZEN_FILES[policy.LEGACY_QUALIFIER]},
            "retained_plan_role": "original-command-plan-and-source-contract",
            "retained_plan_modified": False, "legacy_qualifier_executed": False}


def prepare_qualification(root, output, run_output, environment_json=None):
    def action(root, output, before, report):
        destination = Path(run_output)
        policy.require(destination.is_absolute() and ".." not in destination.parts
                       and destination.parent.resolve() == destination.parent
                       and destination.parent.is_dir() and not destination.exists()
                       and not destination.is_symlink() and not destination.is_relative_to(root)
                       and not destination.is_relative_to(output), "run output must be new and external")
        report["publication_before"] = policy.publication_snapshot(root, before)
        plan_dir = output / "legacy-plan"
        argv = [report["python_before"]["path"], str(root / policy.LEGACY_CONTROLLER),
                "prepare", "--root", str(root), "--plan-dir", str(plan_dir),
                "--run-output", str(destination / "legacy-run")]
        if environment_json:
            read_input(environment_json, report)
            argv += ["--environment-json", str(environment_json)]
        spawn_checked_process(root, output, argv, "prepare-process", report)
        result_raw = policy.regular_bytes(plan_dir / "result.json")
        result = policy.strict_json(result_raw)
        policy.require(result.get("schema") == "trnm.node-init-cleanup.prepared-plan.v2"
                       and result.get("status") == "PREPARED_NOT_EXECUTED", "old prepare did not accept")
        contract_path = plan_dir / "source-contract.json"
        contract_raw = policy.regular_bytes(contract_path)
        policy.validate_source_contract(root, contract_raw, before)
        plan_raw = policy.regular_bytes(plan_dir / "plan.json")
        plan = policy.strict_json(plan_raw)
        contract_identity = {"path": str(contract_path), **policy.identity(contract_raw)}
        expected = [report["python_before"]["path"], str(root / policy.LEGACY_QUALIFIER),
                    "--root", str(root), "--output", str(destination / "legacy-run"),
                    "--source-contract", str(contract_path),
                    "--source-contract-sha256", contract_identity["sha256"]]
        policy.require(plan.get("run_command") == expected
                       and plan.get("source_contract") == contract_identity,
                       "old prepared execution target differs")
        prepared = {"schema": PREPARED_SCHEMA, "root": str(root), "run_output": str(destination),
                    "policy_sources": before, "python": report["python_before"],
                    "publication": report["publication_before"], "source_contract": contract_identity,
                    "terminal_policy_result": str(output / "policy-result.json"),
                    "current_execution": current_execution(root, before, expected),
                    "legacy_plan": {"path": str(plan_dir / "plan.json"), **policy.identity(plan_raw)}}
        receipt = save(output / "policy-prepared.json", prepared)
        outer = save(output / "plan.json", make_outer_plan(root, output, destination, receipt))
        report.update(original_result={"path": str(plan_dir / "result.json"), **policy.identity(result_raw)},
                      prepared=receipt, outer_plan=outer,
                      next_command_must_use_outer_plan=True)
        return "PREPARED_NOT_EXECUTED"
    return operation(root, output, "prepare-qualification", action)

def observe_c_builds(root, output, native_report, report):
    witnesses = c_builds.collect(policy, root, output / "legacy-run", native_report,
                                 output / "actual-c-builds")
    report["c_build_witnesses"] = witnesses
    hold_inputs(report, witnesses["input_files"])
    hold_inputs(report, witnesses["capture_files"])
    receipt = save(output / "c-build-witnesses.json", witnesses)
    report["c_build_witnesses_result"] = receipt
    hold_inputs(report, {receipt["path"]: {k: receipt[k] for k in ("bytes", "sha256")}})
    report["all_eight_c_qualified"] = witnesses["all_eight_c_qualified"] is True
    return witnesses


def run_qualification(root, output, prepared_path, prepared_sha256):
    def action(root, output, before, report):
        raw = read_input(prepared_path, report)
        policy.require(policy.identity(raw)["sha256"] == prepared_sha256,
                       "prepared policy receipt digest differs")
        prepared = policy.strict_json(raw)
        policy.require(prepared.get("schema") == PREPARED_SCHEMA
                       and prepared.get("root") == str(root)
                       and prepared.get("run_output") == str(output), "prepared route differs")
        policy.require(prepared.get("policy_sources") == before
                       and prepared.get("python") == report["python_before"], "prepared source/tool differs")
        terminal_path = Path(prepared.get("terminal_policy_result", ""))
        policy.require(terminal_path == Path(prepared_path).parent / "policy-result.json",
                       "prepared terminal receipt path differs")
        terminal = policy.strict_json(read_input(terminal_path, report))
        prepared_identity = {"path": str(prepared_path), **policy.identity(raw)}
        policy.require(terminal.get("schema") == SCHEMA
                       and terminal.get("operation") == "prepare-qualification"
                       and terminal.get("status") == "PREPARED_NOT_EXECUTED"
                       and terminal.get("root") == str(root)
                       and terminal.get("output") == str(terminal_path.parent)
                       and terminal.get("prepared") == prepared_identity
                       and terminal.get("policy_interval_unchanged") is True
                       and terminal.get("original_native_qualification_attempted") is False
                       and terminal.get("current_native_qualification_attempted") is False
                       and terminal.get("next_command_must_use_outer_plan") is True
                       and "error" not in terminal and "after_error" not in terminal,
                       "preparation did not finish with an accepted terminal receipt")
        policy.require(terminal.get("policy_before") == terminal.get("policy_after") == before
                       and terminal.get("python_before") == terminal.get("python_after") == prepared["python"]
                       and terminal.get("publication_before") == terminal.get("publication_after")
                           == prepared["publication"]
                       and terminal.get("legacy_command", {}).get("returncode") == 0,
                       "preparation terminal interval/child result differs")
        report["publication_before"] = policy.publication_snapshot(root, before)
        policy.require(prepared.get("publication") == report["publication_before"],
                       "prepared publication differs")
        def bound_input(row):
            policy.require(isinstance(row, dict) and set(row) == {"path", "bytes", "sha256"},
                           "malformed prepared input identity")
            value = read_input(row["path"], report)
            policy.require(policy.identity(value) == {k: row[k] for k in ("bytes", "sha256")},
                           "prepared input changed")
            return value
        contract_raw = bound_input(prepared["source_contract"])
        contract = policy.validate_source_contract(root, contract_raw, before)
        plan = policy.strict_json(bound_input(prepared["legacy_plan"]))
        identity = prepared["source_contract"]
        argv = [report["python_before"]["path"], str(root / policy.LEGACY_QUALIFIER),
                "--root", str(root), "--output", str(output / "legacy-run"),
                "--source-contract", identity["path"],
                "--source-contract-sha256", identity["sha256"]]
        policy.require(plan.get("run_command") == argv
                       and plan.get("source_contract") == identity, "old execution binding differs")
        execution = current_execution(root, before, argv)
        policy.require(prepared.get("current_execution") == execution,
                       "prepared current execution binding differs")
        report["current_native_qualification_attempted"] = True
        report["legacy_qualifier_executed"] = False
        report["current_execution"] = execution
        result_path = output / "legacy-run/result.json"
        result = {}
        primary_error = None
        def read_current_result():
            raw_result = read_input(result_path, report)
            report["current_result"] = {"path": str(result_path), **policy.identity(raw_result)}
            value = policy.strict_json(raw_result)
            report["observed_inner_status"] = value.get("status")
            report["observed_inner_schema"] = value.get("schema")
            return value
        try:
            spawn_checked_process(root, output, execution["argv"], "qualifier-process", report,
                                  command_key="current_command")
            result = read_current_result()
            policy.validate_current_result(result, before, contract["files"])
            report.update(current_status="PASS", current_command_count=len(result["commands"]),
                          current_result_schema=policy.CURRENT_RESULT_SCHEMA,
                          retained_43_command_scope_preserved=True)
        except BaseException as error:
            primary_error = error
            report["current_execution_error"] = c_builds.error_record(error)
            if "current_result" not in report and result_path.exists():
                try:
                    result = read_current_result()
                except BaseException as diagnostic_error:
                    report["current_result_read_error"] = c_builds.error_record(diagnostic_error)
        finally:
            try:
                observe_c_builds(root, output, result, report)
            except BaseException as witness_error:
                report["c_build_checks_error"] = c_builds.error_record(witness_error)
                report["all_eight_c_qualified"] = False
                if primary_error is None:
                    primary_error = witness_error
        if primary_error is not None:
            raise primary_error
        policy.require(report["all_eight_c_qualified"] is True,
                       "All eight actual C builds must be qualified")
        return "PASS"
    return operation(root, output, "run-qualification", action)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    publication = sub.add_parser("publication")
    prepare = sub.add_parser("prepare")
    run = sub.add_parser("run")
    for command in (publication, prepare, run):
        command.add_argument("--root", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
    publication.add_argument("--compiler", type=Path, required=True)
    publication.add_argument("--install", action="store_true")
    publication.add_argument("--expected-existing", type=Path)
    prepare.add_argument("--run-output", type=Path, required=True)
    prepare.add_argument("--environment-json", type=Path)
    run.add_argument("--prepared", type=Path, required=True)
    run.add_argument("--prepared-sha256", required=True)
    args = parser.parse_args()
    if args.operation == "publication":
        result = prepare_publication(args.root, args.output, args.compiler,
                                     args.install, args.expected_existing)
    elif args.operation == "prepare":
        result = prepare_qualification(args.root, args.output, args.run_output, args.environment_json)
    else:
        result = run_qualification(args.root, args.output, args.prepared, args.prepared_sha256)
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "original_native_qualification_attempted":
                          result["original_native_qualification_attempted"],
                      "current_native_qualification_attempted":
                          result["current_native_qualification_attempted"]}, sort_keys=True))


if __name__ == "__main__":
    main()
