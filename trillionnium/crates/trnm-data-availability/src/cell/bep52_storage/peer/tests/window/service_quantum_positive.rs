//! Ordinary valid transfers through the two fixed service-quantum choices.
use super::*;

const QUANTA: [CellBep52StorageServiceQuantumV1; 2] = [
    CellBep52StorageServiceQuantumV1::SingleStep,
    CellBep52StorageServiceQuantumV1::UpTo64Steps,
];

fn assert_counts(
    report: &CellBep52StorageReadyQuantumFetchReportV1,
    quantum: CellBep52StorageServiceQuantumV1,
    peers: usize,
    chunks: usize,
) {
    let batch = &report.ready_batch;
    let service = &report.service;
    assert!(service.complete());
    assert_eq!(service.maximum_steps_per_peer_round, quantum.maximum());
    let calls = service.step_calls.unwrap();
    let rounds = service.peer_service_rounds.unwrap();
    assert!(rounds <= calls);
    assert!(calls <= rounds * quantum.maximum() as u64);
    assert!(service.largest_peer_service_calls <= quantum.maximum());
    assert_eq!(batch.published_chunks, chunks as u64);
    assert_eq!(batch.parallel.fetch.downloaded_chunks, chunks);
    if chunks == 0 {
        assert_eq!(calls, 0);
        assert_eq!(rounds, 0);
        assert_eq!(service.largest_peer_service_calls, 0);
        assert_eq!(batch.successful_publication_batches, 0);
        assert_eq!(batch.largest_publication_batch, 0);
    } else {
        assert!(calls > 0 && rounds > 0);
        assert!(service.largest_peer_service_calls > 0);
        assert!((chunks.div_ceil(peers) as u64..=chunks as u64)
            .contains(&batch.successful_publication_batches));
        assert!((1..=peers).contains(&batch.largest_publication_batch));
    }
    assert!(batch.parallel.peak_active_peers <= peers);
    assert!(batch.parallel.peak_staged_payload_bytes <= peers * MAX_CHUNK_BYTES as usize);
}

