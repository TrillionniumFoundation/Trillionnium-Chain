#!/usr/bin/env python3
'Execute retained generation-witness-binding-v15 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import sys
import traceback
import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
COUNTS = {
    "actual_original_cases": 27, "actual_native_calls": 54,
    "actual_native_binding_calls": 46, "actual_native_writer_pin_calls": 8,
    "actual_original_persisted_canonical_rows": 8,
    "actual_original_owned_client_constructors": 4,
    "actual_native_successful_canonical_outputs": 16,
}


def qualify(input_receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),
                   "Fresh evidence outside the producer required")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.generation-witness-binding-v15.v48-v64', "status": "FAIL",
              "expected_head": expected_head, "semantic_binding_qualified": False,
              "old_results_reused": False, "source_unchanged": False,
              "full_constructor_retired": False, "whole_chain_native": False,
              "production_activation": False}
    before = None
    try:
        _, env = current_profile.load_inputs('generation-witness-binding-v15', input_receipt, ROOT, expected_head)
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        gate = output / "qualification"
        process = inputs.run(output, "original-binding-semantic-gate", [sys.executable, "-B", "-m",
            "hia.platform.generation_witness_binding_v15.qualify", "--output", gate],
            cwd=ROOT, env=env, timeout=1800, check=False)
        result["gate_exit_code"] = process.returncode
        observed = json.loads((gate / "result.json").read_bytes())
        result["qualification_receipt"] = inputs.identity(gate / "result.json")
        inputs.require(process.returncode == 0
                       and observed["schema"] == "trnm.generation-witness-binding-normal-gate.v15"
                       and observed["status"] == "SEMANTIC_DOMAIN_PASS"
                       and observed["source_layout"] == "repository"
                       and observed["git_before"][0] == expected_head
                       and observed["git_after"] == observed["git_before"]
                       and observed["source_commit_matches_entire_worktree"] is True
                       and observed["git_worktree_before"] == observed["git_worktree_after"] == [],
                       "The actual exact-head binding semantic gate did not pass")
        inputs.require(all(observed[key] == value for key, value in COUNTS.items())
                       and set(observed["builds"]) == {"direct", "selfhost"}
                       and set(observed["comparisons"]) == {"direct", "selfhost"},
                       "Actual native/original constructor census differs")
        for flag in ("semantic_binding_qualified", "fresh_native_builds", "qualified_hia_program_preserved",
                     "original_oracle_source_unchanged", "source_interval_unchanged",
                     "both_native_observations_before_original", "verifier_expansion_and_custody_retained",
                     "runtime_hashes_in_hia"):
            inputs.require(observed[flag] is True, "Actual semantic observation missing: " + flag)
        for flag in ("previous_native_images_reused", "previous_results_reused",
                     "original_oracle_results_supplied_to_native", "full_constructor_retired",
                     "native_constructor_authentication_retired", "whole_chain_native",
                     "production_authority_pins", "production_activation", "all_input_domains_proven"):
            inputs.require(observed[flag] is False, "Semantic qualification scope changed: " + flag)
        current_profile.load_inputs('generation-witness-binding-v15', input_receipt, ROOT, expected_head)
        result.update(status="PENDING_SOURCE_INTERVAL", actual_counts=COUNTS,
                      comparisons=observed["comparisons"], original_oracle_source_unchanged=True,
                      native_images={name: value["image_identity"] for name, value in observed["builds"].items()},
                      layout_transition=observed["layout_transition"])
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "producer-after.json", after)
                inputs.require(before == after, "Actual exact-head producer changed during qualification")
                result["source_unchanged"] = True
            except Exception as error:
                result.update(status="FAIL", source_interval_failure=repr(error))
                (output / "source-interval-failure.txt").write_text(traceback.format_exc())
        if result["status"] == "PENDING_SOURCE_INTERVAL" and result["source_unchanged"]:
            result.update(status="PASS", semantic_binding_qualified=True)
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in ("status", "expected_head", "semantic_binding_qualified")}))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
