#!/usr/bin/env python3
"""Replay the exact historical controls without replacing any frozen source pin."""
import argparse
import importlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import pq_root_composition_current_owner_v4 as owner

SELF = "scripts/ci/run_pq_root_composition_historical_v4.py"
WORKER = "scripts/ci/pq_root_composition_historical_worker_v4.py"
SCHEMA = "trnm-pq-root-composition-historical-execution-v4"


def validate_result(value, profile, selected):
    owner.require(type(value) is dict and value.get("schema") == "trnm-pq-root-composition-historical-worker-v4"
                  and value.get("result") == "PASS" and value.get("status") == "HOLD",
                  "historical worker did not report success in its own namespace")
    fields = {"schema", "result", "status", "suite", "historical_commit", "historical_tree",
              "historical_input_count", "historical_source_map_sha256", "source_before_after_equal",
              "registered_test_ids", "started_test_ids", "success_test_ids", "tests_run",
              "failures", "errors", "skipped", "expected_failures", "unexpected_successes",
              "elapsed_seconds", "qualification", "historical_success_transferred_to_current",
              "native_build_or_test_executed"}
    owner.require(set(value) == fields, "historical worker result fields differ")
    elapsed = value["elapsed_seconds"]
    owner.require(type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0,
                  "historical worker duration is invalid")
    owner.require(value.get("suite") == selected, "historical worker suite differs")
    owner.require((value.get("historical_commit"), value.get("historical_tree")) ==
                  (profile["historical_commit"], profile["historical_tree"]), "historical worker owner differs")
    row = profile["historical_controls"][selected]
    for key in ("registered_test_ids", "started_test_ids", "success_test_ids"):
        ids = value.get(key)
        owner.require(type(ids) is list and all(type(x) is str for x in ids)
                      and len(ids) == len(set(ids)) == row["count"]
                      and sorted(ids) == row["named_test_ids"], "historical control denominator differs: " + key)
    for key, expected in {"tests_run": row["count"], "historical_input_count": 77,
                          "failures": 0, "errors": 0, "skipped": 0,
                          "expected_failures": 0, "unexpected_successes": 0}.items():
        owner.require(type(value.get(key)) is int and value[key] == expected, "historical count differs: " + key)
    owner.require(value.get("source_before_after_equal") is True
                  and value.get("historical_success_transferred_to_current") is False
                  and value.get("native_build_or_test_executed") is False,
                  "historical worker source/qualification boundary differs")
    expected = {path: {key: pin[key] for key in ("bytes", "sha256", "git_blob")}
                for path, pin in profile["historical_inputs"].items()}
    owner.require(value.get("historical_source_map_sha256") == owner.sha(owner.canonical(expected)),
                  "historical worker source map differs")
    owner.exact_qualification(value.get("qualification"))
    return value


def default_output(root, selected):
    base_value = os.environ.get("TRNM_CI_RECEIPT_DIR")
    base = Path(base_value).absolute() if base_value else Path(tempfile.gettempdir()).resolve()
    owner.require(base == base.resolve() and not base.is_relative_to(Path(root).resolve()),
                  "receipt base must be a canonical external directory")
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="pq-root-composition-" + selected + "-", dir=base)) / "run"


def run(root, output, selected):
    root, output = Path(root).absolute(), Path(output).absolute()
    owner.require(selected in ("root", "composition"), "unknown historical suite")
    owner.require(output == output.resolve() and not output.is_relative_to(root.resolve()),
                  "historical output must be an external canonical new directory")
    output.mkdir(exist_ok=False)
    ctx = None
    worker_started = False
    worker_returncode = None
    worker_timed_out = False
    report = owner.failure(SCHEMA, "historical worker not started") | {"suite": selected, "output": str(output)}
    started = time.monotonic()
    try:
        ctx = owner.context(root)
        owner.checked_loaded(sys.modules[__name__], ctx["source"], SELF, ctx["read_regular"])
        provider = importlib.import_module("check_pq_source_provider_candidate_v4")
        historical = provider.GitSource(root, owner.HISTORICAL_COMMIT)
        owner.require(historical.tree == owner.HISTORICAL_TREE, "historical Git tree differs")
        historical.read_many(ctx["profile"]["historical_inputs"])
        snapshot = output / "historical-source"
        snapshot.mkdir()
        for relative, pin in ctx["profile"]["historical_inputs"].items():
            raw = historical.read(relative)
            owner.require(len(raw) == pin["bytes"] and owner.sha(raw) == pin["sha256"]
                          and historical.entries[relative]["git_blob"] == pin["git_blob"],
                          "actual historical Git input differs: " + relative)
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
        historical.unchanged_head()
        argv = [sys.executable, "-B", str(root / WORKER), "--root", str(root),
                "--historical-source", str(snapshot), "--suite", selected]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONSTARTUP", None)
        record = {"argv": argv, "cwd": str(snapshot), "timeout_seconds": ctx["profile"]["limits"]["historical_worker_seconds"]}
        (output / "invocation.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        with (output / "worker.stdout").open("xb") as stdout, (output / "worker.stderr").open("xb") as stderr:
            process = subprocess.Popen(argv, cwd=snapshot, env=env, stdout=stdout, stderr=stderr)
            worker_started = True
            try:
                worker_returncode = process.wait(timeout=record["timeout_seconds"])
            except subprocess.TimeoutExpired:
                worker_timed_out = True
                process.kill()
                worker_returncode = process.wait(timeout=10)
        owner.require(not worker_timed_out and worker_returncode == 0,
                      "historical worker failed/expired: " + str(worker_returncode))
        raw = (output / "worker.stdout").read_bytes()
        owner.require(0 < len(raw) <= owner.MAX_BYTES, "historical worker result size differs")
        child = validate_result(owner.strict_json(raw), ctx["profile"], selected)
        report = {"schema": SCHEMA, "result": "PASS", "status": "HOLD", "suite": selected,
                  "current_invocation_commit": ctx["source"].commit, "current_invocation_tree": ctx["source"].tree,
                  "current_reader": ctx["source"].identity(SELF), "current_worker": ctx["source"].identity(WORKER),
                  "profile": ctx["source"].identity(owner.PROFILE), "worker_returncode": worker_returncode,
                  "historical_result": child, "output": str(output),
                  "qualification": dict(owner.QUALIFICATION), "historical_success_transferred_to_current": False,
                  "native_build_or_test_executed": False}
    except (ValueError, OSError, KeyError, TypeError, ImportError, subprocess.TimeoutExpired) as error:
        report = owner.failure(SCHEMA, error) | {"suite": selected, "output": str(output),
                    "historical_success_transferred_to_current": False}
    finally:
        if ctx is not None:
            try:
                owner.finish(ctx)
            except (ValueError, OSError, KeyError, TypeError) as error:
                report = owner.failure(SCHEMA, error) | {"suite": selected, "output": str(output)}
        report["elapsed_seconds"] = time.monotonic() - started
        report["worker_started"] = worker_started
        report["worker_returncode"] = worker_returncode
        report["worker_timed_out"] = worker_timed_out
        report["retained_worker_logs"] = {
            name: {"bytes": (output / name).stat().st_size, "sha256": owner.sha((output / name).read_bytes())}
            for name in ("worker.stdout", "worker.stderr") if (output / name).is_file()}
        (output / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--suite", choices=("root", "composition"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.root, args.output or default_output(args.root, args.suite), args.suite)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
