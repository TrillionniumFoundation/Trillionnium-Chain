#!/usr/bin/env python3
"""Separate current Git/provider observations from the frozen root model."""
import argparse
import json
from pathlib import Path
import sys

import pq_root_composition_current_owner_v4 as owner

SELF = "scripts/ci/pq_root_dependency_current_v4.py"
SCHEMA = "trnm-pq-root-dependency-current-result-v4"


def inspect_context(ctx):
    owner.checked_loaded(sys.modules[__name__], ctx["source"], SELF, ctx["read_regular"])
    original = owner.load_contract(ctx, "pq_root_dependency_register")
    raw = ctx["source"].read(original.DEFAULT_MANIFEST)
    data = original.strict_json(raw)
    model = original.validate_manifest(data)
    model["manifest_sha256"] = owner.sha(raw)
    owner.require(model["source_files_checked"] is False and model["source_revision_bound"] is False,
                  "pure historical model acquired source qualification")
    owner.require(model["actual_lifetime_failure_bound"] is None
                  and model["composition_coverage_proved"] is False
                  and model["whole_chain_pq_qualified"] is False
                  and model["production_activation"] is False,
                  "historical model acquired qualification")
    profile = ctx["profile"]
    owner.require(data["source_files_sha256"] == profile["historical_root_source_sha256"]
                  and set(original.SOURCE_PATHS) == set(profile["root_source_paths"]),
                  "frozen root manifest source domain changed")
    observed = {path: owner.sha(ctx["source"].read(path)) for path in original.SOURCE_PATHS}
    changes = owner.inspect_root_delta(profile, observed)
    return {
        "schema": SCHEMA, "result": "PASS", "status": "HOLD",
        "historical_model": model,
        "historical_owner": {
            "commit": profile["historical_commit"], "tree": profile["historical_tree"],
            "old_source_inspection_transferred": False,
            "historical_controls": "run_pq_root_composition_historical_v4.py --suite root",
        },
        "current_source_observation": {
            "source_commit": ctx["source"].commit, "source_tree": ctx["source"].tree,
            "source_files_checked": True, "source_revision_bound": True,
            "scope": "46-actual-Git-inputs-and-current-V4-provider-correspondence",
            "source_files_sha256": dict(sorted(observed.items())), "source_file_count": 46,
            "source_snapshot_sha256": owner.sha(owner.canonical(dict(sorted(observed.items())))),
            "explicit_dependency_input_changes": changes,
            "historical_snapshot_accepted_as_current": False,
            "complete_program_semantics_verified": False,
        },
        "actual_provider_observation": owner.provider_summary(ctx),
        "qualification": dict(owner.QUALIFICATION),
        "native_build_or_test_executed": False, "dependency_policy_verified": False,
    }


def inspect(root):
    ctx = owner.context(root)
    report = inspect_context(ctx)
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
