"""Run unchanged Bench and M05 native readers under exact formatting admission."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

from hia.platform.rustfmt_source_successor_v1 import source_history as history

ROOT = Path(__file__).resolve().parents[3]
RUNNER = r'''
import importlib, json, pathlib, sys, unittest
names = json.loads(sys.argv[2])
root = pathlib.Path.cwd()
for name in names:
    module = importlib.import_module(name)
    assert pathlib.Path(module.__file__).resolve() == root / (name.replace(".", "/") + ".py")
suite = unittest.defaultTestLoader.loadTestsFromNames(names)
assert suite.countTestCases() == 3
result = unittest.TextTestRunner(verbosity=2).run(suite)
row = {"tests_run": result.testsRun, "failures": len(result.failures),
       "errors": len(result.errors), "skipped": len(result.skipped),
       "expected_failures": len(result.expectedFailures),
       "unexpected_successes": len(result.unexpectedSuccesses)}
pathlib.Path(sys.argv[1]).write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
sys.exit(0 if result.wasSuccessful() and row == dict(tests_run=3, failures=0,
    errors=0, skipped=0, expected_failures=0, unexpected_successes=0) else 1)
'''


def put(path, raw, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(mode)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def qualify(output):
    output = Path(output).absolute()
    history.need(platform.system() == "Linux" and platform.machine() == "x86_64",
                 "actual Linux x86_64 native qualification required")
    history.need(output.resolve() == output and not output.exists()
                 and not output.is_relative_to(ROOT), "fresh external qualification output required")
    output.mkdir(parents=True, mode=0o700)
    result = {"schema": "trnm.rust195-format-native-readers.v1", "status": "FAIL",
              "whole_node_qualified": False, "current_bench_cli_executed": False,
              "current_mempool_owner_executed": False, "original_assertions_changed": False}
    try:
        value, sources, restored = history.capture(ROOT)
        version = subprocess.check_output(["rustc", "--version", "--verbose"], text=True)
        history.need(version.startswith("rustc 1.95.0 ")
                     and "commit-hash: " + value["rustc_commit"] in version
                     and "host: x86_64-unknown-linux-gnu" in version,
                     "exact original Rust 1.95 compiler required")
        result["rustc_version"] = version
        put(output / "current-sources.json", encoded({name: pin for name, (_, pin) in sources.items()}), 0o600)
        view = output / "original-view"
        for name, (raw, pin) in sources.items():
            put(view / name, restored.get(name, raw), pin["mode"])
        environment = dict(os.environ, PYTHONPATH=str(view), PYTHONDONTWRITEBYTECODE="1",
                           HIA_BENCH_FIXED_POINT_REPORT=str(output / "original-bench-result.json"))
        command = [sys.executable, "-B", "-c", RUNNER, str(output / "original-tests.json"),
                   json.dumps(value["suites"])]
        completed = subprocess.run(command, cwd=view, env=environment,
                                   capture_output=True, timeout=600)
        put(output / "original-tests.stdout.raw", completed.stdout, 0o600)
        put(output / "original-tests.stderr.raw", completed.stderr, 0o600)
        result["original_process"] = {"argv": command, "cwd": str(view),
            "returncode": completed.returncode, "stdout": history.identity(completed.stdout),
            "stderr": history.identity(completed.stderr)}
        history.need(completed.returncode == 0, "unchanged original native test suite failed")
        tests = json.loads(history.read(output, "original-tests.json")[0])
        history.need(tests == dict(tests_run=3, failures=0, errors=0, skipped=0,
                                  expected_failures=0, unexpected_successes=0),
                     "original native test roster incomplete")
        for name, (raw, pin) in sources.items():
            history.need(history.read(ROOT, name) == (raw, pin),
                         "physical current format input changed: " + name)
            previous = restored.get(name, raw)
            history.need(history.read(view, name) == (previous, {**pin, **history.identity(previous)}),
                         "retained original view changed: " + name)
        original = json.loads(history.read(output, "original-bench-result.json")[0])
        history.need(set(original["backend_reads"]) == {"direct", "selfhost"}
                     and original["no_filesystem_authority"] is True
                     and original["production_qualified"] is False,
                     "original Bench native observation scope differs")
        result.update(status="UNCHANGED_NATIVE_READERS_WITH_EXACT_FORMAT_ADMISSION_PASS",
                      tests=tests, physical_source_count=len(sources),
                      current_sources=history.identity(history.read(output, "current-sources.json")[0]),
                      contract=history.identity(sources[history.CONTRACT][0]),
                      projected_sources={name: history.identity(raw) for name, raw in restored.items()},
                      original_bench=original, physical_and_retained_sources_unchanged=True)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        put(output / "result.json", encoded(result), 0o600)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    print(json.dumps(qualify(arguments.output), sort_keys=True))