#[test]
fn service_quantum_preserves_valid_bytes_reopen_and_unspent_cache_reentry() {
    let f = fixture(2 * MAX_CHUNK_BYTES as usize + 251, MAX_CHUNK_BYTES);
    let chunks = f.binding.manifest().chunks();
    assert_eq!(chunks.len(), 3);
    assert_eq!(
        chunks
            .iter()
            .map(|chunk| chunk.sha256)
            .collect::<BTreeSet<_>>()
            .len(),
        3
    );
    for quantum in QUANTA {
        for peers in [1, 2] {
            let reservation = limits();
            let mut addresses = Vec::new();
            let mut workers = Vec::new();
            for _ in 0..peers {
                let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
                addresses.push(address);
                workers.push(worker);
            }
            let path = f
                .directory
                .path()
                .join(format!("quantum-{}-{peers}.sqlite", quantum.maximum()));
            let destination = CellStoreV1::open(&path, config()).unwrap();
            let mut session = CellBep52PeerSessionV1::new([217; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(peers, window(64)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                &destination,
                &f.binding,
                &addresses,
                *b"-CV2001-read-peer001",
                policy,
                quantum,
                &mut session,
            );
            for worker in workers {
                worker.join().unwrap().unwrap();
            }
            let report = result.unwrap();
            assert_counts(&report, quantum, peers, chunks.len());
            assert_eq!(
                report.ready_batch.parallel.fetch.downloaded_bytes,
                f.bytes.len() as u64
            );
            assert_eq!(
                destination.cache_usage().unwrap().chunk_rows,
                chunks.len() as u64
            );
            assert_eq!(session.operation_id(), [217; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, peers as u64);
            assert_eq!(session.usage().refused_connections, 0);
            assert_eq!(session.usage().completed_fetches, 1);
            destination.verify_complete(f.binding.manifest()).unwrap();
            drop(destination);

            let reopened = CellStoreV1::open(&path, config()).unwrap();
            reopened.verify_complete(f.binding.manifest()).unwrap();
            let mut offset = 0;
            for chunk in chunks {
                let bytes = reopened.chunk(chunk.sha256).unwrap().unwrap();
                let end = offset + chunk.size as usize;
                assert_eq!(bytes, f.bytes[offset..end]);
                offset = end;
            }
            assert_eq!(offset, f.bytes.len());
            let before = session.usage().clone();
            let cached = fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                &reopened,
                &f.binding,
                &[],
                *b"-CV2001-read-peer001",
                policy,
                quantum,
                &mut session,
            )
            .unwrap();
            assert_counts(&cached, quantum, peers, 0);
            assert_eq!(
                cached.ready_batch.parallel.fetch.cached_chunks,
                chunks.len()
            );
            assert_eq!(cached.ready_batch.parallel.fetch.downloaded_bytes, 0);
            assert_eq!(session.operation_id(), [217; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(
                session.usage().connection_attempts,
                before.connection_attempts
            );
            assert_eq!(session.usage().sent_bytes, before.sent_bytes);
            assert_eq!(session.usage().received_bytes, before.received_bytes);
            assert_eq!(session.usage().sent_messages, before.sent_messages);
            assert_eq!(session.usage().received_messages, before.received_messages);
            assert_eq!(
                session.usage().completed_fetches,
                before.completed_fetches + 1
            );
        }
    }
}

#[test]
fn service_quantum_preserves_legal_choke_cycles_and_reversed_valid_responses() {
    let f = fixture(3 * 32_768 + 251, 32_768);
    assert_eq!(f.binding.manifest().chunks().len(), 4);
    for quantum in QUANTA {
        for maximum in [1_usize, 16, 64] {
            let reservation = limits();
            let (address, worker) =
                scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                    for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
                        let mut requested = 0_u32;
                        while requested < chunk.size {
                            let mut batch = Vec::new();
                            for _ in 0..maximum {
                                if requested == chunk.size {
                                    break;
                                }
                                let body = request(stream, server)?;
                                let (piece_index, begin, length) = parse_block_request(&body)?;
                                require(
                                    piece_index == index as u32 && begin == requested,
                                    "quantum normal fixture requested coordinate",
                                )?;
                                requested += length;
                                batch.push(body);
                            }
                            // Original legitimate episode: requests admitted while
                            // unchoked are fulfilled correctly while now choked.
                            send(stream, server, &[0])?;
                            for body in batch.into_iter().rev() {
                                send(stream, server, &piece(&body, binding, payload))?;
                            }
                            let final_batch = index + 1 == binding.manifest().chunks().len()
                                && requested == chunk.size;
                            if !final_batch {
                                send(stream, server, &[1])?;
                            }
                        }
                    }
                    let deadline = server.deadline();
                    while let Some(body) = server.read_frame(stream, deadline, true)? {
                        require(body == [3], "quantum normal fixture final control")?;
                    }
                    Ok(())
                });
            let destination = CellStoreV1::open(
                &f.directory.path().join(format!(
                    "quantum-compose-{}-{maximum}.sqlite",
                    quantum.maximum()
                )),
                config(),
            )
            .unwrap();
            let mut session = CellBep52PeerSessionV1::new([218; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(1, window(maximum)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                &destination,
                &f.binding,
                &[address],
                *b"-CV2001-read-peer001",
                policy,
                quantum,
                &mut session,
            );
            worker.join().unwrap().unwrap();
            let report = result.unwrap();
            assert_counts(&report, quantum, 1, 4);
            assert_eq!(
                report.ready_batch.parallel.fetch.downloaded_bytes,
                f.bytes.len() as u64
            );
            assert_eq!(report.ready_batch.parallel.fetch.supplying_peers.len(), 1);
            assert_eq!(destination.cache_usage().unwrap().chunk_rows, 4);
            destination.verify_complete(f.binding.manifest()).unwrap();
            assert_eq!(session.operation_id(), [218; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, 1);
            assert_eq!(session.usage().refused_connections, 0);
            assert_eq!(session.usage().completed_fetches, 1);
        }
    }
}

#[test]
fn service_quantum_normal_capacity_refusal_keeps_prior_commit_and_spent_owner() {
    let f = fixture(3 * 16_384, 16_384);
    for quantum in QUANTA {
        for peers in [1, 2] {
            let reservation = limits();
            let mut addresses = Vec::new();
            let mut workers = Vec::new();
            for _ in 0..peers {
                let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
                addresses.push(address);
                workers.push(worker);
            }
            let path = f.directory.path().join(format!(
                "quantum-capacity-{}-{peers}.sqlite",
                quantum.maximum()
            ));
            let mut cache_config = config();
            cache_config.max_chunk_rows = 1;
            let destination = CellStoreV1::open(&path, cache_config).unwrap();
            let mut session = CellBep52PeerSessionV1::new([219; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(peers, window(64)).unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                &destination,
                &f.binding,
                &addresses,
                *b"-CV2001-read-peer001",
                policy,
                quantum,
                &mut session,
            );
            let endings: Vec<_> = workers
                .into_iter()
                .map(|worker| worker.join().unwrap().err().map(|error| error.to_string()))
                .collect();
            eprintln!(
                "service_quantum_capacity_endings Q={} peers={peers}: {endings:?}",
                quantum.maximum()
            );
            assert!(result.is_err());
            assert_eq!(session.operation_id(), [219; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, peers as u64);
            assert!(session.usage().received_bytes > 16_384);
            assert!(session.usage().sent_bytes > 0);
            assert_eq!(session.usage().completed_fetches, 0);
            assert!(destination.cache_usage().unwrap().chunk_rows <= 1);
            drop(destination);
            let reopened = CellStoreV1::open(&path, cache_config).unwrap();
            let mut offset = 0;
            let mut retained = 0;
            for chunk in f.binding.manifest().chunks() {
                let end = offset + chunk.size as usize;
                if let Some(bytes) = reopened.chunk(chunk.sha256).unwrap() {
                    assert_eq!(bytes, f.bytes[offset..end]);
                    retained += 1;
                }
                offset = end;
            }
            assert!(retained <= 1);
            if peers == 1 {
                assert_eq!(retained, 1);
            }
            assert!(reopened.verify_complete(f.binding.manifest()).is_err());
        }
    }
}

#[cfg(all(feature = "normal-phase-observer", target_os = "linux"))]
#[test]
fn service_quantum_batch_phase_matches_actual_members_and_reopened_valid_bytes() {
    use crate::normal_phase_observer::{Collector, BATCH_PUBLICATION_SUBPHASE_NAMES};
    let f = fixture(2 * 16_384 + 251, 16_384);
    let chunks = f.binding.manifest().chunks();
    assert_eq!(chunks.len(), 3);
    for quantum in QUANTA {
        for peers in [1, 2] {
            let reservation = limits();
            let mut addresses = Vec::new();
            let mut workers = Vec::new();
            for _ in 0..peers {
                let (address, worker) = start_seed(&f.cache, &f.binding, reservation);
                addresses.push(address);
                workers.push(worker);
            }
            let path = f
                .directory
                .path()
                .join(format!("batch-phase-{}-{peers}.sqlite", quantum.maximum()));
            let destination = CellStoreV1::open(&path, config()).unwrap();
            let mut session = CellBep52PeerSessionV1::new([220; 32], reservation).unwrap();
            let policy = CellBep52StorageParallelismV1::new(peers, window(64)).unwrap();
            let collector = Collector::begin_with_batch_publication_subphases().unwrap();
            let result = fetch_cell_bep52_storage_parallel_ready_quantum_v1(
                &destination,
                &f.binding,
                &addresses,
                *b"-CV2001-read-peer001",
                policy,
                quantum,
                &mut session,
            );
            let snapshot = collector.finish();
            for worker in workers {
                worker.join().unwrap().unwrap();
            }
            let report = result.unwrap();
            assert_counts(&report, quantum, peers, chunks.len());
            assert!(snapshot.complete());
            let value = snapshot.json();
            let bank = &value["batch_publication_subphases"];
            let batches = report.ready_batch.successful_publication_batches;
            assert_eq!(bank["parents_started"], batches);
            assert_eq!(bank["parents_finished"], batches);
            assert_eq!(bank["returned_ok"], batches);
            assert_eq!(bank["returned_err"], 0);
            assert_eq!(bank["abandoned"], 0);
            assert_eq!(bank["members_started"], chunks.len());
            assert_eq!(
                bank["members_returned_ok"],
                report.ready_batch.published_chunks
            );
            assert_eq!(
                bank["largest_batch_members"],
                report.ready_batch.largest_publication_batch
            );
            for name in BATCH_PUBLICATION_SUBPHASE_NAMES {
                assert_eq!(bank["parts"][name]["calls"], batches);
            }
            assert_eq!(value["phases"]["receiver_chunk_publish"]["calls"], 0);
            assert_eq!(
                value["phases"]["receiver_chunk_validation"]["calls"],
                chunks.len()
            );
            assert_eq!(
                value["phases"]["socket_read_call"]["bytes"],
                session.usage().received_bytes
            );
            assert_eq!(
                value["phases"]["socket_write_call"]["bytes"],
                session.usage().sent_bytes
            );
            assert_eq!(session.operation_id(), [220; 32]);
            assert_eq!(session.deadline(), reservation.deadline);
            assert_eq!(session.usage().connection_attempts, peers as u64);
            assert_eq!(session.usage().completed_fetches, 1);
            destination.verify_complete(f.binding.manifest()).unwrap();
            drop(destination);
            let reopened = CellStoreV1::open(&path, config()).unwrap();
            reopened.verify_complete(f.binding.manifest()).unwrap();
            let mut offset = 0;
            for chunk in chunks {
                let end = offset + chunk.size as usize;
                assert_eq!(
                    reopened.chunk(chunk.sha256).unwrap().unwrap(),
                    f.bytes[offset..end]
                );
                offset = end;
            }
            assert_eq!(offset, f.bytes.len());
        }
    }
}

#[cfg(all(feature = "normal-phase-observer", target_os = "linux"))]
#[test]
fn service_quantum_batch_phase_records_real_capacity_error_prefix_and_prior_commit() {
    use crate::normal_phase_observer::{Collector, BATCH_PUBLICATION_SUBPHASE_NAMES};
    let f = fixture(3 * 16_384, 16_384);
    let chunks = f.binding.manifest().chunks();
    assert_eq!(chunks.len(), 3);
    let mut offset = 0;
    let members: Vec<_> = chunks
        .iter()
        .map(|chunk| {
            let end = offset + chunk.size as usize;
            let member = (chunk, &f.bytes[offset..end]);
            offset = end;
            member
        })
        .collect();
    let mut cache_config = config();
    cache_config.max_chunk_rows = 2;
    let path = f.directory.path().join("batch-phase-capacity.sqlite");
    let destination = CellStoreV1::open(&path, cache_config).unwrap();
    let deadline = limits().deadline;
    let collector = Collector::begin_with_batch_publication_subphases().unwrap();
    normal_batch_publication_measure!(
        2,
        destination.put_chunk_batch_with_deadline(&members[..2], Some(deadline)),
    )
    .unwrap();
    let refused = normal_batch_publication_measure!(
        1,
        destination.put_chunk_batch_with_deadline(&members[2..], Some(deadline)),
    );
    assert!(refused.is_err());
    let snapshot = collector.finish();
    assert!(snapshot.complete()); // Valid measurement of the returned Err prefix.
    let value = snapshot.json();
    let bank = &value["batch_publication_subphases"];
    assert_eq!(bank["parents_started"], 2);
    assert_eq!(bank["returned_ok"], 1);
    assert_eq!(bank["returned_err"], 1);
    assert_eq!(bank["abandoned"], 0);
    assert_eq!(bank["members_returned_ok"], 2);
    assert_eq!(bank["members_returned_err"], 1);
    assert_eq!(bank["largest_batch_members"], 2);
    for (index, name) in BATCH_PUBLICATION_SUBPHASE_NAMES.into_iter().enumerate() {
        assert_eq!(bank["parts"][name]["calls"], if index < 7 { 2 } else { 1 });
    }
    assert_eq!(destination.cache_usage().unwrap().chunk_rows, 2);
    drop(destination);
    let reopened = CellStoreV1::open(&path, cache_config).unwrap();
    for (chunk, bytes) in &members[..2] {
        assert_eq!(reopened.chunk(chunk.sha256).unwrap().unwrap(), *bytes);
    }
    assert!(reopened.chunk(members[2].0.sha256).unwrap().is_none());
    assert!(reopened.verify_complete(f.binding.manifest()).is_err());
}
