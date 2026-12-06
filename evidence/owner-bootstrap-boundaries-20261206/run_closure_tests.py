"""Run the staged original producer tests, retaining scope and optional skips."""

import hashlib
import json
from pathlib import Path
import time
import unittest


def main():
    root = Path(__file__).resolve().parent
    roster = json.loads((root / "closure.json").read_text())
    suite = unittest.defaultTestLoader.loadTestsFromNames(roster["test_modules"])
    started = time.perf_counter()
    with (root / "test-closure.log").open("w") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    summary = {
        "producer_commit": roster["producer_commit"],
        "candidate_base_commit": roster["candidate_base_commit"],
        "elapsed_seconds": time.perf_counter() - started,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": [{"test": str(t), "reason": r} for t, r in result.skipped],
        "successful": result.wasSuccessful(),
        "log_sha256": hashlib.sha256((root / "test-closure.log").read_bytes()).hexdigest(),
        "claim_scope": "isolated mechanical source closure, not neural inference or product adoption",
    }
    (root / "test-closure-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    for test, error in result.errors + result.failures:
        print(str(test) + "\n" + error)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
