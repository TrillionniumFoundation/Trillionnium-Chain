#!/usr/bin/env python3
"""Execute the fixed CPQ V4 shard roster through the unchanged source recorder.

Each original label is owned once per architecture. Only source-integrity's
entry point changes explicitly to V4. A killed process leaves RUNNING, not PASS.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import cpq1_metadata_current_v1 as migration

SELF = "scripts/ci/run_cpq1_shard_v4.py"
SCHEMA = "trnm-cpq1-shard-execution-v4"
PROVIDER_ENV = ("OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL", "TRNM_PQ_OPENSSL_SHA256",
                "TRNM_PQ_OPENSSL_VERSION", "OPENSSL_CONF", "OPENSSL_MODULES")
require = migration.require

def selected_commands(profile, shard):
    migration.validate_profile(profile)
    require(shard in migration.SHARDS, "unknown shard")
    return [row for row in profile["commands"] if row["shard"] == shard]

def validate_environment(runner, environment):
    require(runner in migration.RUNNERS and environment.get("RUNNER_ARCH") == migration.RUNNERS[runner],
            "actual runner architecture differs")
    require(all(environment.get(k) == v for k,v in migration.ENVIRONMENT.items()), "original resource environment differs")
    require(all(type(environment.get(k)) is str and re.fullmatch(r"[0-9]+", environment[k])
                for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")), "actual run/attempt identity absent")
    require(all(environment.get(k) for k in PROVIDER_ENV), "all seven actual provider exports are required")
    require(environment["OPENSSL_STATIC"] == "1" and environment["TRNM_PQ_OPENSSL_VERSION"] == "3.5.10"
            and re.fullmatch(r"[0-9a-f]{64}", environment["TRNM_PQ_OPENSSL_SHA256"]), "provider baseline differs")

def run(args):
    root = args.root.absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(source.commit, source.parents, args.expected_commit, "head", args.expected_commit)
    migration.checked_loaded(sys.modules[__name__], source, SELF)
    migration.checked_loaded(migration, source, migration.SELF)
    profile, raw = migration.load_profile(root)
    require(raw == source.read(migration.PROFILE), "profile differs from current Git input")
    rows = selected_commands(profile, args.shard)
    validate_environment(args.runner, os.environ)
    output = args.output.absolute()
    require(output == output.resolve(strict=True) and not output.is_relative_to(root.resolve()), "output must be canonical and outside source")
    commands = output / "commands"
    commands.mkdir(exist_ok=False)
    receipt = output / "shard.json"
    record = {"schema": SCHEMA, "status": "RUNNING", "source_commit": source.commit, "source_tree": source.tree,
              "runner": args.runner, "runner_arch": os.environ["RUNNER_ARCH"], "shard": args.shard,
              "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
              "profile_sha256": migration.sha(raw), "original_main_commands_per_arch": 21,
              "expected_labels": [r["label"] for r in rows], "started_labels": [], "successful_labels": [],
              "provider_environment": {k: os.environ[k] for k in PROVIDER_ENV},
              "started_utc": datetime.now(timezone.utc).isoformat(), "qualification": dict(migration.QUALIFICATION)}
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
    code = 1
    try:
        for row in rows:
            record["started_labels"].append(row["label"])
            receipt.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
            argv = migration.command_argv(row, source.commit)
            process = subprocess.run(["python3", "scripts/ci/record_pq_native_command.py", "--kind", "head",
                                      "--candidate", source.commit, "--tested", source.commit,
                                      "--label", row["label"], "--output", str(commands), "--", *argv], cwd=root, check=False)
            if process.returncode != 0:
                record.update(status="FAILED", failed_label=row["label"], recorder_exit_code=process.returncode)
                return process.returncode if process.returncode > 0 else 128 - process.returncode
            record["successful_labels"].append(row["label"])
        require(record["expected_labels"] == record["started_labels"] == record["successful_labels"], "original roster incomplete")
        require(migration.read_regular(root, migration.PROFILE) == raw == source.read(migration.PROFILE), "profile changed during commands")
        migration.checked_loaded(sys.modules[__name__], source, SELF)
        source.unchanged()
        record["status"] = "COMMANDS_COMPLETED"
        code = 0
        return code
    except Exception as error:
        record.update(status="REFUSE", reason=str(error), error_type=type(error).__name__)
        raise
    finally:
        # SIGKILL/runner cancellation can leave the previous RUNNING record.
        receipt.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--runner", choices=tuple(migration.RUNNERS), required=True)
    parser.add_argument("--shard", choices=migration.SHARDS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "reason": str(error),
                          "qualification": migration.QUALIFICATION}, sort_keys=True), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
