#!/usr/bin/env python3
"""Explicit nine-workflow 3.5.10 wiring, with retained historical control ownership."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import sys

import cpq1_metadata_current_v1 as migration
import run_cpq1_historical_controls_v4 as historical
import test_pq_provider_ci as original_wiring

SELF = "scripts/ci/pq_provider_wiring_3510_v1.py"
SCHEMA = "trnm-pq-provider-wiring-3510-v1"
require = migration.require

def validate_current_bytes(root, profile):
    restored = {}
    current_call_count = 0
    for path in migration.WORKFLOWS:
        current = migration.read_regular(root, path)
        old = migration.restore_recipe(current, profile["workflow_transformations"][path])
        migration.compare_workflow_bytes(path, old, current, profile)
        restored[path] = old.decode()
        # Trigger patterns are not executable invocations.
        calls = [line for line in current.decode().splitlines() if not line.strip().startswith("-")
                 and re.search(r"\bbash " + re.escape(migration.PROVIDER_SCRIPT) + r"(?:\s|$)", line)]
        expected = 4 if path.endswith("/trnm-required-baseline.yml") else 1
        require(len(calls) == expected, "current provider call denominator differs: " + path)
        require(not any(re.search(r"\bbash " + re.escape(migration.OLD_PROVIDER_SCRIPT) + r"(?:\s|$)", line)
                        for line in current.decode().splitlines()), "unmigrated current provider invocation")
        current_call_count += len(calls)
    require(current_call_count == 12, "nine current workflows must retain twelve lexical calls")
    # Original structural/ordering/refusal semantics are evaluated on their own
    # fixed historical bytes. Full reversible comparison above owns current bytes.
    original_wiring.validate_workflow(restored[".github/workflows/trnm-required-baseline.yml"])
    original_wiring.validate_auxiliary({name: restored[".github/workflows/" + name]
                                       for name in original_wiring.AUXILIARY})
    original = migration.read_regular(root, migration.OLD_PROVIDER_SCRIPT)
    current = migration.read_regular(root, migration.PROVIDER_SCRIPT)
    original_wiring.validate_script(original.decode())
    migration.validate_provider_script(original, current)
    return {"current_workflows": 9, "current_lexical_provider_calls": 12,
            "original_provider_script_retained": True, "provider_change": "exact-two-reviewed-literals",
            "current_provider_script_sha256": migration.sha(current),
            "historical_source_assertions_checked": True, "ordinary_native_interop_executed": False}

def inspect(root):
    source = migration.GitSnapshot(root)
    for module, path in ((sys.modules[__name__], SELF), (migration, migration.SELF),
                         (historical, historical.SELF), (original_wiring, "scripts/ci/test_pq_provider_ci.py")):
        migration.checked_loaded(module, source, path)
    observed = migration.inspect_repository_workflows(root, source.commit)
    profile, _ = migration.load_profile(root)
    wiring = validate_current_bytes(root, profile)
    source.unchanged()
    return {"schema": SCHEMA, "result": "SOURCE_WIRING_ONLY", "status": "HOLD",
            "source_commit": source.commit, "source_tree": source.tree,
            "current_migration": observed, "wiring": wiring, "qualification": dict(migration.QUALIFICATION)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--source-only", action="store_true", help="No historical controls; never native acceptance")
    args = parser.parse_args()
    try:
        value = inspect(args.root)
        if not args.source_only:
            temporary = Path(os.environ["RUNNER_TEMP"])
            require(temporary.is_absolute() and temporary == temporary.resolve(strict=True), "canonical runner temporary required")
            receipt_parent = Path(os.environ.get("TRNM_CI_RECEIPT_DIR", str(temporary / "ci-observations")))
            require(receipt_parent.is_dir() and receipt_parent == receipt_parent.resolve(strict=True), "existing uploaded receipt directory required")
            value["historical_controls"] = historical.run(args.root, receipt_parent / "pq3510-wiring-historical-controls",
                                                          value["source_commit"])
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "status": "HOLD", "reason": str(error),
                          "qualification": migration.QUALIFICATION}), file=sys.stderr)
        return 1
    print(json.dumps(value, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
