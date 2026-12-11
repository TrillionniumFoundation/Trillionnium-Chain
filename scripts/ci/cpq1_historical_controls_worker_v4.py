#!/usr/bin/env python3
"""Unchanged 32/13/9 controls on the fixed8339 plain source snapshot.

The original provider controls use failing local download/archive fixtures.
They do not build OpenSSL or confer current native qualification.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys
import unittest

PROFILE_SHA256 = "5c21e8cfcdb1e9713f1f58185a261b9453316afbb6b1e693a6a563415da8aefe"
BASELINE_COMMIT = "8339b71d499afcec43d5f00c40037da8e3b4cae4"
BASELINE_TREE = "c90f28c70e5e76e3b763e9f6de62ba07f7e8b800"
SCHEMA = "trnm-cpq1-fixed-historical-controls-v4"

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def named(test):
    return ".".join(test.id().split(".")[-2:])

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

class TrackedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids = []
        self.success_ids = []
    def startTest(self, test):
        self.started_ids.append(named(test))
        super().startTest(test)
    def addSuccess(self, test):
        self.success_ids.append(named(test))
        super().addSuccess(test)

def inspect_snapshot(snapshot, profile):
    require(snapshot == snapshot.resolve(strict=True), "historical root alias")
    required = profile["historical_input_sha256"]
    observed = {str(p.relative_to(snapshot)) for p in snapshot.rglob("*") if p.is_file()}
    require(observed == set(required), "historical input closure differs")
    for path, expected in required.items():
        target = snapshot / path
        current = target
        while current != snapshot:
            require(not current.is_symlink(), "historical input alias")
            current = current.parent
        require(target.is_file() and digest(target.read_bytes()) == expected, "historical input bytes differ")

def execute(snapshot, output):
    root = Path(__file__).resolve().parents[2]
    raw = (root / "config/pon/cpq1-orchestration-v4.json").read_bytes()
    require(digest(raw) == PROFILE_SHA256, "worker profile bytes differ")
    profile = json.loads(raw)
    require((profile["baseline_commit"], profile["baseline_tree"]) == (BASELINE_COMMIT, BASELINE_TREE), "historical owner differs")
    require(not snapshot.is_relative_to(root), "historical snapshot cannot replace current source")
    inspect_snapshot(snapshot, profile)
    # A fresh interpreter has imported only standard-library modules above.
    sys.path[0] = str(snapshot / "scripts/ci")
    record = {"schema": SCHEMA, "status": "RUNNING", "historical_commit": BASELINE_COMMIT,
              "historical_tree": BASELINE_TREE, "profile_sha256": PROFILE_SHA256,
              "historical_input_sha256": profile["historical_input_sha256"], "suites": [],
              "historical_control_total": 54, "current_native_tests_executed": False,
              "native_profile_qualification_granted": False, "historical_evidence_transferred": False}
    with output.open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
    try:
        for owner in ("cpq-v3", "cpq-v2", "provider-359"):
            required = profile["historical_controls"][owner]
            module = importlib.import_module(Path(required["path"]).stem)
            require(Path(module.__file__).absolute() == snapshot / required["path"], "control module loaded outside fixed snapshot")
            suite = unittest.defaultTestLoader.loadTestsFromModule(module)
            registered = [named(test) for test in flatten(suite)]
            require(sorted(registered) == required["named_test_ids"] and len(registered) == len(set(registered)), "registered historical IDs differ")
            observed = {"owner": owner, "path": required["path"], "sha256": required["sha256"],
                        "registered_ids": registered, "started_ids": [], "successful_ids": [], "status": "RUNNING"}
            record["suites"].append(observed)
            output.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
            result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=TrackedResult).run(suite)
            observed.update(started_ids=result.started_ids, successful_ids=result.success_ids,
                            tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                            skipped=len(result.skipped), expected_failures=len(result.expectedFailures),
                            unexpected_successes=len(result.unexpectedSuccesses))
            success = (result.wasSuccessful() and result.testsRun == len(registered)
                       and registered == result.started_ids == result.success_ids
                       and not any(observed[k] for k in ("failures", "errors", "skipped", "expected_failures", "unexpected_successes")))
            observed["status"] = "COMPLETE" if success else "FAILED"
            if not success:
                record["status"] = "FAILED"
                return 1
        inspect_snapshot(snapshot, profile)
        require(sum(r["tests_run"] for r in record["suites"]) == 54, "historical 32+13+9 denominator differs")
        record["status"] = "HISTORICAL_CONTROL_EXECUTION_COMPLETE"
        return 0
    except Exception as error:
        record.update(status="REFUSE", reason=str(error), error_type=type(error).__name__)
        raise
    finally:
        output.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(execute(args.snapshot.absolute(), args.output.absolute()))
