#!/usr/bin/env python3
"""Bind unchanged historical 32/13/9 controls to actual8339 Git blobs; retain failures."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import cpq1_ci_migration_v4 as migration

SELF = "scripts/ci/run_cpq1_historical_controls_v4.py"
WORKER = "scripts/ci/cpq1_historical_controls_worker_v4.py"
SCHEMA = "trnm-cpq1-historical-control-invocation-v4"
require = migration.require

def validate_result(value, profile):
    require(type(value) is dict and value.get("schema") == "trnm-cpq1-fixed-historical-controls-v4"
            and value.get("status") == "HISTORICAL_CONTROL_EXECUTION_COMPLETE"
            and (value.get("historical_commit"), value.get("historical_tree")) == (migration.BASELINE_COMMIT, migration.BASELINE_TREE)
            and value.get("profile_sha256") == migration.PROFILE_SHA256
            and value.get("historical_input_sha256") == profile["historical_input_sha256"], "historical controls not complete on fixed source")
    require(value.get("historical_control_total") == 54 and type(value["historical_control_total"]) is int
            and all(value.get(k) is False for k in ("current_native_tests_executed", "native_profile_qualification_granted", "historical_evidence_transferred")),
            "historical evidence scope widened")
    rows = value.get("suites")
    require(type(rows) is list and [r.get("owner") for r in rows] == ["cpq-v3", "cpq-v2", "provider-359"], "historical suite owner roster differs")
    for row in rows:
        expected = profile["historical_controls"][row["owner"]]
        ids = expected["named_test_ids"]
        require(row.get("path") == expected["path"] and row.get("sha256") == expected["sha256"]
                and row.get("status") == "COMPLETE"
                and row.get("registered_ids") == row.get("started_ids") == row.get("successful_ids")
                and sorted(row["registered_ids"]) == ids
                and len(set(row["registered_ids"])) == len(ids)
                and type(row.get("tests_run")) is int and row["tests_run"] == len(ids), "historical named execution incomplete")
        require(all(type(row.get(k)) is int and row[k] == 0 for k in
                    ("failures", "errors", "skipped", "expected_failures", "unexpected_successes")), "historical non-success outcome")
    return {"historical_control_total": 54, "historical_commit": migration.BASELINE_COMMIT,
            "historical_result_transferred": False, "native_tests_executed": False}

def run(root, output, expected_commit=None):
    root = Path(root).absolute()
    source, baseline = migration.GitSnapshot(root), migration.GitSnapshot(root, migration.BASELINE_COMMIT)
    require(baseline.tree == migration.BASELINE_TREE, "historical actual tree differs")
    if expected_commit is not None:
        require(source.commit == expected_commit, "current invoking source differs")
    migration.checked_loaded(sys.modules[__name__], source, SELF)
    migration.checked_loaded(migration, source, migration.SELF)
    profile, raw = migration.load_profile(root)
    require(source.read(migration.PROFILE) == raw, "profile is not actual current Git")
    worker = source.read(WORKER)
    require(worker == migration.read_regular(root, WORKER), "worker is not actual current Git")
    output = Path(output).absolute()
    require(output.parent == output.parent.resolve(strict=True) and not output.is_relative_to(root.resolve()), "output must be canonical and outside source")
    output.mkdir(exist_ok=False)
    snapshot = output / "historical-source"
    snapshot.mkdir()
    for path, digest in profile["historical_input_sha256"].items():
        contents = baseline.read(path)
        require(migration.sha(contents) == digest, "fixed historical input differs: " + path)
        target = snapshot / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(contents)
    argv = [sys.executable, "-B", str(root / WORKER), "--snapshot", str(snapshot), "--output", str(output / "result.json")]
    result = {"schema": SCHEMA, "status": "RUNNING", "invoking_commit": source.commit,
              "invoking_tree": source.tree, "historical_commit": baseline.commit, "historical_tree": baseline.tree,
              "argv": argv, "worker_sha256": migration.sha(worker), "profile_sha256": migration.sha(raw),
              "native_tests_executed": False, "qualification": dict(migration.QUALIFICATION)}
    with (output / "invocation.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
    try:
        with (output / "worker.stdout").open("xb") as stdout, (output / "worker.stderr").open("xb") as stderr:
            process = subprocess.run(argv, cwd=root, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                                     stdout=stdout, stderr=stderr, check=False, timeout=120)
        result["worker_returncode"] = process.returncode
        require(process.returncode == 0, "historical worker returned nonzero")
        observed = migration.strict_json((output / "result.json").read_bytes())
        validate_result(observed, profile)
        for path, digest in profile["historical_input_sha256"].items():
            require(migration.sha(migration.read_regular(snapshot, path)) == digest, "historical snapshot changed")
        require(migration.read_regular(root, WORKER) == worker == source.read(WORKER), "worker changed")
        require(migration.read_regular(root, migration.PROFILE) == raw == source.read(migration.PROFILE), "profile changed")
        migration.checked_loaded(sys.modules[__name__], source, SELF)
        source.unchanged(); baseline.unchanged()
        result["status"] = "HISTORICAL_CONTROLS_COMPLETED"
    except Exception as error:
        result.update(status="REFUSE", reason=str(error), error_type=type(error).__name__)
        raise
    finally:
        result["retained_outputs"] = [{"path": name, "bytes": len((output / name).read_bytes()),
                                       "sha256": migration.sha((output / name).read_bytes())}
                                      for name in ("worker.stdout", "worker.stderr", "result.json") if (output / name).is_file()]
        (output / "invocation.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        value = run(args.root, args.output, args.expected_commit)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "status": "REFUSE", "reason": str(error), "qualification": migration.QUALIFICATION}), file=sys.stderr)
        return 1
    print(json.dumps(value, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
