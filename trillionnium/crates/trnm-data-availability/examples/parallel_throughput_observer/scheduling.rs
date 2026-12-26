//! Bounded scheduling observations shared by all explicit R8 comparison arms.
use super::*;

pub(super) fn name(schedule: CellBep52StorageServiceScheduleV1) -> &'static str {
    match schedule {
        CellBep52StorageServiceScheduleV1::PerPeerBurst(_) => "per_peer_burst",
        CellBep52StorageServiceScheduleV1::RoundRobin(_) => "round_robin",
    }
}

pub(super) fn service(report: &CellBep52StorageServiceReportV1) -> Value {
    json!({
        "schema":"trnm-bep52-ready-quantum-service-v1",
        "unit":"existing nonblocking ActivePeer::step calls, not frames",
        "maximum_steps_per_peer_round":report.maximum_steps_per_peer_round,
        "step_calls":report.step_calls,
        "peer_service_rounds":report.peer_service_rounds,
        "largest_peer_service_calls":report.largest_peer_service_calls,
        "complete":report.complete(),
        "includes_setup_or_control_window":false,
        "wait_to_fill_batch":false
    })
}

fn latency(value: &CellBep52StorageReadyLatencyV1) -> Value {
    json!({
        "samples":value.samples,
        "total_ns":value.total_ns,
        "maximum_ns":value.maximum_ns,
        "bucket_counts":value.buckets,
        "complete":value.complete()
    })
}

pub(super) fn observation(report: &CellBep52StorageScheduleReportV1) -> Value {
    json!({
        "schema":"trnm-bep52-ready-scheduling-service-v1",
        "schedule":name(report.schedule),
        "outer_rounds":report.outer_rounds,
        "rounds_without_network_progress":report.rounds_without_network_progress,
        "round_robin_sweeps":report.round_robin_sweeps,
        "round_robin_sweeps_without_network_progress":report.round_robin_sweeps_without_network_progress,
        "largest_round_step_calls":report.largest_round_step_calls,
        "largest_round_step_calls_without_network_progress":report.largest_round_step_calls_without_network_progress,
        "ready_to_store_start":latency(&report.ready_to_store_start),
        "ready_to_store_return":latency(&report.ready_to_store_return),
        "latency_bucket_upper_bounds_ns":CELL_BEP52_READY_LATENCY_BOUNDS_NS_V1,
        "last_bucket_above_all_bounds":true,
        "exact_percentiles_measured":false,
        "exclusive_commit_or_fsync_measured":false,
        "complete":report.complete()
    })
}

pub(super) fn preregistration(schedule: CellBep52StorageServiceScheduleV1) -> Value {
    json!({
        "schema":"trnm-bep52-ready-scheduling-selection-v1",
        "schedule":name(schedule),
        "maximum_steps_per_peer_round":schedule.quantum().maximum(),
        "maximum_round_step_calls":8 * schedule.quantum().maximum(),
        "same_ready_latency_observation_for_both_schedules":true,
        "legacy_apis_changed":false,
        "wait_to_fill_batch":false,
        "same_round_second_chunk_assignment":false,
        "additional_payload_copy":false,
        "absolute_deadlines_and_shared_owner_unchanged":true,
        "original_store_full_checkpoint_validation_unchanged":true,
        "counter_overflow":"null and incomplete; never valid zero",
        "ready_latency":"binding-verified ready to original store call start and successful return",
        "tail_scope":"fixed histogram intervals and exact maximum; no exact p95/p99 claim",
        "exclusive_commit_or_fsync_measured":false,
        "scheduler_source_sha256":hex::encode(Sha256::digest(include_bytes!("../../src/cell/bep52_storage/peer/parallel/round_robin.rs")))
    })
}
