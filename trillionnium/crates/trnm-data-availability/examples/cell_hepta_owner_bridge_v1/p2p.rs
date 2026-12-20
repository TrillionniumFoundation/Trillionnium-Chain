//! Opt-in normal TCP delivery of the exact published tabular bytes.
//! One explicit loopback source serves a separate empty CAS under unchanged
//! transport/work owners. This is no discovery or multi-host availability test.

use std::net::TcpListener;
use std::path::Path;
use std::sync::atomic::Ordering;
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use trnm_data_availability::cell::{
    fetch_cell_bep52_storage_parallel_v1, CellBep52PeerLimitsV1, CellBep52PeerSessionV1,
    CellBep52PeerUsageV1, CellBep52SourceWorkLimitsV1, CellBep52StorageBindingV2,
    CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1,
    CellBep52StorageSourceSessionV1, CellCacheConfigV4, CellErrorV1, CellManifestV1,
    CellReleaseLimitsV1, CellResultV1, CellStoreV1, MAX_CHUNK_BYTES,
};

fn require(value: bool, reason: &'static str) -> CellResultV1<()> {
    if value {
        Ok(())
    } else {
        Err(CellErrorV1::Invalid(reason))
    }
}

fn wire(usage: &CellBep52PeerUsageV1) -> Value {
    json!({
        "connection_attempts": usage.connection_attempts,
        "received_bytes": usage.received_bytes,
        "sent_bytes": usage.sent_bytes,
        "received_messages": usage.received_messages,
        "sent_messages": usage.sent_messages,
        "refused_connections": usage.refused_connections,
        "completed_fetches": usage.completed_fetches,
        "dht_query_attempts": usage.dht_query_attempts,
    })
}

