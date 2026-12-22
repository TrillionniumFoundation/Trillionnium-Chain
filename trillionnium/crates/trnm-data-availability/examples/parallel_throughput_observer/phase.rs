//! Fixed-size proxy lateness counters and read-only resource bookends.
//! No per-segment logging, sampling worker, budget change or wait subtraction.
use super::ProxyReport;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{error::Error, io, time::Instant};
use trnm_data_availability::normal_phase_observer::{
    Collector, BATCH_PUBLICATION_SUBPHASE_NAMES, PUBLICATION_SUBPHASE_NAMES,
};

#[path = "phase/resources.rs"]
mod resources;

const UPPER_NS: [u64; 8] = [
    100_000,
    500_000,
    1_000_000,
    5_000_000,
    10_000_000,
    50_000_000,
    100_000_000,
    1_000_000_000,
];

#[derive(Default)]
struct Lateness {
    count: u64,
    bytes: u64,
    sum_ns: u64,
    max_ns: u64,
    min_ns: Option<u64>,
    buckets: [u64; 9],
    overflow: bool,
}

impl Lateness {
    fn add(value: &mut u64, increment: u64, overflow: &mut bool) {
        match value.checked_add(increment) {
            Some(next) => *value = next,
            None => {
                *value = u64::MAX;
                *overflow = true;
            }
        }
    }

    fn record(&mut self, release: Instant, stamp: Instant, bytes: usize) {
        let elapsed = u64::try_from(stamp.saturating_duration_since(release).as_nanos());
        let Ok(ns) = elapsed else {
            self.overflow = true;
            return;
        };
        let index = UPPER_NS
            .iter()
            .position(|limit| ns <= *limit)
            .unwrap_or(UPPER_NS.len());
        Self::add(&mut self.count, 1, &mut self.overflow);
        Self::add(&mut self.bytes, bytes as u64, &mut self.overflow);
        Self::add(&mut self.sum_ns, ns, &mut self.overflow);
        Self::add(&mut self.buckets[index], 1, &mut self.overflow);
        self.max_ns = self.max_ns.max(ns);
        self.min_ns = Some(self.min_ns.map_or(ns, |old| old.min(ns)));
    }

    fn json(&self) -> Value {
        json!({
            "segments":self.count, "segment_bytes":self.bytes, "sum_ns":self.sum_ns,
            "min_ns":self.min_ns, "max_ns":self.max_ns,
            "inclusive_bucket_upper_ns":UPPER_NS, "bucket_counts":self.buckets,
            "last_bucket_above_largest_bound":true, "overflow":self.overflow
        })
    }
}

#[derive(Default)]
pub(super) struct DirectionStats {
    first_attempt: Lateness,
    first_success: Lateness,
    missing_timestamps: bool,
}

impl DirectionStats {
    pub(super) fn record_segment(
        &mut self,
        release: Instant,
        bytes: usize,
        attempt: Option<Instant>,
        success: Option<Instant>,
    ) {
        match (attempt, success) {
            (Some(attempt), Some(success)) => {
                self.first_attempt.record(release, attempt, bytes);
                self.first_success.record(release, success, bytes);
            }
            _ => self.missing_timestamps = true,
        }
    }

    fn complete(&self, written: u64) -> bool {
        !self.missing_timestamps
            && !self.first_attempt.overflow
            && !self.first_success.overflow
            && self.first_attempt.count == self.first_success.count
            && self.first_attempt.bytes == written
            && self.first_success.bytes == written
    }

    fn json(&self, written: u64) -> Value {
        json!({
            "complete":self.complete(written), "forwarded_bytes":written,
            "missing_timestamps":self.missing_timestamps,
            "scope":"writer timestamp relative to the segment's earliest release; no wire-departure claim",
            "first_write_attempt_lateness":self.first_attempt.json(),
            "first_successful_write_return_lateness":self.first_success.json()
        })
    }
}

pub(super) struct FetchDiagnostics {
    before: resources::Sample,
    collector: Collector,
}

impl FetchDiagnostics {
    pub(super) fn begin(publication_operation_id: Option<&str>) -> Result<Self, Box<dyn Error>> {
        let before = resources::Sample::read();
        let collector = Collector::begin_with_publication_subphases(publication_operation_id)
            .map_err(io::Error::other)?;
        Ok(Self { before, collector })
    }

