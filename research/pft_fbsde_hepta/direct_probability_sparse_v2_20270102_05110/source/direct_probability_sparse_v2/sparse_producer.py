"""Original bytes to a finite direct field; no disk writes or automatic execution."""
import hashlib

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget
from .sparse_types import (
    CANDIDATE_SCHEMA, FAMILY, PROFILE, GROUP_ORDER, REPRESENTATION,
    CODEC_BITS, CODEC_WORK, VOCAB_CODEC_WORK,
)
from .sparse_contract import decode_inputs
from .sparse_codec import integer_wire, rational_wire, encode_canonical
from .sparse_targets import build_targets
from .sparse_plan import admit_basic, admit_matrix_plan
from .sparse_gate import build_gate_matrix
from .sparse_neumann import build_readout


def candidate_object(request, targets, matrix_plan, gates, readout, codec_budget):
    b, source = codec_budget, request.task_wire
    integer_matrix = lambda rows: [[integer_wire(value, b) for value in row] for row in rows]
    return {
        "schema": CANDIDATE_SCHEMA, "family": FAMILY, "numeric_profile": PROFILE,
        "task_sha256": request.task_sha256, "dataset_sha256": request.dataset_sha256,
        "encoder_sha256": request.encoder_sha256,
        "vocabulary_manifest_sha256": request.vocabulary_manifest_sha256,
        "state_dim": request.state_dim, "vocabulary_size": request.vocabulary_size,
        "delta": source["delta"], "epsilon": source["epsilon"],
        "physics": source["physics"], "solver_plan": source["solver_plan"],
        "group_order": GROUP_ORDER,
        "states": [[rational_wire(value, b) for value in row] for row in targets["states"]],
        "group_weights": [integer_wire(value, b) for value in targets["group_weights"]],
        "raw_to_group": list(targets["raw_to_group"]),
        "scale": rational_wire(matrix_plan["scale"], b),
        "separation_squared": (None if matrix_plan["separation_squared"] is None else
                               rational_wire(matrix_plan["separation_squared"], b)),
        "target_denominator": integer_wire(targets["target_denominator"], b),
        "active_label_ids": list(targets["active_label_ids"]),
        "inactive_count": targets["inactive_count"],
        "active_target_numerators": integer_matrix(targets["active_target_numerators"]),
        "inactive_target_numerator": (None if targets["inactive_target_numerator"] is None else
                                      integer_wire(targets["inactive_target_numerator"], b)),
        "gate_numerators": integer_matrix(gates["numerators"]),
        "readout_denominator": integer_wire(readout["denominator"], b),
        "inactive_readout_numerator": integer_wire(readout["inactive_readout_numerator"], b),
        "active_readout_numerators": integer_matrix(readout["numerators"]),
        "representation": REPRESENTATION,
    }


