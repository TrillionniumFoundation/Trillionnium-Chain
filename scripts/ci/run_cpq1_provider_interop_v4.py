#!/usr/bin/env python3
"""Separate ordinary 3.5.10 interoperability lane; never part of CPQ's original21."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import cpq1_metadata_current_v1 as migration
import run_cpq1_shard_v4 as shard
import observe_cpq1_interop_binaries_v4 as binary_observer

SELF = "scripts/ci/run_cpq1_provider_interop_v4.py"
SCHEMA = "trnm-cpq1-provider-interop-execution-v4"
require = migration.require

def run(args):
    root = args.root.absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(source.commit, source.parents, args.expected_commit, args.kind, args.candidate, args.base)
    migration.checked_loaded(sys.modules[__name__], source, SELF)
    migration.checked_loaded(migration, source, migration.SELF)
    migration.checked_loaded(shard, source, shard.SELF)
    migration.checked_loaded(binary_observer, source, binary_observer.SELF)
    migration.inspect_repository_workflows(root, source.commit)
    profile, raw = migration.load_profile(root)
    rows = profile["separate_interop"]["commands"]
    shard.validate_environment(args.runner, os.environ)
    output = args.output.absolute()
    require(output == output.resolve(strict=True) and not output.is_relative_to(root.resolve()), "output must be canonical and outside source")
    commands = output / "commands"
    commands.mkdir(exist_ok=False)
    binary_commands = output / "binary-commands"
    binary_commands.mkdir(exist_ok=False)
    receipt = output / "interop.json"
    record = {"schema": SCHEMA, "status": "RUNNING", "source_commit": source.commit, "source_tree": source.tree,
              "source_kind": args.kind, "candidate_commit": args.candidate,
              "base_commit": args.base if args.kind == "prospective-merge" else None,
              "runner": args.runner, "runner_arch": os.environ["RUNNER_ARCH"],
              "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
              "profile_sha256": migration.sha(raw), "original_cpq_commands_replaced": 0,
              "expected_labels": [r["label"] for r in rows], "started_labels": [], "successful_labels": [],
              "provider_environment": {k: os.environ[k] for k in shard.PROVIDER_ENV},
              "expected_observation_labels": ["binary-before-tests", "binary-after-tests"],
              "started_observation_labels": [], "successful_observation_labels": [],
              "qualification": dict(migration.QUALIFICATION)}
    with receipt.open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
    def observe_stage(stage):
        label = "binary-" + stage
        record["started_observation_labels"].append(label)
        receipt.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
        prefix = ["python3", "scripts/ci/record_pq_native_command.py", "--kind", args.kind,
                  "--candidate", args.candidate, "--tested", source.commit, "--label", label, "--output", str(binary_commands)]
        if args.kind == "prospective-merge":
            prefix += ["--base", args.base]
        argv = binary_observer.command_argv(root, output, stage, source.commit, args.kind, args.candidate, args.base, args.runner)
        process = subprocess.run([*prefix, "--", *argv], cwd=root, check=False)
        if process.returncode != 0:
            record.update(status="FAILED", failed_label=label, recorder_exit_code=process.returncode)
            return process.returncode if process.returncode > 0 else 128 - process.returncode
        record["successful_observation_labels"].append(label)
        return 0
    try:
        for row in rows:
            record["started_labels"].append(row["label"])
            receipt.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
            argv = ["python3", "scripts/ci/record_pq_native_command.py", "--kind", args.kind,
                    "--candidate", args.candidate, "--tested", source.commit,
                    "--label", row["label"], "--output", str(commands)]
            if args.kind == "prospective-merge":
                argv.extend(["--base", args.base])
            process = subprocess.run([*argv, "--", *row["argv"]], cwd=root, check=False)
            if process.returncode != 0:
                record.update(status="FAILED", failed_label=row["label"], recorder_exit_code=process.returncode)
                return process.returncode if process.returncode > 0 else 128 - process.returncode
            record["successful_labels"].append(row["label"])
            if row["label"] == "compile-two-integration-targets":
                code = observe_stage("before-tests")
                if code:
                    return code
        code = observe_stage("after-tests")
        if code:
            return code
        require(record["expected_labels"] == record["started_labels"] == record["successful_labels"], "separate interop roster incomplete")
        require(record["expected_observation_labels"] == record["started_observation_labels"] == record["successful_observation_labels"], "binary file observations incomplete")
        require(migration.read_regular(root, migration.PROFILE) == raw == source.read(migration.PROFILE), "profile changed")
        for module, path in ((sys.modules[__name__], SELF), (migration, migration.SELF), (shard, shard.SELF), (binary_observer, binary_observer.SELF)):
            migration.checked_loaded(module, source, path)
        source.unchanged()
        record["status"] = "SEPARATE_COMMANDS_COMPLETED"
        return 0
    except Exception as error:
        record.update(status="REFUSE", reason=str(error), error_type=type(error).__name__)
        raise
    finally:
        receipt.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--kind", choices=("head", "prospective-merge"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base")
    parser.add_argument("--runner", choices=tuple(migration.RUNNERS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "reason": str(error), "qualification": migration.QUALIFICATION}), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