    pub(super) fn finish(
        self,
        start: Instant,
        complete_ns: u128,
        expected_chunks: usize,
        received: u64,
        sent: u64,
        proxies: &[Result<ProxyReport, String>],
    ) -> Value {
        let snapshot = self.collector.finish();
        let after = resources::Sample::read();
        let counters = snapshot.json();
        let expected_calls = json!({
            "receiver_startup_inventory":1,
            "receiver_chunk_validation":expected_chunks,
            "receiver_chunk_publish":expected_chunks,
            "receiver_complete_readback":1
        });
        let fresh_counts_agree = counters["peak_open_spans"] == 1
            && [
                "receiver_startup_inventory",
                "receiver_chunk_validation",
                "receiver_chunk_publish",
                "receiver_complete_readback",
            ]
            .iter()
            .all(|name| counters["phases"][*name]["calls"] == expected_calls[*name]);
        let subphases = &counters["publication_subphases"];
        let subphase_counts_agree = subphases["complete"] == true
            && subphases["complete_parents"] == expected_chunks
            && PUBLICATION_SUBPHASE_NAMES
                .iter()
                .all(|name| subphases["parts"][*name]["calls"] == expected_chunks);
        let wire_agrees = counters["phases"]["socket_read_call"]["bytes"] == received
            && counters["phases"]["socket_write_call"]["bytes"] == sent;
        let resources = match u64::try_from(complete_ns) {
            Ok(ns) => resources::pair(self.before, after, start, ns),
            Err(_) => {
                json!({"declared_cpu_and_process_io_complete":false,"error":"transfer duration does not fit diagnostic counter"})
            }
        };
        let mut proxies_complete = true;
        let proxy_rows: Vec<_> = proxies
            .iter()
            .enumerate()
            .map(|(peer, result)| match result {
                Ok(report) => {
                    let complete = report.phase[0].complete(report.bytes[0])
                        && report.phase[1].complete(report.bytes[1]);
                    proxies_complete &= complete;
                    json!({"logical_source_peer":peer,"complete":complete,
                        "client_to_source":report.phase[0].json(report.bytes[0]),
                        "source_to_client":report.phase[1].json(report.bytes[1])})
                }
                Err(error) => {
                    proxies_complete = false;
                    json!({"logical_source_peer":peer,"complete":false,
                        "error":error,"partial_proxy_counters_available":false})
                }
            })
            .collect();
        let complete = snapshot.complete()
            && fresh_counts_agree
            && subphase_counts_agree
            && wire_agrees
            && proxies_complete
            && resources["declared_cpu_and_process_io_complete"] == true;
        json!({
            "schema":"trnm-normal-fetch-phases-v1",
            "complete_declared_scope":complete,
            "declared_io_scope":"native-process /proc/self/io; cgroup io.stat is optional and reported unavailable when absent",
            "wire_byte_counters_match":wire_agrees,
            "fresh_phase_counts_match":fresh_counts_agree,
            "publication_subphase_counts_match":subphase_counts_agree,
            "expected_fresh_phase_calls":expected_calls,"expected_peak_open_spans":1,
            "client":counters,"proxies":proxy_rows,"resources":resources,
            "source_owner_limits_changed":false,
            "measurement_overhead_subtracted":false,
            "phase_values_are_not_a_causal_explanation_of_prior_runs":true
        })
    }
}

