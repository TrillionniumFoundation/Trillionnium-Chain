"""Compose existing owned-cost and complete paired-row readers without authority.

The original v3 execution/cost reader and the independent semantic replay keep
their own formats. This new read-only namespace requires both and checks the
retained input/output inventories before and after; it neither dispatches a job
nor awards useful work. The job directory must already be quiescent.
"""
import argparse
import json
import os
from pathlib import Path

import dev_circuit_evaluation as circuit
import dev_funded_owned_evaluation as funded
from dev_paired_performance_readback import paired_performance


SCHEMA = "trnm-owned-circuit-usefulness-readback-v1"
CONTROL_FILES = (
    "ADMISSION.json", "RESERVATION.json", "COST.json", "DELIVERY.json",
    "PAIRED_INPUT.json", "FROZEN.json", "SOURCE.json",
    funded.INTENT_FILE, funded.ATTEMPT_FILE,
)


def _retained_cut(job):
    return dict(
        controls={name: circuit.sha(funded.read_bytes(job / name))
                  for name in CONTROL_FILES},
        evaluation=circuit.owned_evaluation_files(job / "evaluation"),
        measurement=circuit.owned_evaluation_files(job / funded.DIRECTORY),
        measurement_evaluator=circuit.owned_evaluation_files(job / funded.SOURCES),
        evaluator=circuit.source_files(job / "runtime" / "cell_experiments"),
    )


def review_owned_circuit_usefulness(job):
    """Require real existing readers; a failed component produces no report.

    Matching retained inventories and replayed answers do not authenticate prospective
    users, reveal omitted attempts, measure GPU/training costs, or prove a net
    gain. Inventory checks are not a filesystem transaction and cannot rule out
    a concurrent writer changing bytes and restoring them between reads. The
    original native payment and adoption owners remain separate.
    """
    job = Path(job).resolve(strict=True)
    before = _retained_cut(job)
    owned = circuit.verify_owned_circuit_v3(job)
    admission = funded.read_json(job / "ADMISSION.json")
    request = funded.read_json(job / "PAIRED_INPUT.json")
    result = funded.read_json(job / "evaluation" / "RESULT.json")
    cost = funded.read_json(job / "COST.json")
    paired = paired_performance(job, admission, request, result)
    circuit.require(_retained_cut(job) == before,
                    "owned paired inputs changed during composed readback")
    return dict(
        schema=SCHEMA, status="CONSISTENT_OWNED_COST_AND_PAIRED_ROWS",
        retained_cut_sha256=circuit.digest(before),
        admission_sha256=before["controls"]["ADMISSION.json"],
        request_sha256=admission["pins"]["request"],
        owned_process_readback=owned, paired_row_readback=paired,
        measured_evaluation_cpu_ns=cost["cpu_ns"],
        measured_evaluation_wall_ns=cost["wall_ns"],
        complete_paired_rows_replayed=True,
        atomic_read_snapshot_verified=False,
        prospective_sampling_authenticated=False,
        independent_users_verified=False,
        complete_training_and_evaluation_cost_verified=False,
        net_usefulness_established=False,
        useful_work_authorized=False, improvement_reward_authorized=False,
        consensus_credit_authorized=False, adoption_authorized=False,
        settlement_authorized=False, production_activation=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--private-output", type=Path)
    args = parser.parse_args(argv)
    result = review_owned_circuit_usefulness(args.job)
    if args.private_output is not None:
        fd = os.open(args.private_output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(circuit.canonical(result) + b"\n")
    print(json.dumps({"schema": SCHEMA, "status": result["status"]}, sort_keys=True))


if __name__ == "__main__":
    main()
