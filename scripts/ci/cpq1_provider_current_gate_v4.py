#!/usr/bin/env python3
"""Versioned 3.5.10 current orchestration owner; original V2 gate/profile remain unchanged.

This composes the preserved original profile predicates, the explicit V4 whole
workflow transformation and the real complete V4 inspector. It never invokes
the old V2 current gate on changed workflows and relabels its refusal as success.
Source correspondence does not qualify native cryptography or activate PoN.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

import cpq1_metadata_current_v1 as migration
import cpq1_provider_current_gate_v2 as old_gate
import pq_provider_wiring_3510_v1 as wiring

SELF = "scripts/ci/cpq1_provider_current_gate_v4.py"
SCHEMA = "trnm-cpq1-provider-current-gate-result-v4"
QUALIFICATION = {**old_gate.QUALIFICATION, **migration.QUALIFICATION}
require = migration.require

def bind(source, paths):
    result = {}
    for path in paths:
        raw = source.read(path)
        require(migration.read_regular(source.root, path) == raw, "current worktree/Git input differs: " + path)
        result[path] = raw
    return result

def inspect(root, expected_commit, kind, candidate, base=None):
    root = Path(root).absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(source.commit, source.parents, expected_commit, kind, candidate, base)
    baseline = migration.GitSnapshot(root, migration.BASELINE_COMMIT)
    require(baseline.tree == migration.BASELINE_TREE, "actual8339 baseline tree differs")
    migration.checked_loaded(sys.modules[__name__], source, SELF)
    migration.checked_loaded(migration, source, migration.SELF)
    migration.checked_loaded(old_gate, source, "scripts/ci/cpq1_provider_current_gate_v2.py")
    migration.checked_loaded(migration.prior, source, "scripts/ci/cpq1_ci_migration_v2.py")
    profile, profile_raw = migration.load_profile(root)
    initial = bind(source, (*migration.ORCHESTRATION, *profile["preserved_source_sha256"]))
    require(initial[migration.PROFILE] == profile_raw, "profile differs from tested source")
    for path, digest in profile["preserved_source_sha256"].items():
        require(initial[path] == baseline.read(path) and hashlib.sha256(initial[path]).hexdigest() == digest,
                "preserved guard/provider input changed: " + path)
    module_root = str(root / "scripts/ci")
    sys.path.insert(0, module_root)
    try:
        for name, relative in old_gate.MODULES.items():
            if name in sys.modules:
                migration.checked_loaded(sys.modules[name], source, relative)
            module = importlib.import_module(name)
            migration.checked_loaded(module, source, relative)
    finally:
        sys.path.pop(0)
    original_gate = sys.modules["cpq1_current_gate"]
    frozen = sys.modules["check_pq_research_integration"]
    provider = sys.modules["check_pq_source_provider_candidate_v4"]
    original = migration.strict_json(source.read(frozen.REL_MANIFEST))
    initial.update(bind(source, (*old_gate.original_inputs(original), provider.CONFIG)))
    original_gate._check_original_contracts(root, original)
    require(original["native_network_owner_slice_v2"]["canonical_provider"] == "RustCrypto/ml-dsa-0.1.1",
            "historical profile provider relabelled")
    workflows = migration.inspect_repository_workflows(root, expected_commit)
    # No saved-result argument, mock result or PASS fallback is permitted.
    migration.checked_loaded(wiring, source, wiring.SELF)
    migration.checked_loaded(wiring.historical, source, wiring.historical.SELF)
    migration.checked_loaded(wiring.original_wiring, source, "scripts/ci/test_pq_provider_ci.py")
    openssl_wiring = wiring.validate_current_bytes(root, profile)
    observed = provider.inspect(root)
    require(observed["schema"] == "trnm-pq-source-provider-candidate-result-v4"
            and observed["result"] == "PASS" and observed["status"] == "HOLD"
            and observed["source_commit"] == source.commit and observed["source_tree"] == source.tree
            and observed["qualification"] == provider.QUALIFICATION,
            "fresh complete V4 observation identity/scope differs")
    for path, value in initial.items():
        require(migration.read_regular(root, path) == value == source.read(path), "current input changed during inspection")
    source.unchanged(); baseline.unchanged()
    return {"schema": SCHEMA, "result": "PASS", "status": "HOLD", "source_commit": source.commit,
            "source_tree": source.tree, "source_kind": kind, "candidate_commit": candidate,
            "base_commit": base if kind == "prospective-merge" else None,
            "historical_profile_semantic_predicates_checked": True,
            "historical_profile_canonical_provider": "RustCrypto/ml-dsa-0.1.1",
            "current_provider": "RustCrypto/ml-dsa-0.1.3", "current_source_owner": "CPQ-V4-METADATA-CURRENT-V1",
            "metadata_binding": profile["current_metadata_owner"],
            "old_V2_current_gate_accepted_changed_workflows": False,
            "old_V3_current_gate_accepted_changed_workflows": False,
            "old_V3_gate_profile_and_32_controls_preserved": True,
            "historical_provider_wiring_9_controls_preserved": True,
            "current_openssl_provider": "3.5.10", "openssl_wiring": openssl_wiring,
            "old_V2_gate_profile_and_13_controls_preserved": True,
            "historical_0238_overall_result": "cancelled", "historical_result_transferred": False,
            "workflow_migration": workflows, "provider_correspondence": observed,
            "checked_input_sha256": {p: hashlib.sha256(v).hexdigest() for p,v in initial.items()},
            "scope": "source-and-provider-correspondence-only; original native commands retain separate results",
            "qualification": dict(QUALIFICATION)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--kind", choices=("head", "prospective-merge"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base")
    args = parser.parse_args()
    try:
        report = inspect(args.root, args.expected_commit, args.kind, args.candidate, args.base)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "status": "HOLD",
                          "reason": str(error), "error_type": type(error).__name__,
                          "qualification": QUALIFICATION}, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