pub(super) fn preregistration(publication_trace: bool) -> Value {
    let mut value = json!({
        "schema":"trnm-normal-fetch-phases-v1", "explicit_feature_and_flag":true,
        "source_sha256":{
            "collector":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer.rs"))),
            "phase":hex::encode(Sha256::digest(include_bytes!("phase.rs"))),
            "resources":hex::encode(Sha256::digest(include_bytes!("phase/resources.rs"))),
            "publication_subphases":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer/publication_subphases.rs")))
        },
        "client_counter_storage":"fixed eight counters on the consumer thread",
        "proxy_counter_storage":"two fixed nine-bucket histograms per direction",
        "proxy_histogram_inclusive_upper_ns":UPPER_NS,
        "proxy_histogram_unit":"segments, which may differ from protocol frames",
        "no_periodic_resource_sampler":true, "resource_file_read_bound_bytes":65536,
        "resource_samples_bracket_transfer":true,
        "resource_reads_are_outside_original_transfer_timer":true,
        "optional_cgroup_io_absence_is_not_zero":true,
        "source_work_owner_and_deadline_unchanged":true,
        "source_guard_overhead_remains_charged":true,
        "no_causal_or_direct_uninstrumented_goodput_equivalence":true,
        "publication_subphases":{
            "schema":"trnm-normal-publication-subphases-v1",
            "activation":"existing explicit --normal-phase-v1 observer collection; legacy Collector entry points unchanged",
            "parts":PUBLICATION_SUBPHASE_NAMES,"counters":9,
            "exact_expected_calls_per_part":"one per manifest chunk in a successful fresh observation",
            "only_inside_current_thread_publication_parent":true,
            "same_collector_generation":true,"maximum_open_inner_spans":1,
            "parent_wall_and_thread_cpu_bounds_checked_separately":true,
            "outer_and_inner_banks_must_not_be_added":true,
            "residual":"deadline arithmetic/checks, busy-timeout setter, permit destruction and observation bookkeeping inside the parent",
            "clock_failure_is_not_valid_zero":true,
            "original_operation_evaluated_once":true,
            "validation_durability_transaction_order_and_budgets_unchanged":true,
            "hot_path_allocation_or_log_io":false,
            "exclusive_fsync_latency_measured":false
        }
    });
    if publication_trace {
        value["publication_trace"] = json!({
            "schema":"trnm-normal-publication-trace-v1",
            "explicit_additional_flag":"--publication-trace-v1",
            "source_sha256":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer/publication_trace.rs"))),
            "capacity_per_collection":64,
            "operation_id_fields":["manifest_id","mode","source_budget_on","repeat"],
            "publication_id_scope":"monotonic ordinal within the process/thread/collector occurrence; an attempted call, not durable publication",
            "only_receiver_chunk_publish_is_recorded":true,
            "clock":"CLOCK_MONOTONIC",
            "clock_anchors":"bracketed CLOCK_REALTIME samples before and after collection; no clock-stability proof",
            "serialization_after_transfer":true,"per_call_log_io":false,
            "trace_capacity_or_clock_failure_rewrites_business_return_value":false,
            "trace_overhead_shares_existing_absolute_deadline":true,
            "trace_overhead_may_change_deadline_outcome":true,
            "incomplete_trace_cannot_pass_diagnostic_acceptance":true,
            "no_syscall_or_scheduling_cause_inferred":true
        });
    }
    value
}

/// The batch flag adds only a consumer-thread collector. It does not enable
/// the legacy proxy histograms, trace, or /proc resource bookends.
pub(super) struct BatchFetchDiagnostics {
    collector: Collector,
}

impl BatchFetchDiagnostics {
    pub(super) fn begin() -> Result<Self, Box<dyn Error>> {
        Ok(Self {
            collector: Collector::begin_with_batch_publication_subphases()
                .map_err(io::Error::other)?,
        })
    }

