#!/usr/bin/env python3
"""Run every retained Worker suite under separately admitted current V48/V64 inputs and closed V64 source intervals."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()

import hia_exact_ci_inputs_current_v48_v64 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
from hia.platform.worker_current_graph_v64 import contract as c

SCHEMA = "trnm.worker-current-v64-public-ci.v48-v64"


def load_inputs(path, expected_head):
    prepared, env = current_profile.load_inputs('worker-current-v12', path, ROOT, expected_head)
    c.require_current_inputs(prepared)
    return prepared, env


def qualify(input_receipt, expected_head, donor, output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    inputs.require(not output.exists() and not target.exists()
                   and not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT)
                   and not output.is_relative_to(target) and not target.is_relative_to(output),
                   "Use fresh independent evidence and target directories")
    output.mkdir(parents=True)
    result = {"schema": SCHEMA, "status": "FAIL", "expected_head": expected_head,
              "full_worker_accepted": False, "old_results_reused": False,
              "m12_node_feature_matrix_qualified": False, "production_activation": False}
    before = None
    try:
        inputs.require(c.ROOT == ROOT and Path(c.__file__).resolve(strict=True) ==
                       ROOT / "hia/platform/worker_current_graph_v64/contract.py",
                       "Current Worker contract belongs to another source")
        prepared, env = load_inputs(input_receipt, expected_head)
        result["current_inputs"] = {"schema": prepared["schema"],
            "producer_graph": prepared["producer_graph"], "receipt": inputs.identity(input_receipt)}
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        donor_before = c.donor_snapshot(donor)
        inputs.save(output / "donor-controls-before.json", donor_before)
        inputs.run(output, "unchanged-original-donor-controls", [sys.executable, "-B", "-m", "unittest", "-v",
            "hia.tests.test_worker_ingress_consumer_v9",
            "hia.tests.test_worker_private_consumer_v3_qualification_contract"],
            cwd=donor, env=env, timeout=180)
        donor_after = c.donor_snapshot(donor)
        inputs.save(output / "donor-controls-after.json", donor_after)
        inputs.require(donor_before == donor_after, "Original donor changed during its original controls")
        gate = output / "qualification"
        process = inputs.run(output, "complete-original-v9-gate-current-v41", [sys.executable, "-B", "-m",
            "hia.platform.worker_current_graph_v64.qualify", "--output", gate,
            "--target-dir", target, "--donor", donor, "--expected-head", expected_head],
            cwd=ROOT, env=env, timeout=9000, check=False)
        observed = json.loads((gate / "result.json").read_bytes())
        result.update(qualification_receipt=inputs.identity(gate / "result.json"), gate_exit_code=process.returncode)
        inputs.require(process.returncode == 0 and observed["schema"] == c.SCHEMA
                       and observed["status"] == "PASS" and observed["full_worker_accepted"] is True
                       and observed["comparison"]["current_v64_metadata_intervals_verified"] is True
                       and observed["actual_reference"]["head"] == expected_head
                       and observed["all_actual_source_domains_unchanged"] is True
                       and observed["current_graph_donor_tool_package_intervals_verified"] is True
                       and observed["hia_donor_commit"] == c.DONOR,
                       "The genuine current V48/V64 Worker source-pair gate did not pass")
        phases = {}
        for role, wanted in (("reference", (390, 5, 5)), ("candidate", (458, 5, 5))):
            phase, counts = observed["actual_worker_phases"][role], {}
            for name, count in zip(("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio"), wanted):
                suite = phase["suites"][name]
                execution = suite["execution"]
                inputs.require(len(suite["roster"]) == count and suite["filtered"] is False
                               and execution["passed"] == count and execution["failed"] == 0
                               and execution["complete_roster_executed"] is True
                               and execution["status"] == "PASS" and execution["exit_code"] == 0
                               and execution["timed_out"] is False
                               and suite["timeout_seconds"] == c.DEADLINES[name],
                               "Actual complete execution or original deadline differs")
                counts[name] = {"roster": len(suite["roster"]), "passed": execution["passed"], "failed": execution["failed"]}
            inputs.require(phase["status"] == phase["fmt"]["status"] == phase["strict_clippy"]["status"] == "PASS"
                           and phase["current_v64_metadata"]["current_producer_graph"]["schema"] == c.GRAPH_SCHEMA
                           and phase["current_v64_metadata"]["schema"] == c.cargo_graph.SCHEMA
                           and phase["current_v64_metadata"]["through_end_verified"] is True
                           and phase["current_v64_metadata"]["role"] == role
                           and phase["current_v64_metadata"]["candidate_metadata_relabelled_as_default"] is False,
                           "Actual formatting, strict Clippy or V48/V64 metadata gate failed")
            phases[role] = {"counts": counts, "fmt": phase["fmt"], "strict_clippy": phase["strict_clippy"],
                            "actual_context": phase["actual_context"],
                            "current_v64_metadata": phase["current_v64_metadata"]}
        load_inputs(input_receipt, expected_head)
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