pub(crate) fn transfer(
    producer_path: &Path,
    producer: &CellStoreV1,
    manifest: &CellManifestV1,
    receiver_path: &Path,
    config: CellCacheConfigV4,
    deadline: Instant,
) -> CellResultV1<(CellStoreV1, Value)> {
    let started = Instant::now();
    let count = manifest.chunks().len() as u64;
    let binding = CellBep52StorageBindingV2::from_pinned_store(
        manifest,
        manifest.id(),
        manifest.context(),
        producer,
        CellReleaseLimitsV1 {
            max_payload_bytes: manifest.size(),
            max_chunks: count,
            deadline,
        },
    )?;
    // These pins precede all sockets and are supplied by this publication
    // transport owner. A remote peer or magnet does not choose them.
    let receiver_binding = CellBep52StorageBindingV2::from_pinned_mapping(
        manifest,
        manifest.id(),
        manifest.context(),
        binding.mapping_id(),
        &binding.mapping_bytes(),
    )?;
    let receiver = CellStoreV1::open(receiver_path, config)?;
    let empty = receiver.cache_usage()?;
    require(
        empty.chunk_rows == 0 && empty.manifest_rows == 0 && empty.logical_bytes == 0,
        "ordinary P2P receiver starts empty",
    )?;
    let transport_limits = CellBep52PeerLimitsV1 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 1,
        max_received_bytes: 2 * manifest.size() + (1 << 20),
        max_sent_bytes: 2 * manifest.size() + (1 << 20),
        max_messages: 16 * count + 128,
    };
    // A single connection may prepare every reference then serve every unique
    // chunk. Credits retain the library's conservative per-load reservation;
    // they are not a measurement of bytes read or process memory.
    let work_limits = CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 2 * count,
        max_reserved_read_bytes: 4 * count * u64::from(MAX_CHUNK_BYTES),
        max_reserved_chunk_hash_bytes: 16 * count * u64::from(MAX_CHUNK_BYTES),
        max_cpu_time: Duration::from_secs(10),
    };
    let owner_id = |domain: &[u8]| -> [u8; 32] {
        let mut hash = Sha256::new();
        hash.update(domain);
        hash.update(manifest.id());
        hash.finalize().into()
    };
    let source_id = owner_id(b"trnm.hepta-owner-source.v1\0");
    let receiver_id = owner_id(b"trnm.hepta-owner-receiver.v1\0");
    let transport = CellBep52PeerSessionV1::new(source_id, transport_limits)?;
    let source_cancel = transport.cancellation_handle();
    let original_cancel = Arc::clone(&source_cancel);
    let mut consumer = CellBep52PeerSessionV1::new(receiver_id, transport_limits)?;
    let consumer_cancel = consumer.cancellation_handle();
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    let endpoint = listener.local_addr()?;
    let policy = CellBep52StorageParallelismV1::new(1, CellBep52StorageRequestWindowV1::new(16)?)?;
    let (cold, source_wire, source_work) = thread::scope(|scope| -> CellResultV1<_> {
        let binding = &binding;
        let worker = scope.spawn(move || -> CellResultV1<_> {
            let store = CellStoreV1::open_read_only(producer_path)?;
            let mut source = CellBep52StorageSourceSessionV1::new(binding, transport, work_limits)?;
            require(
                source.operation_id() == source_id
                    && source.deadline() == deadline
                    && Arc::ptr_eq(&source.cancellation_handle(), &original_cancel),
                "original source owner retained",
            )?;
            let stream = loop {
                require(
                    Instant::now() < deadline && !original_cancel.load(Ordering::Acquire),
                    "original source wait deadline or cancellation",
                )?;
                match listener.accept() {
                    Ok((stream, _)) => break stream,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(1));
                    }
                    Err(error) => return Err(error.into()),
                }
            };
            source.serve_connection(&store, stream, *b"-CV2001-seed-peer001")?;
            require(
                source.operation_id() == source_id
                    && source.deadline() == deadline
                    && Arc::ptr_eq(&source.cancellation_handle(), &original_cancel)
                    && source.refusals().is_empty(),
                "source completion retains original owner",
            )?;
            Ok((source.usage().clone(), source.source_usage().clone()))
        });
        let result = fetch_cell_bep52_storage_parallel_v1(
            &receiver,
            &receiver_binding,
            &[endpoint],
            *b"-CV2001-read-peer001",
            policy,
            &mut consumer,
        );
        if result.is_err() {
            source_cancel.store(true, Ordering::Release);
        }
        // Join even on a fetch error; no detached source can outlive this leg.
        let served = worker
            .join()
            .map_err(|_| CellErrorV1::Invalid("ordinary P2P source worker panicked"))?;
        let cold = result?;
        let (source_wire, source_work) = served?;
        Ok((cold, source_wire, source_work))
    })?;
    require(
        cold.fetch.manifest_id == manifest.id()
            && cold.fetch.mapping_id == binding.mapping_id()
            && cold.fetch.info_hash == binding.info_hash()
            && cold.fetch.payload_sha256 == manifest.payload_sha256()
            && cold.fetch.payload_bytes == manifest.size()
            && cold.fetch.cached_chunks == 0
            && cold.fetch.downloaded_chunks > 0
            && cold.fetch.downloaded_bytes > 0
            && cold.fetch.downloaded_bytes <= manifest.size()
            && cold.fetch.supplying_peers.len() == 1
            && cold.fetch.supplying_peers.contains(&endpoint),
        "ordinary P2P complete original payload",
    )?;
    require(
        source_wire.connection_attempts == 1
            && consumer.usage().connection_attempts == 1
            && source_wire.sent_bytes == consumer.usage().received_bytes
            && source_wire.received_bytes == consumer.usage().sent_bytes
            && source_wire.refused_connections == 0
            && consumer.refusals().is_empty()
            && source_work.chunk_loads <= work_limits.max_chunk_loads
            && source_work.reserved_read_bytes <= work_limits.max_reserved_read_bytes
            && source_work.reserved_chunk_hash_bytes <= work_limits.max_reserved_chunk_hash_bytes
            && source_work.cpu_scopes == 1
            && source_work.cpu_time_ns > 0
            && u128::from(source_work.cpu_time_ns) <= work_limits.max_cpu_time.as_nanos()
            && !source_work.cpu_clock_fault
            && !source_work.refusal_latched,
        "ordinary P2P wire and source accounting",
    )?;
    // The sole source/listener has ended. The same consumer owner performs
    // complete warm readback with no endpoint and no renewed allowance.
    let before_warm = consumer.usage().clone();
    let warm = fetch_cell_bep52_storage_parallel_v1(
        &receiver,
        &receiver_binding,
        &[],
        *b"-CV2001-read-peer001",
        policy,
        &mut consumer,
    )?;
    require(
        warm.fetch.cached_chunks == count as usize
            && warm.fetch.downloaded_chunks == 0
            && warm.fetch.downloaded_bytes == 0
            && warm.fetch.supplying_peers.is_empty()
            && consumer.usage().connection_attempts == before_warm.connection_attempts
            && consumer.usage().received_bytes == before_warm.received_bytes
            && consumer.usage().sent_bytes == before_warm.sent_bytes
            && consumer.usage().completed_fetches == before_warm.completed_fetches + 1
            && consumer.operation_id() == receiver_id
            && consumer.deadline() == deadline
            && Arc::ptr_eq(&consumer.cancellation_handle(), &consumer_cancel),
        "warm readback retains original consumer owner without network",
    )?;
    let report = json!({
        "schema": "trnm.hepta-owner-loopback-metered-delivery.v1",
        "network_scope": "single-process-loopback-tcp",
        "endpoint_count": 1,
        "endpoint": endpoint.to_string(),
        "source_count": 1,
        "supplying_peers": cold.fetch.supplying_peers,
        "manifest_id": hex::encode(manifest.id()),
        "mapping_id": hex::encode(binding.mapping_id()),
        "info_hash": hex::encode(binding.info_hash()),
        "payload_sha256": hex::encode(manifest.payload_sha256()),
        "payload_bytes": manifest.size(),
        "storage_chunk_references": count,
        "receiver_initial_chunk_rows": empty.chunk_rows,
        "receiver_initial_manifest_rows": empty.manifest_rows,
        "cold_cached_chunks": cold.fetch.cached_chunks,
        "cold_downloaded_chunks": cold.fetch.downloaded_chunks,
        "cold_downloaded_bytes": cold.fetch.downloaded_bytes,
        "warm_cached_chunks": warm.fetch.cached_chunks,
        "warm_downloaded_bytes": warm.fetch.downloaded_bytes,
        "source_joined_before_warm": true,
        "original_deadline_retained": true,
        "warm_network_bytes": 0,
        "peak_active_peers": cold.peak_active_peers,
        "peak_staged_payload_bytes": cold.peak_staged_payload_bytes,
        "maximum_staged_payload_bytes": policy.maximum_staged_payload_bytes(),
        "source_operation_id": hex::encode(source_id),
        "consumer_operation_id": hex::encode(receiver_id),
        "source_wire": wire(&source_wire),
        "consumer_wire": wire(consumer.usage()),
        "source_work": {
            "chunk_loads": source_work.chunk_loads,
            "reserved_read_bytes": source_work.reserved_read_bytes,
            "reserved_chunk_hash_bytes": source_work.reserved_chunk_hash_bytes,
            "cpu_time_ns": source_work.cpu_time_ns,
            "cpu_scopes": source_work.cpu_scopes,
            "cpu_clock_fault": source_work.cpu_clock_fault,
            "refusal_latched": source_work.refusal_latched,
        },
        "source_work_limits": {
            "max_chunk_loads": work_limits.max_chunk_loads,
            "max_reserved_read_bytes": work_limits.max_reserved_read_bytes,
            "max_reserved_chunk_hash_bytes": work_limits.max_reserved_chunk_hash_bytes,
            "max_cpu_time_ns": work_limits.max_cpu_time.as_nanos(),
        },
        "transport_limits": {
            "deadline": "original-helper-deadline",
            "request_timeout_ms": transport_limits.request_timeout.as_millis(),
            "max_connections": transport_limits.max_connections,
            "max_received_bytes": transport_limits.max_received_bytes,
            "max_sent_bytes": transport_limits.max_sent_bytes,
            "max_messages": transport_limits.max_messages,
        },
        "elapsed_ns": started.elapsed().as_nanos(),
        "producer_mapping_preparation_cpu_in_source_work": false,
        "p2p_source_sha256": hex::encode(Sha256::digest(include_bytes!("p2p.rs"))),
    });
    Ok((receiver, report))
}
