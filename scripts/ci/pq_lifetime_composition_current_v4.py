#!/usr/bin/env python3
"""Observe current source union while all historical lifetime bounds stay unknown."""
import argparse
import copy
import json
from pathlib import Path
import sys

import pq_root_composition_current_owner_v4 as owner
import pq_root_dependency_current_v4 as current_root

SELF = "scripts/ci/pq_lifetime_composition_current_v4.py"
SCHEMA = "trnm-pq-lifetime-composition-current-result-v4"


def check_child_contracts(original, old_model, root_model, current_sources):
    for name, model in (("legacy", old_model), ("root", root_model)):
        owner.require(model["manifest_sha256"] == original.INPUTS[name]["sha256"],
                      "child manifest changed: " + name)
        owner.require(model["actual_lifetime_failure_bound"] is None
                      and model["composition_coverage_proved"] is False
                      and model["whole_chain_pq_qualified"] is False
                      and model["production_activation"] is False,
                      "changed child qualification requires a new review")
    owner.require(old_model["experiment"]["source_revision"] == original.INPUTS["legacy"]["declared_revision"]
                  and root_model["review_base_revision"] == original.INPUTS["root"]["declared_revision"],
                  "historical child revision semantics differ")
    owner.require(old_model["purpose"] == "research-model" and old_model["source_revision_bound"] is False
                  and current_sources["source_files_checked"] is True
                  and current_sources["source_revision_bound"] is False
                  and root_model["source_files_checked"] is False
                  and root_model["source_revision_bound"] is False,
                  "historical model and current observation scopes were conflated")
    owner.require(len(old_model["unknown_terms"]) == 8
                  and len(root_model["domain_failure_bounds"]) == 8
                  and all(value is None for value in root_model["domain_failure_bounds"].values()),
                  "new component bounds require explicit experiment and coverage review")


def inspect(root):
    ctx = owner.context(root)
    owner.checked_loaded(sys.modules[__name__], ctx["source"], SELF, ctx["read_regular"])
    original = owner.load_contract(ctx, "pq_lifetime_composition")
    legacy = owner.load_contract(ctx, "pq_lifetime_budget")
    original_root = owner.load_contract(ctx, "pq_root_dependency_register")
    current_lifetime = owner.load_contract(ctx, "pq_lifetime_current_v2")
    raw = ctx["source"].read(original.DEFAULT_MANIFEST)
    model = original.validate_manifest(legacy.strict_json(raw))
    owner.require(model["source_binding_scope"] == "unbound"
                  and model["source_revision_bound"] is False
                  and model["declared_source_union_consistent"] is False,
                  "pure historical composition model acquired a source binding")
    frozen = ctx["source"].read(original.FROZEN_COMPOSITION["path"])
    owner.require(owner.sha(frozen) == original.FROZEN_COMPOSITION["sha256"],
                  "frozen composition bytes changed")
    children = {}
    for name, item in original.INPUTS.items():
        child_raw = ctx["source"].read(item["path"])
        owner.require(owner.sha(child_raw) == item["sha256"], "child input identity changed: " + name)
        children[name] = legacy.strict_json(child_raw)
    event = current_lifetime.inspect(ctx["root"])
    old_model = event["frozen_model"]
    event_sources = event["current_source_correspondence"]
    owner.require(event_sources["map_sha256"] == original.CURRENT_CORRESPONDENCE["sha256"]
                  and event_sources["source_snapshot_sha256"] == original.CURRENT_CORRESPONDENCE["source_snapshot_sha256"],
                  "current event correspondence differs from the original reviewed input")
    root_report = current_root.inspect_context(ctx)
    root_model = root_report["historical_model"]
    root_sources = root_report["current_source_observation"]
    check_child_contracts(original, old_model, root_model, event_sources)
    owner.require(root_sources["source_files_checked"] is True and root_sources["source_revision_bound"] is True,
                  "current root source was not separately observed")
    actual_event = {path: owner.sha(ctx["source"].read(path)) for path in ctx["profile"]["current_event_source_sha256"]}
    owner.require(actual_event == event_sources["source_files_sha256"], "disk event inputs differ from actual Git inputs")
    files = owner.check_union(ctx["profile"], actual_event, root_sources["source_files_sha256"])
    owner.require(files == original.merge_source_maps(actual_event, root_sources["source_files_sha256"]),
                  "original and current source union functions disagree")
    scopes = original.bridge_primitives(children["legacy"], children["root"])
    allocated = legacy.probability(old_model["allocated_sum"], "allocated sum")
    target = legacy.probability(old_model["target"], "target")
    report = {
        "schema": SCHEMA, "result": "PASS", "status": "HOLD",
        "historical_composition_model": model,
        "historical_root_model": root_model,
        "historical_owner": root_report["historical_owner"] | {
            "historical_controls": "run_pq_root_composition_historical_v4.py --suite composition",
        },
        "composition_manifest_sha256": owner.sha(raw),
        "input_manifests": copy.deepcopy(original.INPUTS),
        "legacy_frozen_model_identity": event["frozen_model_identity"],
        "legacy_current_source_correspondence": event_sources,
        "root_declared_source_snapshot_sha256": root_model["declared_source_snapshot_sha256"],
        "current_source_observation": {
            "source_commit": ctx["source"].commit, "source_tree": ctx["source"].tree,
            "source_files_checked": True, "source_revision_bound": True,
            "scope": "66-actual-Git-inputs-under-provider-and-reviewed-event-owners",
            "source_owner_coverage": copy.deepcopy(ctx["source_owner_coverage"]),
            "declared_source_union_consistent": True,
            "source_counts": {"legacy": 21, "root": 46, "shared": 1, "union": 66},
            "source_files_sha256": files,
            "source_snapshot_sha256": owner.sha(owner.canonical(files)),
            "shared_source_paths": ctx["profile"]["shared_source_paths"],
            "explicit_root_dependency_input_changes": root_sources["explicit_dependency_input_changes"],
            "historical_snapshot_accepted_as_current": False,
            "complete_program_semantics_verified": False,
        },
        "primitive_scope_union": scopes, "shared_primitive_scope_count": len(scopes),
        "unknown_lifetime_query_budgets": sorted(scopes),
        "unknown_role_lifetime_populations": list(original_root.ROLES),
        "legacy_declared_arithmetic": {
            "experiment": old_model["experiment"], "model_arithmetic_sum": old_model["model_arithmetic_sum"],
            "unknown_terms": old_model["unknown_terms"], "not_transferred_to_joint_experiment": True,
        },
        "allocation_headroom": legacy.rational(target - allocated), "allocation_is_target_only": True,
        "domain_failure_bounds": {name: None for name in original_root.DOMAINS},
        "actual_provider_observation": owner.provider_summary(ctx),
        "qualification": dict(owner.QUALIFICATION),
        "native_build_or_test_executed": False, "dependency_policy_verified": False,
    }
    owner.finish(ctx)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        report = inspect(args.root)
    except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
        print(json.dumps(owner.failure(SCHEMA, error), sort_keys=True))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
