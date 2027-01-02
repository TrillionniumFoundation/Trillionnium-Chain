"""Public independent sparse-v2 reader; finite budget refusal is never acceptance."""
from common_dyadic_heat_v1.heat_independent_budget import (OracleBudget, OracleRefusal,
                                                         require_budget)
from .sparse_reader_inputs import parse_inputs
from .sparse_reader_rebuild import rebuild_sources
from .sparse_reader_candidate import read_candidate
from .sparse_reader_source import verify_gaussian_rows
from .sparse_reader_acceptance import verify_saved_risk


def verify_sparse_field_bytes(task_bytes, dataset_bytes, vocabulary_bytes,
                              candidate_bytes, *, budget=None):
    codec = OracleBudget(65536, 2000000)
    vocabulary_codec = OracleBudget(65536, 20000000)
    numeric = None
    before_numeric = None
    phase = "caller_budget"
    try:
        if budget is not None:
            numeric = require_budget(budget)
            before_numeric = numeric.record()
        phase = "original_bytes"
        parsed = parse_inputs(task_bytes, dataset_bytes, vocabulary_bytes,
                              codec, vocabulary_codec)
        task = parsed["task"]
        codec.require(type(candidate_bytes) is bytes and
                      len(candidate_bytes) <= task["limits"]["document_bytes"],
                      "reader_document_bytes", "candidate", "actual bytes within task cap")
        if numeric is None:
            numeric = OracleBudget(task["limits"]["temporary_bits"],
                                   task["limits"]["work_units"])
            before_numeric = numeric.record()
        numeric.require(numeric.temporary_bits <= task["limits"]["temporary_bits"]
                        and numeric.work_limit <= task["limits"]["work_units"],
                        "reader_budget_binding", "budget", "no wider than declared task")
        numeric.reserve_evidence(16384)
        phase = "independent_original_targets_and_plan"
        rebuilt = rebuild_sources(parsed, numeric)
        phase = "actual_saved_candidate"
        saved = read_candidate(candidate_bytes, parsed, rebuilt, codec, numeric)
        phase = "independent_gaussian_source"
        source = verify_gaussian_rows(parsed, rebuilt, saved, numeric)
        phase = "independent_saved_risk"
        risk = verify_saved_risk(parsed, rebuilt, saved, source, numeric)
        return {"schema": "hepta.direct-probability-field.sparse-reader-report.v2",
                "status": "accepted" if risk["accepted"] else "inconclusive",
                "task_sha256": task["sha256"],
                "dataset_sha256": parsed["dataset_sha256"],
                "candidate_sha256": saved["candidate_sha256"],
                "encoder_sha256": task["wire"]["encoder_sha256"],
                "vocabulary_manifest_sha256": parsed["vocabulary"]["sha256"],
                "source": source, "risk": risk, "vocabulary": parsed["vocabulary"],
                "rebuilt": {"group_count": len(rebuilt["states"]),
                            "active_label_ids": rebuilt["labels"],
                            "inactive_count": rebuilt["inactive_count"],
                            "raw_to_group": rebuilt["raw_to_group"],
                            "group_weights": rebuilt["weights"],
                            "original_counts": rebuilt["counts"],
                            "p_star": rebuilt["p_star"], "Qt": rebuilt["Qt"],
                            "Cq": rebuilt["Cq"], "beta": rebuilt["beta"],
                            "QB": rebuilt["QB"], "Qg": rebuilt["Qg"],
                            "scale": rebuilt["scale"],
                            "separation_squared": rebuilt["separation_squared"],
                            "inactive_target_numerator": rebuilt["inactive_target_numerator"],
                            "margin": rebuilt["margin"],
                            "e_suff_is_plan_only": rebuilt["e_suff"],
                            "planned_risk_upper": rebuilt["planned_risk_upper"],
                            "neumann_contraction_observed": saved["neumann_contraction_observed"]},
                "accounting": {"numeric_before": before_numeric, "numeric": numeric.record(),
                               "codec": codec.record(), "vocabulary_codec": vocabulary_codec.record()},
                "reader_is_independent_of_producer_solver": True,
                "shared_primitives": ("OracleBudget", "Fraction", "rational_log", "rational_exp"),
                "candidate_generation_history_verified": False,
                "actual_input_and_candidate_bytes_checked": True,
                "disk_readback_performed_by_this_reader": False,
                "encoder_semantics_authenticated": False,
                "tokenizer_behavior_authenticated": False,
                "dataset_external_truth_authenticated": False,
                "native_execution": False, "economic_credit_authorized": False}
    except OracleRefusal as exc:
        exc.reader_phase = phase
        exc.scope_accounting = {
            "numeric_before": before_numeric,
            "numeric": None if numeric is None else numeric.record(),
            "codec": codec.record(), "vocabulary_codec": vocabulary_codec.record()}
        raise
