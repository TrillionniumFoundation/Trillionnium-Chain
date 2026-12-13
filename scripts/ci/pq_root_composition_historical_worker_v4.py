#!/usr/bin/env python3
"""Execute unchanged named controls against their explicit historical source owner."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import stat
import sys
import time
import unittest

import pq_root_composition_current_owner_v4 as owner

SCHEMA = "trnm-pq-root-composition-historical-worker-v4"


def source_snapshot(root, profile):
    owner.require(root == root.resolve() and root.is_dir(), "historical source root is not canonical")
    found = set()
    for target in root.rglob("*"):
        metadata = target.lstat()
        owner.require(stat.S_ISDIR(metadata.st_mode) or stat.S_ISREG(metadata.st_mode),
                      "historical snapshot contains an alias or special entry")
        if stat.S_ISREG(metadata.st_mode):
            found.add(target.relative_to(root).as_posix())
    owner.require(found == set(profile["historical_inputs"]), "historical snapshot file domain differs")
    actual = {}
    for path, pin in profile["historical_inputs"].items():
        parent = root
        for part in path.split("/")[:-1]:
            parent /= part
            owner.require(stat.S_ISDIR(parent.lstat().st_mode), "historical directory is not ordinary")
        target = root / path
        before = target.lstat()
        owner.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                      "historical input is not a single-link ordinary file: " + path)
        with target.open("rb") as stream:
            raw = stream.read(owner.MAX_BYTES + 1)
        after = target.lstat()
        owner.require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                      == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                      "historical input changed during read")
        owner.require(len(raw) == pin["bytes"] and owner.sha(raw) == pin["sha256"],
                      "historical input hash/size mismatch: " + path)
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        owner.require(blob == pin["git_blob"], "historical input Git blob mismatch: " + path)
        actual[path] = {"bytes": len(raw), "sha256": owner.sha(raw), "git_blob": blob}
    owner.require(len(actual) == 77, "historical input denominator differs")
    return actual


def flattened(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flattened(item)
        else:
            yield item


def named_id(test, module_name):
    ident = test.id()
    prefix = module_name + "."
    owner.require(ident.startswith(prefix), "a control was registered from a different module")
    return ident[len(prefix):]


def run(root, snapshot, selected):
    started = time.monotonic()
    profile, _ = owner.load_profile(root)
    before = source_snapshot(snapshot, profile)
    row = profile["historical_controls"][selected]
    module_name = Path(row["path"]).stem
    owner.require(module_name not in sys.modules, "historical test module was preloaded")
    sys.path.insert(0, str(snapshot / "scripts/ci"))
    module = importlib.import_module(module_name)
    owner.require(Path(module.__file__).absolute() == snapshot / row["path"], "historical test imported from another root")
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    registered = [named_id(test, module_name) for test in flattened(suite)]
    expected = row["named_test_ids"]
    owner.require(len(registered) == len(set(registered)) == row["count"]
                  and sorted(registered) == expected, "historical registered test IDs differ")

    class NamedResult(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.started_ids = []
            self.success_ids = []

        def startTest(self, test):
            self.started_ids.append(named_id(test, module_name))
            super().startTest(test)

        def addSuccess(self, test):
            self.success_ids.append(named_id(test, module_name))
            super().addSuccess(test)

    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=NamedResult).run(suite)
    after = source_snapshot(snapshot, profile)
    report = {
        "schema": SCHEMA, "result": "PASS", "status": "HOLD", "suite": selected,
        "historical_commit": profile["historical_commit"], "historical_tree": profile["historical_tree"],
        "historical_input_count": len(before), "historical_source_map_sha256": owner.sha(owner.canonical(before)),
        "source_before_after_equal": before == after,
        "registered_test_ids": sorted(registered), "started_test_ids": sorted(result.started_ids),
        "success_test_ids": sorted(result.success_ids), "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures), "unexpected_successes": len(result.unexpectedSuccesses),
        "elapsed_seconds": time.monotonic() - started,
        "qualification": dict(owner.QUALIFICATION), "historical_success_transferred_to_current": False,
        "native_build_or_test_executed": False,
    }
    okay = (before == after and result.wasSuccessful() and result.testsRun == row["count"]
            and sorted(result.started_ids) == expected and sorted(result.success_ids) == expected
            and not any(report[key] for key in ("failures", "errors", "skipped", "expected_failures", "unexpected_successes")))
    if not okay:
        report["result"] = "REFUSE"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--historical-source", type=Path, required=True)
    parser.add_argument("--suite", choices=("root", "composition"), required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        report = run(args.root.absolute(), args.historical_source.absolute(), args.suite)
    except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
        report = owner.failure(SCHEMA, error) | {"suite": args.suite,
            "historical_success_transferred_to_current": False}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
