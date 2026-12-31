#!/usr/bin/env python3
'Execute retained generation-native-current-v14 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import sys
import traceback
import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
COUNTS = {
    "normal_calls_per_backend": 7, "native_readback_calls": 14,
    "native_readback_stage_calls": 56, "native_witness_current_calls": 14,
    "native_witness_stage_calls": 126, "native_physical_effect_calls": 112,
    "actual_clock_reads": 56, "actual_sign_and_selfverify_calls": 14,
    "actual_reply_verify_calls": 14, "actual_current_transport_calls": 14,
    "actual_full_snapshots": 28, "original_public_current_calls": 7,
    "complete_original_fields": 9, "original_deadline_ns": 250000000,
    "proof_callbacks_executed": 0, "native_owner_pairs": 4,
}


def qualify(input_receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT),
                   "Use fresh evidence outside the producer")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.generation-native-current-v14.v48-v64', "status": "FAIL",
              "expected_head": expected_head, "normal_composition_qualified": False,
              "old_results_reused": False, "source_unchanged": False,
              "whole_chain_native": False, "production_activation": False}
    before = None
    try:
        _, env = current_profile.load_inputs('generation-native-current-v14', input_receipt, ROOT, expected_head)
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        gate = output / "qualification"
        process = inputs.run(output, "original-normal-composition-gate", [sys.executable, "-B", "-m",
            "hia.platform.generation_sqlite_readback_native_current_v14.qualify", "--output", gate],
            cwd=ROOT, env=env, timeout=1800, check=False)
        result["gate_exit_code"] = process.returncode
        observed = json.loads((gate / "result.json").read_bytes())
        result["qualification_receipt"] = inputs.identity(gate / "result.json")
        inputs.require(process.returncode == 0
                       and observed["schema"] == "trnm.generation-native-current-readback-normal-gate.v14"
                       and observed["status"] == "NORMAL_DOMAIN_PASS"
                       and observed["v11_v13_composition_qualified"] is True
                       and observed["source_unchanged"] is True
                       and observed["original_public_oracle_unchanged"] is True
                       and observed["source_only_oracle"] is False
                       and observed["git_before"][0] == expected_head
                       and observed["git_after"] == observed["git_before"],
                       "The exact-head original normal composition gate did not pass")
        inputs.require(all(observed[key] == value for key, value in COUNTS.items())
                       and set(observed["backends"]) == {"selfhost", "direct"}
                       and set(observed["comparisons"]) == {"selfhost", "direct"},
                       "Actual complete native/original call roster differs")
        for flag in ("two_real_closed_snapshots_per_call", "native_current_packet_reaches_real_readback",
                     "actual_cold_witness_reopen", "persistent_private_native_last_verified",
                     "valid_unknown_does_not_quarantine"):
            inputs.require(observed[flag] is True, "Missing actual composition observation: " + flag)
        for flag in ("external_authenticated_current_callback", "host_business_decision_proxy",
                     "runtime_c_carrier", "canonical_auth_constructor_retired",
                     "original_v3_constructor_retired", "inherited_deadline_migrated",
                     "advance_or_cas_late_match_migrated", "all_error_equivalence",
                     "rollback_or_fault_qualification", "production_activation"):
            inputs.require(observed[flag] is False, "Normal gate scope changed: " + flag)
        current_profile.load_inputs('generation-native-current-v14', input_receipt, ROOT, expected_head)
        result.update(status="PENDING_SOURCE_INTERVAL", actual_counts=COUNTS,
                      comparisons=observed["comparisons"], original_public_oracle_unchanged=True,
                      native_images={name: data["image"] for name, data in observed["backends"].items()})
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "producer-after.json", after)
                inputs.require(before == after, "Actual producer changed during the native gate")
                result["source_unchanged"] = True
            except Exception as error:
                result.update(status="FAIL", source_interval_failure=repr(error))
                (output / "source-interval-failure.txt").write_text(traceback.format_exc())
        if result["status"] == "PENDING_SOURCE_INTERVAL" and result["source_unchanged"]:
            result.update(status="PASS", normal_composition_qualified=True)
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in
                      ("status", "expected_head", "normal_composition_qualified")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
