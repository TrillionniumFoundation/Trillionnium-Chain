//! Opt-in component timing on valid immutable fixtures, not a transfer gate.
//! The production implementation is unchanged. Direct constituent calls and
//! one actual prepare call are separate observations; do not sum them as one
//! production preparation. The serving-load path is the real private helper.
//! CAS read timing includes its mandatory digest and allocation, not just I/O.

use super::*;
use crate::cell::{
    bep52_storage::{check_pins, check_read_limits, leaf_levels},
    store::verify_chunk_with_deadline,
};
use serde::Serialize;
use serde_json::{json, Value};
use std::{collections::BTreeMap, hint::black_box, sync::Arc};

#[derive(Default, Serialize)]
struct Span {
    calls: u64,
    cpu_ns: u64,
    wall_ns: u64,
}

#[derive(Default)]
struct Timings(BTreeMap<&'static str, Span>);

fn cpu_ns() -> CellResultV1<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ThreadCPUTime))
        .map_err(|_| CellErrorV1::Invalid("component observation CPU clock"))?;
    let seconds = u64::try_from(stamp.tv_sec)
        .map_err(|_| CellErrorV1::Invalid("component observation CPU seconds"))?;
    let nanos = u64::try_from(stamp.tv_nsec)
        .map_err(|_| CellErrorV1::Invalid("component observation CPU nanos"))?;
    require(nanos < 1_000_000_000, "component observation CPU nanos")?;
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|v| v.checked_add(nanos))
        .ok_or(CellErrorV1::Invalid("component observation CPU overflow"))
}

fn start() -> CellResultV1<(u64, Instant)> {
    Ok((cpu_ns()?, Instant::now()))
}

impl Timings {
    fn stop(&mut self, label: &'static str, started: (u64, Instant)) -> CellResultV1<()> {
        let elapsed_cpu = cpu_ns()?
            .checked_sub(started.0)
            .ok_or(CellErrorV1::Invalid("component observation CPU regressed"))?;
        let elapsed_wall = u64::try_from(started.1.elapsed().as_nanos())
            .map_err(|_| CellErrorV1::Invalid("component observation wall overflow"))?;
        let value = self.0.entry(label).or_default();
        value.calls += 1;
        value.cpu_ns += elapsed_cpu;
        value.wall_ns += elapsed_wall;
        Ok(())
    }
}

fn usage(value: &CellBep52SourceWorkUsageV1) -> Value {
    json!({
        "chunk_loads":value.chunk_loads,
        "reserved_read_bytes":value.reserved_read_bytes,
        "reserved_chunk_hash_bytes":value.reserved_chunk_hash_bytes,
        "cpu_time_ns":value.cpu_time_ns,"cpu_scopes":value.cpu_scopes,
        "cpu_clock_fault":value.cpu_clock_fault,"refusal_latched":value.refusal_latched
    })
}