    pub(super) fn finish(
        self,
        expected_chunks: usize,
        batch_report: &Value,
        fetch_returned_ok: bool,
        received: u64,
        sent: u64,
    ) -> Value {
        let snapshot = self.collector.finish();
        let counters = snapshot.json();
        let expected_calls = json!({
            "receiver_startup_inventory":1,
            "receiver_chunk_validation":expected_chunks,
            "receiver_chunk_publish":0,
            "receiver_complete_readback":1
        });
        let fresh_counts_agree = counters["peak_open_spans"] == 1
            && [
                "receiver_startup_inventory",
                "receiver_chunk_validation",
                "receiver_chunk_publish",
                "receiver_complete_readback",
            ]
            .iter()
            .all(|name| counters["phases"][*name]["calls"] == expected_calls[*name]);
        let bank = &counters["batch_publication_subphases"];
        let all_parents_returned_ok = bank["returned_err"] == 0
            && bank["abandoned"] == 0
            && bank["returned_ok"] == bank["parents_started"];
        let counts_agree = batch_report["successful_batches"]
            .as_u64()
            .zip(batch_report["published_chunks"].as_u64())
            .is_some_and(|(batches, chunks)| {
                chunks == expected_chunks as u64
                    && batches > 0
                    && batches <= chunks
                    && bank["measurement_complete"] == true
                    && bank["parents_started"] == batches
                    && bank["parents_finished"] == batches
                    && bank["returned_ok"] == batches
                    && bank["members_started"] == chunks
                    && bank["members_returned_ok"] == chunks
                    && bank["largest_batch_members"] == batch_report["largest_batch"]
                    && BATCH_PUBLICATION_SUBPHASE_NAMES
                        .iter()
                        .all(|name| bank["parts"][*name]["calls"] == batches)
            });
        let wire_agrees = counters["phases"]["socket_read_call"]["bytes"] == received
            && counters["phases"]["socket_write_call"]["bytes"] == sent;
        json!({
            "schema":"trnm-normal-batch-fetch-phases-v1",
            "complete_declared_scope":fetch_returned_ok && snapshot.complete()
                && fresh_counts_agree && all_parents_returned_ok && counts_agree && wire_agrees,
            "fetch_returned_ok":fetch_returned_ok,
            "all_batch_parents_returned_ok":all_parents_returned_ok,
            "batch_and_member_counts_match_original_report":counts_agree,
            "fresh_phase_counts_match":fresh_counts_agree,"wire_byte_counters_match":wire_agrees,
            "expected_fresh_phase_calls":expected_calls,"client":counters,
            "resources_or_proxy_lateness_added":false,"serialization_after_transfer":true,
            "source_owner_limits_changed":false,"measurement_overhead_subtracted":false,
            "phase_values_are_not_a_causal_explanation_of_prior_runs":true
        })
    }
}

pub(super) fn batch_preregistration() -> Value {
    json!({
        "schema":"trnm-normal-batch-fetch-phases-v1",
        "explicit_feature_and_flag":true,"flag":"--normal-batch-phase-v1",
        "requires":"--ready-quantum-v1 1 or --ready-quantum-v1 64",
        "applies_to_modes":["parallel_1_w64","parallel_2_w64"],
        "window_w64":"original path without a collector; batch diagnostics are not applicable",
        "source_sha256":{
            "macros":hex::encode(Sha256::digest(include_bytes!("../../src/lib.rs"))),
            "collector":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer.rs"))),
            "shared_parts":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer/publication_subphases.rs"))),
            "batch_bank":hex::encode(Sha256::digest(include_bytes!("../../src/normal_phase_observer/batch_publication.rs"))),
            "store":hex::encode(Sha256::digest(include_bytes!("../../src/cell/store.rs"))),
            "parallel":hex::encode(Sha256::digest(include_bytes!("../../src/cell/bep52_storage/peer/parallel.rs"))),
            "phase":hex::encode(Sha256::digest(include_bytes!("phase.rs")))
        },
        "parent":"exact original ready-batch store call; separate from per-chunk publication",
        "parts":BATCH_PUBLICATION_SUBPHASE_NAMES,"part_count":9,
        "successful_fresh_counts":"K parents and K calls per part; N separately counted members; K is the actual successful batch report",
        "error_counts":"actual ordered prefix only; attempted part is not successful subcall; Err can follow commit",
        "abandoned_parent":"no returned Result captured; always diagnostically incomplete",
        "storage":"fixed nine-part bank and one parent; no payload buffer or per-call trace",
        "parent_and_parts_must_not_be_added":true,"wall_and_cpu_must_not_be_added":true,
        "batch_clock_failure_is_not_valid_zero":true,"counter_overflow_is_null_and_incomplete":true,
        "returned_error_may_have_complete_measurement":true,
        "normal_observation_requires_all_parents_ok_and_original_counts":true,
        "only_current_thread_parent_and_collector_generation":true,
        "original_operations_values_and_lifetimes_retained":true,
        "validation_durability_owner_and_deadline_unchanged":true,
        "no_new_wait_or_buffer_or_worker":true,"resources_or_proxy_lateness_added":false,
        "serialization_after_transfer":true,"measurement_overhead_subtracted":false,
        "observation_overhead_may_change_original_deadline_outcome":true,
        "no_causal_or_direct_uninstrumented_goodput_equivalence":true,
        "exclusive_fsync_latency_measured":false
    })
}
