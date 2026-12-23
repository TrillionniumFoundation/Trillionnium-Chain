#!/usr/bin/env python3
'Execute retained worker-current-v42 native observations under genuine current V42 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import sys
import traceback
import hia_exact_ci_inputs as inputs
import hia_current_profile_v50 as current_profile

ROOT = Path(__file__).resolve().parents[2]


def qualify(input_receipt, expected_head, donor, output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    inputs.require(not output.exists() and not target.exists()
                   and not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT)
                   and not output.is_relative_to(target) and not target.is_relative_to(output),
                   "Use fresh independent evidence and target directories")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.worker-current-v42.v14', "status": "FAIL",
              "expected_head": expected_head, "full_worker_accepted": False,
              "old_results_reused": False, "production_activation": False}
    try:
        _, env = current_profile.load_inputs('worker-current-v42', input_receipt, ROOT, expected_head)
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        gate = output / "qualification"
        process = inputs.run(output, "complete-original-v9-gate", [sys.executable, "-B", "-m",
            "hia.platform.worker_ingress_current_graph_v14.qualify", "--output", gate,
            "--target-dir", target, "--donor", donor, "--expected-head", expected_head], cwd=ROOT, env=env, timeout=9000, check=False)
        observed = json.loads((gate / "result.json").read_bytes())
        result.update(qualification_receipt=inputs.identity(gate / "result.json"), gate_exit_code=process.returncode)
        inputs.require(process.returncode == 0 and observed["status"] == "PASS"
                       and observed["schema"] == "trnm.worker-current-v49-source-pair-qualification.v14"
                       and observed["comparison"]["current_v49_metadata_intervals_verified"] is True
                       and observed["comparison"]["complete_current_test_names_verified"] is True
                       and observed["comparison"]["current_required_counts"] == {'reference': {'trnm-worker-agent': 407, 'flush_bounded_runtime': 5, 'private_submit_stdio': 5}, 'candidate': {'trnm-worker-agent': 475, 'flush_bounded_runtime': 5, 'private_submit_stdio': 5}}
                       and observed["comparison"]["historical_counts"] == {'reference': {'trnm-worker-agent': 390, 'flush_bounded_runtime': 5, 'private_submit_stdio': 5}, 'candidate': {'trnm-worker-agent': 458, 'flush_bounded_runtime': 5, 'private_submit_stdio': 5}}
                       and observed["full_worker_accepted"] is True
                       and observed["actual_reference"]["head"] == expected_head
                       and observed["all_actual_source_domains_unchanged"] is True
                       and observed["current_graph_donor_tool_package_intervals_verified"] is True
                       and observed["current_v49_checkout_intervals_verified"] is True
                       and observed["hia_donor_commit"] == "d7624f818394c5d365f5d610dbd125396aa3cf7d",
                       "The genuine current-graph Worker source-pair gate did not pass")
        phases = {}
        for role, wanted in (("reference", (407, 5, 5)), ("candidate", (475, 5, 5))):
            phase, counts = observed["actual_worker_phases"][role], {}
            inputs.require(phase["current_v49_metadata"]["through_end_verified"] is True
                           and phase["current_v49_metadata"]["role"] == role
                           and phase["current_v49_metadata"]["candidate_metadata_relabelled_as_default"] is False,
                           "Actual Worker metadata/source interval did not close")
            for name, count in zip(("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio"), wanted):
                suite = phase["suites"][name]
                execution = suite["execution"]
                inputs.require(len(suite["roster"]) == count and suite["filtered"] is False
                               and execution["passed"] == count and execution["failed"] == 0
                               and execution["complete_roster_executed"] is True
                               and execution["status"] == "PASS" and execution["exit_code"] == 0
                               and execution["timed_out"] is False, "Actual complete execution differs")
                counts[name] = {"roster": len(suite["roster"]), "passed": execution["passed"], "failed": execution["failed"]}
            inputs.require(phase["status"] == phase["fmt"]["status"] == phase["strict_clippy"]["status"] == "PASS",
                           "Actual formatting or strict Clippy gate failed")
            phases[role] = {"counts": counts, "fmt": phase["fmt"], "strict_clippy": phase["strict_clippy"],
                            "actual_context": phase["actual_context"]}
        current_profile.load_inputs('worker-current-v42', input_receipt, ROOT, expected_head)
        after = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-after.json", after)
        inputs.require(before == after, "Actual producer changed during the complete Worker gate")
        result.update(status="PASS", full_worker_accepted=True, actual_worker_phases=phases,
                      native_package=observed["native_package"], source_unchanged=True)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.donor, args.output, args.target_dir)
    print(json.dumps({key: result[key] for key in ("status", "expected_head", "full_worker_accepted")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
