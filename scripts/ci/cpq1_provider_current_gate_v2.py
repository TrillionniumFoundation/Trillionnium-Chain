#!/usr/bin/env python3
"""Explicit current-provider CI gate. Metadata/source PASS never grants qualification.

The original CPQ1 gate and historical 0.1.1 profiles remain unchanged. This
version composes their original semantic predicates with the real V4 provider
inspector, preserving actual tested HEAD or prospective-merge identity.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys

import cpq1_ci_migration_v2 as migration

SCHEMA = "trnm-cpq1-provider-current-gate-result-v2"
MANIFEST = "config/pon/cpq1-provider-current-gate-v2.json"
SELF = "scripts/ci/cpq1_provider_current_gate_v2.py"
MODULES = {
    "pq_source_reader": "scripts/ci/pq_source_reader.py",
    "check_pq_research_integration": "scripts/ci/check_pq_research_integration.py",
    "pq_corpus_current_v2": "scripts/ci/pq_corpus_current_v2.py",
    "cpq1_current_gate": "scripts/ci/cpq1_current_gate.py",
    "check_pq_source_provider_candidate_v4": "scripts/ci/check_pq_source_provider_candidate_v4.py",
}
ORCHESTRATION = (
    SELF, "scripts/ci/cpq1_ci_migration_v2.py",
    "scripts/ci/test_cpq1_provider_current_gate_v2.py", MANIFEST,
    "scripts/ci/test_cpq1_current_gate.py", "scripts/ci/test_pq_provider_current_ci_v4.py",
    *migration.WORKFLOWS,
)
QUALIFICATION = {
    "native_profile_contract_qualified": False,
    "native_cryptography_qualified": False,
    "whole_chain_pq_qualified": False,
    "production_activation": False,
    "old_campaign_qualification_transferred": False,
}
require = migration.require


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def finite(value):
        raise migration.MigrationError("nonfinite JSON value")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite)


def validate_manifest(value):
    fields = {
        "schema", "status", "baseline_commit", "historical_provider",
        "candidate_provider", "preserved_execution_modules_sha256",
        "orchestration_paths", "qualification", "scope", "required_integration",
    }
    require(type(value) is dict and set(value) == fields, "source manifest fields differ")
    require(value["schema"] == "trnm-cpq1-provider-current-gate-source-v2"
            and value["status"] == "HOLD"
            and value["baseline_commit"] == migration.BASELINE_COMMIT,
            "source manifest namespace/baseline differs")
    require(value["historical_provider"] == "RustCrypto/ml-dsa-0.1.1"
            and value["candidate_provider"] == "RustCrypto/ml-dsa-0.1.3",
            "provider identities cannot be relabelled")
    require(type(value["qualification"]) is dict
            and set(value["qualification"]) == set(QUALIFICATION)
            and all(value["qualification"][key] is False for key in QUALIFICATION),
            "source manifest grants qualification")
    require(value["orchestration_paths"] == list(ORCHESTRATION),
            "new orchestration domain differs")
    require(type(value["preserved_execution_modules_sha256"]) is dict
            and set(value["preserved_execution_modules_sha256"]) == set(MODULES.values()),
            "preserved execution module roster differs")
    require(all(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest)
                for digest in value["preserved_execution_modules_sha256"].values()),
            "preserved execution-module digest must be complete SHA-256")
    require(value["scope"] == "new-CI-orchestration-domain; original-V4-provider-domain-separate",
            "source manifest scope differs")
    require(type(value["required_integration"]) is str and bool(value["required_integration"].strip()),
            "required integration boundary is absent")
    return value


def bind_worktree(source, paths):
    result = {}
    for path in paths:
        raw = source.read(path)
        require(migration.read_regular(source.root, path) == raw,
                "working input differs from tested commit: " + path)
        result[path] = raw
    return result


def check_loaded_module(module, source, relative):
    require(Path(module.__file__).resolve() == (source.root / relative).resolve(),
            "execution module loaded from another source: " + relative)
    require(Path(module.__file__).read_bytes() == source.read(relative),
            "execution module differs from committed source: " + relative)


def original_inputs(manifest):
    require(type(manifest) is dict, "original manifest is not an object")
    network = manifest.get("native_network_owner_slice_v2")
    account = manifest.get("native_account_owner_slice_v1")
    require(type(network) is dict and type(account) is dict,
            "original native profile slices are absent")
    evidence = (network.get("evidence"), account.get("evidence"))
    for path in evidence:
        migration.source_path(path)
    return (
        "config/pon/pq-cross-branch-corpus-v1.json",
        "config/consensus-mainline.json", "config/pon/devnet-v1.json",
        "config/pon/post-quantum-transition-v1.json", *evidence,
    )


def inspect(root, expected_commit, kind, candidate, base=None):
    root = Path(root).absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(
        source.commit, source.parents, expected_commit, kind, candidate, base)
    baseline = migration.GitSnapshot(root, migration.BASELINE_COMMIT)
    check_loaded_module(sys.modules[__name__], source, SELF)
    check_loaded_module(migration, source, "scripts/ci/cpq1_ci_migration_v2.py")
    initial = bind_worktree(source, ORCHESTRATION)
    manifest = validate_manifest(strict_json(initial[MANIFEST]))
    for name, relative in MODULES.items():
        raw = source.read(relative)
        require(raw == baseline.read(relative), "original guard/provider module changed: " + relative)
        require(hashlib.sha256(raw).hexdigest() ==
                manifest["preserved_execution_modules_sha256"][relative],
                "preserved execution-module digest differs: " + relative)
    initial.update(bind_worktree(source, MODULES.values()))

    module_root = str(root / "scripts/ci")
    sys.path.insert(0, module_root)
    try:
        for name, relative in MODULES.items():
            if name in sys.modules:
                check_loaded_module(sys.modules[name], source, relative)
            module = importlib.import_module(name)
            check_loaded_module(module, source, relative)
    finally:
        sys.path.pop(0)

    old = sys.modules["cpq1_current_gate"]
    frozen = sys.modules["check_pq_research_integration"]
    provider = sys.modules["check_pq_source_provider_candidate_v4"]
    initial.update(bind_worktree(source, (provider.CONFIG,)))
    original = strict_json(source.read(frozen.REL_MANIFEST))
    initial.update(bind_worktree(source, original_inputs(original)))
    # This is the original complete predicate, not a copied or relaxed subset.
    old._check_original_contracts(root, original)
    require(original["native_network_owner_slice_v2"]["canonical_provider"] ==
            "RustCrypto/ml-dsa-0.1.1", "historical provider assertion changed")
    workflow_result = migration.inspect_repository_workflows(root, expected_commit)

    # Must run the actual provider inspector. There is no fixture-PASS switch.
    observed = provider.inspect(root)
    require(observed["schema"] == "trnm-pq-source-provider-candidate-result-v4"
            and observed["result"] == "PASS" and observed["status"] == "HOLD"
            and observed["source_commit"] == source.commit
            and observed["source_tree"] == source.tree
            and observed["qualification"] == provider.QUALIFICATION,
            "actual V4 result/identity/qualification differs")
    for path, before in initial.items():
        require(migration.read_regular(root, path) == before == source.read(path),
                "checked input changed during inspection: " + path)
    source.unchanged()
    baseline.unchanged()
    return {
        "schema": SCHEMA, "result": "PASS", "status": "HOLD",
        "source_commit": source.commit, "source_tree": source.tree,
        "source_kind": kind, "candidate_commit": candidate,
        "base_commit": base if kind == "prospective-merge" else None,
        "historical_profile_semantic_predicates_checked": True,
        "historical_profile_canonical_provider": "RustCrypto/ml-dsa-0.1.1",
        "historical_profile_relabelled": False,
        "historical_profile_accepted_for_new_provider": False,
        "current_provider": "RustCrypto/ml-dsa-0.1.3",
        "orchestration_domain": manifest["scope"],
        "checked_input_sha256": {p: hashlib.sha256(v).hexdigest() for p, v in initial.items()},
        "workflow_migration": workflow_result,
        "provider_correspondence": observed,
        "qualification": dict(QUALIFICATION),
        "scope": "source-and-provider-correspondence-only; native commands retain separate results",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--kind", choices=("head", "prospective-merge"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base")
    args = parser.parse_args()
    try:
        result = inspect(args.root, args.expected_commit, args.kind, args.candidate, args.base)
    except Exception as error:
        # Every exception is a failed gate; no provider/contract fallback exists.
        result = {"schema": SCHEMA, "result": "REFUSE", "status": "HOLD",
                  "error_type": type(error).__name__, "reason": str(error),
                  "qualification": dict(QUALIFICATION)}
        print(json.dumps(result, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
