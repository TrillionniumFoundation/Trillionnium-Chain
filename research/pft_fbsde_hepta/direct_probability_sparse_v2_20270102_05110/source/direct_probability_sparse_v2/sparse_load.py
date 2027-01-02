"""Independent acceptance followed by separately charged immutable extraction."""
import time
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget
from direct_probability_sparse_reader_v2.sparse_independent_reader import verify_sparse_field_bytes
from .sparse_types import (CANDIDATE_KEYS, CANDIDATE_SCHEMA, FAMILY, PROFILE, REPRESENTATION,
    MAX_ARTIFACT_BITS, MAX_STATES, MAX_ACTIVE, CODEC_BITS, CODEC_WORK, VOCAB_CODEC_WORK)
from .sparse_codec import keys, small, rat, decimal, load_object
from .sparse_contract import decode_inputs
from .sparse_query_types import PreparedSparseField, _CONTEXT_SEAL


def clock_pair():
    return time.perf_counter_ns(), time.process_time_ns()


def clock_report(start):
    wall, cpu = clock_pair()
    return {"wall_ns": wall - start[0], "process_cpu_ns": cpu - start[1],
            "scope": "API_entry_through_report_assembly_before_return",
            "cold_import_included": False, "outer_capture_or_disk_io_included": False,
            "provider_total_included": False}


def _extract(request, candidate_bytes, budget):
    b = budget
    obj, digest = load_object(candidate_bytes, request.limits.document_bytes, b, "candidate")
    keys(obj, CANDIDATE_KEYS, b, "candidate")
    b.require(obj["schema"] == CANDIDATE_SCHEMA and obj["family"] == FAMILY and
              obj["numeric_profile"] == PROFILE and obj["representation"] == REPRESENTATION,
              "sparse_load_family", "candidate", "same accepted representation")
    for key in ("task_sha256", "dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256"):
        b.require(obj[key] == getattr(request, key), "sparse_load_binding", key, "same originals")
    labels = obj["active_label_ids"]
    b.require(type(labels) is list and 1 <= len(labels) <= MAX_ACTIVE,
              "sparse_load_support", "active", "bounded active support")
    active = tuple(small(v, 0, request.vocabulary_size - 1, b, "active_id") for v in labels)
    b.require(all(b.compare(a, c) < 0 for a, c in zip(active, active[1:])),
              "sparse_load_order", "active", "full ID order")
    inactive = small(obj["inactive_count"], 0, request.vocabulary_size - 1, b, "inactive_count")
    b.require(len(active) + inactive == request.vocabulary_size,
              "sparse_load_vocabulary_mass", "support", "complete class coverage")
    raw_states = obj["states"]
    b.require(type(raw_states) is list and 1 <= len(raw_states) <= MAX_STATES,
              "sparse_load_states", "states", "bounded positive states")
    states = []
    for row in raw_states:
        b.require(type(row) is list and len(row) == request.state_dim,
                  "sparse_load_dimension", "states", "complete rational vector")
        states.append(tuple(rat(v, MAX_ARTIFACT_BITS, b, "state") for v in row))
    qb = decimal(obj["readout_denominator"], MAX_ARTIFACT_BITS, b, "QB", True)
    z0 = decimal(obj["inactive_readout_numerator"], MAX_ARTIFACT_BITS, b, "z0", True)
    b.require(qb > 0, "sparse_load_grid", "QB", "positive")
    z = obj["active_readout_numerators"]
    b.require(type(z) is list and len(z) == len(states),
              "sparse_load_readout", "Z", "one readout row per state")
    saved = []
    for row in z:
        b.require(type(row) is list and len(row) == len(active),
                  "sparse_load_readout", "Z", "complete active columns")
        converted = tuple(decimal(v, MAX_ARTIFACT_BITS, b, "Z", True) for v in row)
        b.require(b.add(b.total(converted), b.mul(inactive, z0)) == qb,
                  "sparse_load_full_mass", "Z", "full vocabulary simplex")
        saved.append(converted)
    beta = b.ratio(z0, qb)
    b.require(b.compare(b.mul(request.vocabulary_size, z0), qb) < 0,
              "sparse_load_inactive_argmax", "beta", "constant classes cannot attain maximum")
    scale = rat(obj["scale"], MAX_ARTIFACT_BITS, b, "a")
    b.require(scale.numerator > 0, "sparse_load_scale", "a", "positive")
    return PreparedSparseField(
        request.task_bytes, request.dataset_bytes, candidate_bytes, request.task_sha256,
        request.dataset_sha256, digest, request.encoder_sha256, request.vocabulary_manifest_sha256,
        len(request.vocabulary_bytes), request.state_dim, request.vocabulary_size,
        request.delta, beta, active, inactive, tuple(states), scale, tuple(saved), qb, z0,
        tuple(request.physics), _CONTEXT_SEAL)


def prepare_sparse_field_bytes(task_bytes, dataset_bytes, vocabulary_bytes, candidate_bytes, *, budget=None):
    """Return context or None plus report; complete manifest reparse is charged."""
    start = clock_pair()
    result = extraction = vocabulary_extraction = None
    try:
        result = verify_sparse_field_bytes(task_bytes, dataset_bytes, vocabulary_bytes,
                                           candidate_bytes, budget=budget)
        context = None
        if result["status"] == "accepted":
            extraction = OracleBudget(CODEC_BITS, CODEC_WORK)
            vocabulary_extraction = OracleBudget(CODEC_BITS, VOCAB_CODEC_WORK)
            request, mapping = decode_inputs(task_bytes, dataset_bytes, vocabulary_bytes,
                                              extraction, vocabulary_extraction)
            context = _extract(request, candidate_bytes, extraction)
            for name in ("task_sha256", "dataset_sha256", "candidate_sha256",
                         "encoder_sha256", "vocabulary_manifest_sha256"):
                extraction.require(getattr(context, name) == result[name],
                                   "sparse_load_reader_identity", name, "same accepted bytes")
        report = {"schema": "hepta.direct-probability-field.sparse-load-report.v2",
                  "status": result["status"], "prepared": context is not None,
                  "reader_report": result,
                  "extraction_codec_accounting": None if extraction is None else extraction.record(),
                  "vocabulary_extraction_accounting": (None if vocabulary_extraction is None else
                                                       vocabulary_extraction.record()),
                  "manifest_reparsed_for_extraction": context is not None,
                  "additional_scientific_recomputation_for_extraction": False,
                  "context_payloads_deeply_immutable": context is not None,
                  "full_manifest_not_retained_in_query_context": True,
                  "query_returns_full_token_ids_not_tokenizer_execution": True,
                  "load_cost_separate_from_queries": True, "disk_readback_performed": False,
                  "native_execution": False, "economic_credit_authorized": False}
        report["timing"] = clock_report(start)
        return context, report
    except BaseException as error:
        try:
            error.sparse_load_progress = {
                "reader_completed": result is not None,
                "reader_status": None if result is None else result["status"],
                "reader_report": result,
                "extraction_codec_accounting": None if extraction is None else extraction.record(),
                "vocabulary_extraction_accounting": (None if vocabulary_extraction is None else
                                                       vocabulary_extraction.record()),
                "timing": clock_report(start), "original_exception_preserved": True}
        except Exception:
            pass
        raise