fn observe(
    store: &CellStoreV1,
    binding: &CellBep52StorageBindingV2,
    session: &mut CellBep52PeerSessionV1,
    work: &mut SourceWorkBudget,
    timing: &mut Timings,
) -> CellResultV1<()> {
    let manifest = binding.manifest();
    let deadline = session.deadline();
    let reservation = read_limits(binding, deadline);
    session.check(deadline)?;
    work.checkpoint()?;
    check_pins(manifest, binding.manifest_id(), manifest.context())?;
    check_read_limits(manifest, reservation)?;
    let width = subtree_width(manifest);
    let mut full = Sha256::new();
    let mut roots = Vec::with_capacity(manifest.chunks().len());

    // Constituent calls use the actual production functions and the original
    // conservative reservation. This is an additional measured preparation,
    // separate from the actual prepare_metered invocation below.
    for expected in manifest.chunks() {
        session.check(deadline)?;
        work.chunk(expected.size, width, true)?;
        let stamp = start()?;
        // Reuse the exact checked CAS read and independent chunk verifier
        // now used together by the current source::prepare_metered path.
        let bytes = store
            .chunk_with_deadline(expected.sha256, Some(deadline))?
            .ok_or(CellErrorV1::Unavailable)?;
        verify_chunk_with_deadline(expected, &bytes, Some(deadline))?;
        timing.stop("component_cas_read_integrity", stamp)?;
        work.checkpoint()?;

        let stamp = start()?;
        full.update(&bytes);
        timing.stop("component_ordered_payload_update", stamp)?;
        work.checkpoint()?;

        let stamp = start()?;
        roots.push(leaf_levels(&bytes, width).last().unwrap()[0]);
        timing.stop("component_leaf_tree", stamp)?;
        work.checkpoint()?;
        session.check(deadline)?;
    }
    let stamp = start()?;
    require(
        <CellDigestV1>::from(full.finalize()) == manifest.payload_sha256(),
        "component complete payload",
    )?;
    work.hashes(
        (roots.len().next_power_of_two() as u64 - 1) * 64 + u64::from(width.trailing_zeros()) * 64,
    )?;
    let observed = CellBep52StorageBindingV2::from_roots(manifest, binding.manifest_id(), roots);
    require(observed == *binding, "component actual mapping")?;
    timing.stop("component_finalize_and_mapping", stamp)?;
    work.checkpoint()?;
    session.check(deadline)?;

    let stamp = start()?;
    let seed = CellBep52StorageSeedV2::prepare_metered(store, binding, reservation, session, work)?;
    timing.stop("actual_metered_prepare", stamp)?;
    work.checkpoint()?;

    let stamp = start()?;
    let metadata_size = binding.info_bytes().len();
    let metadata = binding.info_bytes();
    require(metadata_size == metadata.len(), "component metadata length")?;
    black_box(metadata_message(1, 1, 0, Some(metadata.len()), &metadata));
    timing.stop("metadata_encoding", stamp)?;
    work.checkpoint()?;

    let view = seed.source_view();
    let mut cached = None;
    for index in 0..manifest.chunks().len() {
        session.check(deadline)?;
        let stamp = start()?;
        let chunk = view.load_chunk(index, &mut cached, deadline, &mut Some(&mut *work))?;
        timing.stop("actual_serving_chunk_load_and_tree", stamp)?;
        work.checkpoint()?;

        // Same bounded native piece-frame construction as serve_inner. There
        // are no sockets in this diagnostic: this excludes read/write syscalls
        // and cannot be interpreted as a complete transfer measurement.
        let stamp = start()?;
        for (leaf, bytes) in chunk
            .bytes
            .chunks(CELL_BEP52_LEAF_BYTES_V2 as usize)
            .enumerate()
        {
            session.check(deadline)?;
            let mut response = Vec::with_capacity(9 + bytes.len());
            response.push(7);
            response.extend_from_slice(&(index as u32).to_be_bytes());
            let begin = (leaf * CELL_BEP52_LEAF_BYTES_V2 as usize) as u32;
            response.extend_from_slice(&begin.to_be_bytes());
            response.extend_from_slice(bytes);
            work.checkpoint()?;
            black_box(response);
        }
        timing.stop("piece_encoding_and_checkpoints", stamp)?;
        work.checkpoint()?;
    }
    // Original synchronous serving drops its current chunk before closing the
    // work scope. Keep that release inside this same owner here as well.
    drop(cached);
    session.check(deadline)?;
    work.checkpoint()?;
    Ok(())
}

