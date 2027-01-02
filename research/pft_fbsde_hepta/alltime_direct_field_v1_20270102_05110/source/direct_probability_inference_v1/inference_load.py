"""Load once from actual originals; repeat strict decoding is explicitly charged."""
import time

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget
from direct_probability_reader_v1.reader_contract import (
    decode_task_bytes, decode_dataset_bytes, decode_candidate_bytes,
)
from direct_probability_reader_v1.reader_verify import verify_field_bytes
from .inference_types import PreparedField, _CONTEXT_SEAL, CODEC_BITS, CODEC_WORK


def clock_pair():
    return time.perf_counter_ns(), time.process_time_ns()


def clock_report(start):
    wall, cpu = clock_pair()
    return {"wall_ns": wall - start[0], "process_cpu_ns": cpu - start[1],
            "scope": "API_entry_through_report_assembly_before_return",
            "cold_import_included": False, "outer_capture_or_disk_io_included": False,
            "provider_total_included": False}


def prepare_field_bytes(task_bytes, dataset_bytes, candidate_bytes, *, budget=None):
    """Return (immutable context or None, separate load report); no training call."""
    start = clock_pair()
    result, extraction = None, None
    try:
        result = verify_field_bytes(task_bytes, dataset_bytes, candidate_bytes, budget=budget)
        context = None
        if result["accepted"]:
            extraction = OracleBudget(CODEC_BITS, CODEC_WORK)
            task = decode_task_bytes(task_bytes, extraction)
            data = decode_dataset_bytes(dataset_bytes, task, extraction)
            saved = decode_candidate_bytes(candidate_bytes, task, data, extraction)
            for name, actual in (("task_sha256", task["sha256"]),
                                 ("dataset_sha256", data["sha256"]),
                                 ("candidate_sha256", saved["sha256"])):
                extraction.require(actual == result[name], "inference_load_identity",
                                   name, "same immutable original bytes as the accepted reader")
            physical = tuple(saved["physics"][name] for name in ("ell", "sigma", "T", "nu"))
            context = PreparedField(
                task_bytes, dataset_bytes, candidate_bytes, task["sha256"], data["sha256"],
                saved["sha256"], task["encoder_sha256"], task["dimension"], task["vocabulary"],
                task["delta"], saved["states"], saved["scale"], saved["readout_numerators"],
                saved["plan"]["readout_bits"], physical, _CONTEXT_SEAL)
        report = {
            "schema": "hepta.direct-probability-field.load-report.v1",
            "status": result["status"], "prepared": context is not None,
            "task_sha256": result["task_sha256"], "dataset_sha256": result["dataset_sha256"],
            "candidate_sha256": result["candidate_sha256"],
            "encoder_sha256": result["encoder_sha256"],
            "reader_risk": result["risk"], "reader_scope": result["scope"],
            "reader_codec_accounting": result["codec_accounting"],
            "reader_numeric_before": result["numeric_before"],
            "reader_numeric_after": result["numeric_after"],
            "reader_new_numeric_admitted_operations": result["new_numeric_admitted_operations"],
            "context_extraction_codec_accounting": None if extraction is None else extraction.record(),
            "additional_scientific_recomputation_for_extraction": False,
            "original_byte_sizes": {"task": len(task_bytes), "dataset": len(dataset_bytes),
                                    "candidate": len(candidate_bytes)},
            "all_context_payloads_deeply_immutable": context is not None,
            "context_is_trusted_process_object_not_authorization": True,
            "load_cost_reported_separately_from_queries": True,
            "stored_bytes_authenticated": False, "disk_readback_performed": False,
            "encoder_execution_authenticated": False, "external_data_authenticated": False,
            "native_execution": False, "economic_credit_authorized": False,
        }
        report["timing"] = clock_report(start)
        return context, report
    except BaseException as error:
        try:
            error.inference_load_timing = clock_report(start)
            error.inference_extraction_accounting_at_raise = (
                None if extraction is None else extraction.record())
            error.inference_reader_completed_before_raise = result is not None
            error.inference_reader_accepted_before_raise = (
                None if result is None else result["accepted"])
            error.inference_reader_codec_accounting = (
                None if result is None else result["codec_accounting"])
            error.inference_reader_numeric_accounting = (
                None if result is None else result["numeric_after"])
        except Exception:
            pass
        raise
