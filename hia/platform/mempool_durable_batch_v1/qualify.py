"""Execute the complete standalone native/original/C/Rust qualification."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import time
import unittest

from hia.platform.mempool_durable_batch_v1.reference import HERE, ROOT, OWNER
from hia.tests import test_mempool_durable_batch as tests


def identities():
    files = [p for p in HERE.iterdir() if p.is_file()]
    files += [Path(tests.__file__), OWNER, ROOT / "hia/toolchain.lock.json",
              ROOT / "hia/components.json", ROOT / "hia/tools/toolchain.py",
              ROOT / "hia/tests/native_support.py"]
    return {p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(files)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    destination = args.out.absolute()
    if (destination.resolve() != destination or destination.is_relative_to(ROOT.resolve())
            or destination.exists() or destination.is_symlink()):
        raise ValueError("Fresh external evidence directory required")
    destination.mkdir(parents=True)
    before = identities()
    start = time.monotonic()
    with (destination / "unittest.log").open("w") as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(tests.MempoolDurableBatchTests))
    after = identities()
    success = result.wasSuccessful() and before == after and not result.skipped
    record = {"schema": "trnm-mempool-durable-batch-qualification-v1", "success": success,
              "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
              "skipped": len(result.skipped), "elapsed_seconds": time.monotonic() - start,
              "source_before": before, "source_after": after, "source_unchanged": before == after,
              "observations": tests.OBSERVATIONS, "ordinary_node_integration_executed": False,
              "sqlite_transaction_ownership": False, "whole_chain_native": False,
              "production_activation": False}
    (destination / "report.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({key: record[key] for key in ("success", "tests_run", "failures", "errors", "skipped", "elapsed_seconds")}))
    if not success:
        print((destination / "unittest.log").read_text())
        raise SystemExit(1)


if __name__ == "__main__":
    main()