def produce_sparse_field_bytes(task_bytes, dataset_bytes, vocabulary_bytes):
    """Finite plan only; original errors retain partial work and all three real budgets."""
    codec = OracleBudget(CODEC_BITS, CODEC_WORK)
    vocabulary_codec = OracleBudget(CODEC_BITS, VOCAB_CODEC_WORK)
    numeric, request, candidate_bytes = None, None, None
    phase, completed, stage_accounts = "decode_originals", [], []
    partial = {}
    try:
        request, vocabulary_report = decode_inputs(task_bytes, dataset_bytes, vocabulary_bytes,
                                                   codec, vocabulary_codec)
        completed.append("decode_originals")
        numeric = OracleBudget(request.limits.temporary_bits, request.limits.work_units)
        phase = "basic_plan"
        basic = admit_basic(request, numeric)
        completed.append(phase); stage_accounts.append({"stage": phase, "numeric": numeric.record()})
        phase = "exact_collision_and_sorted_kkt"
        targets = build_targets(request, numeric)
        partial["targets"] = targets
        completed.append(phase); stage_accounts.append({"stage": phase, "numeric": numeric.record()})
        phase = "matrix_plan"
        matrix_plan = admit_matrix_plan(request, targets, basic, numeric)
        partial["matrix_plan"] = matrix_plan
        completed.append(phase); stage_accounts.append({"stage": phase, "numeric": numeric.record()})
        phase = "gaussian_midpoint_gate"
        gates = build_gate_matrix(request, matrix_plan, numeric)
        partial["gates"] = gates
        completed.append(phase); stage_accounts.append({"stage": phase, "numeric": numeric.record()})
        phase = "fixed_neumann_and_readout_save"
        readout = build_readout(request, targets, basic, matrix_plan, gates, numeric)
        partial["readout"] = readout
        completed.append(phase); stage_accounts.append({"stage": phase, "numeric": numeric.record()})
        phase = "candidate_serialization"
        obj = candidate_object(request, targets, matrix_plan, gates, readout, codec)
        candidate_bytes = encode_canonical(obj, request.limits.document_bytes, codec)
        codec.start("sha256_candidate_bytes", 256)
        candidate_sha = codec.finish("sha256_candidate_bytes", hashlib.sha256(candidate_bytes).hexdigest())
        completed.append(phase)
    except Exception as error:
        error.producer_progress = {
            "phase": phase, "completed_stages": tuple(completed),
            "codec_accounting": codec.record(),
            "vocabulary_codec_accounting": vocabulary_codec.record(),
            "numeric_accounting": None if numeric is None else numeric.record(),
            "completed_numeric_stage_snapshots": tuple(stage_accounts),
            "candidate_bytes_if_completed": candidate_bytes,
            "completed_objects": partial,
            "original_exception_preserved": True,
            "scientific_retry_performed": False,
        }
        raise
    return {
        "schema": "hepta.direct-probability-field.sparse-producer-result.v2",
        "status": "candidate_produced_requires_independent_reader",
        "original_task_bytes": task_bytes, "original_dataset_bytes": dataset_bytes,
        "original_vocabulary_bytes": vocabulary_bytes, "vocabulary_report": vocabulary_report,
        "task_sha256": request.task_sha256, "dataset_sha256": request.dataset_sha256,
        "vocabulary_manifest_sha256": request.vocabulary_manifest_sha256,
        "candidate_bytes": candidate_bytes, "candidate_sha256": candidate_sha,
        "fixed_solver_plan": request.task_wire["solver_plan"],
        "completed_stages": tuple(completed),
        "codec_accounting": codec.record(), "numeric_accounting": numeric.record(),
        "vocabulary_codec_accounting": vocabulary_codec.record(),
        "numeric_stage_snapshots": tuple(stage_accounts),
        "stage_snapshots_are_cumulative_not_additive": True,
        "targets": targets,
        "matrix_plan": {key: value for key, value in matrix_plan.items() if key != "distances"},
        "gate_report": {key: value for key, value in gates.items() if key != "numerators"},
        "readout_report": {key: value for key, value in readout.items() if key != "numerators"},
        "original_label_risk_sufficient_upper": basic["original_risk_sufficient_upper"],
        "original_label_risk_actually_evaluated": False,
        "strict_log_terms_for_independent_reader": request.plan.log_terms,
        "full_vocabulary_target_allocated": False,
        "vocabulary_scaled_grid_is_not_generally_binary64_exact": True,
        "smoothed_target_quadratic_kl_used": False,
        "heat_representation": REPRESENTATION,
        "heat_centers_and_log_masses_are_canonical_derived_not_separate_saved_bytes": True,
        "matrix_inverse_used": False, "gradient_steps": 0, "floating_exp_used": False,
        "independent_reader_performed": False, "disk_write_performed": False,
        "encoder_execution_authenticated": False, "external_data_authenticated": False,
        "model_quality_experiment": False, "native_execution": False,
        "service_consumption_observed": False, "payment_observed": False, "economic_credit": 0,
    }