#[test]
#[ignore = "explicit normal CPU component observation; no throughput qualification"]
fn normal_cpu_components_preserve_original_work_owner() -> CellResultV1<()> {
    let mut failed = 0;
    for (arm, payload_bytes) in [8 * 1024 * 1024, 32 * 1024 * 1024].into_iter().enumerate() {
        let fixture = fixture(payload_bytes, MAX_CHUNK_BYTES);
        let store = CellStoreV1::open_read_only(&fixture.cache)?;
        let binding = &fixture.binding;
        let chunks = binding.manifest().chunks().len() as u64;
        let blocks = (payload_bytes as u64).div_ceil(u64::from(CELL_BEP52_LEAF_BYTES_V2));
        let connections = 9;
        let loads = 2 * chunks * connections;
        let deadline = Instant::now() + Duration::from_secs(500);
        let transport_limits = CellBep52PeerLimitsV1 {
            deadline,
            request_timeout: Duration::from_secs(5),
            // The release campaign permits nine sequential connections.
            // This generic diagnostic opens no sockets and keeps its public
            // connection allowance at one. Work credits below retain the
            // unchanged original nine-connection source policy.
            max_connections: 1,
            max_received_bytes: connections * payload_bytes as u64 + (16 << 20),
            max_sent_bytes: connections * payload_bytes as u64 + (16 << 20),
            max_messages: connections * (2 * blocks + 32) + 512,
        };
        let work_limits = CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: loads,
            max_reserved_read_bytes: loads * 2 * u64::from(MAX_CHUNK_BYTES),
            max_reserved_chunk_hash_bytes: loads * (32 << 20) + (1 << 20),
            max_cpu_time: Duration::from_secs(10),
        };
        let operation = [121 + arm as u8; 32];
        let mut session = CellBep52PeerSessionV1::new(operation, transport_limits)?;
        let cancel = session.cancellation_handle();
        let mut work = SourceWorkBudget::new(work_limits)?;
        println!(
            "\n{}",
            json!({
                "schema":"trnm-normal-source-cpu-components-v1","event":"registration",
                "payload_bytes":payload_bytes,"storage_chunk_bytes":MAX_CHUNK_BYTES,
                "repetitions":3,"actual_transfers":0,"native_matrix_rerun":false,
                "harness_revision":2,"diagnostic_transport_max_connections":transport_limits.max_connections,
                "source_work_credit_connection_factor":connections,"matched_network_profile":false,
                "fixture":"existing generic valid opaque Cell; warm source pages",
                "component_scope":"constituent preparation, separate actual preparation, actual chunk load, encoding; no sockets",
                "max_source_cpu_ns":10_000_000_000_u64,"max_chunk_loads":loads,
                "max_read_credits":work_limits.max_reserved_read_bytes,
                "max_hash_credits":work_limits.max_reserved_chunk_hash_bytes,
                "original_wall_ns":500_000_000_000_u64,
                "owner_recreated_between_repetitions":false,"whole_chain_qualified":false,
                "manifest_id":hex::encode(binding.manifest_id()),"mapping_id":hex::encode(binding.mapping_id()),
                "payload_sha256":hex::encode(binding.manifest().payload_sha256())
            })
        );
        for repeat in 0..3 {
            let before = work.usage().clone();
            let mut timing = Timings::default();
            let result = match work.begin_cpu_scope() {
                Ok(()) => {
                    let observed = observe(&store, binding, &mut session, &mut work, &mut timing);
                    let final_cpu = work.finish_cpu_scope();
                    observed.and(final_cpu)
                }
                Err(error) => Err(error),
            };
            let retained = session.operation_id() == operation
                && session.deadline() == deadline
                && Arc::ptr_eq(&session.cancellation_handle(), &cancel);
            if result.is_err() || !retained {
                failed += 1;
            }
            println!(
                "\n{}",
                json!({
                    "schema":"trnm-normal-source-cpu-components-v1","event":"observation",
                    "payload_bytes":payload_bytes,"repeat":repeat,
                    "status":if result.is_ok() && retained {"PASS_NORMAL_COMPONENT_OBSERVATION"} else {"FAILED_OBSERVATION"},
                    "error":result.err().map(|error|error.to_string()),"owner_identity_retained":retained,
                    "timings":timing.0,"source_work_before":usage(&before),"source_work_after":usage(work.usage()),
                    "connection_attempts":session.usage().connection_attempts,
                    "sent_bytes":session.usage().sent_bytes,"received_bytes":session.usage().received_bytes,
                    "complete_transfer_or_throughput_claim":false
                })
            );
        }
        println!(
            "\n{}",
            json!({
                "schema":"trnm-normal-source-cpu-components-v1","event":"source_final",
                "payload_bytes":payload_bytes,"source_work":usage(work.usage()),
                "expected_completed_component_loads":9*chunks,
                "connection_attempts":session.usage().connection_attempts,
                "whole_chain_qualified":false
            })
        );
    }
    require(failed == 0, "normal CPU component observation failed")
}
